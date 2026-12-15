"""Local Offline Vision OCR Agent powered by Ollama (qwen3-vl) and OpenCV."""

from __future__ import annotations

import base64
from io import BytesIO
import logging
import math
import time
import unicodedata
from typing import Any, Dict, List, Optional, Tuple

import cv2
import numpy as np
import ollama
from PIL import Image, ImageOps
from pydantic import BaseModel, Field
from rapidfuzz import fuzz

from app.config import settings


logger = logging.getLogger(__name__)


# Reliability & ambiguity thresholds (kept conservative so uncertain OCR is never auto-trusted)
BADGE_CONFIDENCE_THRESHOLD = 0.75
BADGE_POSSIBLE_MATCH_THRESHOLD = 72.0
SHEET_MATCH_THRESHOLD = 78.0
SHEET_RELIABLE_SCORE_THRESHOLD = 88.0
SHEET_RELIABLE_CONFIDENCE_THRESHOLD = 0.75
AMBIGUITY_MARGIN = 8.0
AMBIGUITY_SECOND_MIN_SCORE = 70.0
PARTIAL_CANDIDATE_THRESHOLD = 50.0

_HEADER_NOISE = {
    "nom",
    "nom complet",
    "nom et prenom",
    "prenom",
    "prenom nom",
    "matricule",
    "signature",
    "emargement",
    "participant",
    "participants",
    "entreprise",
    "organisme",
    "emines",
    "um6p",
}


class OcrServiceError(RuntimeError):
    """Raised when image decoding or local Ollama OCR inference fails."""


class BadgeExtractionSchema(BaseModel):
    matricule: str = Field(
        default="",
        description="Identifiant matricule imprime sur le badge (ex: OCP-4821, NEW-9901, JESA-1092).",
    )
    nom_complet: str = Field(
        default="",
        description="Nom complet du participant imprime sur le badge.",
    )
    entreprise: Optional[str] = Field(
        default=None,
        description="Nom de l'entreprise ou organisme si visible sur le badge.",
    )
    confidence: float = Field(
        default=0.0,
        ge=0.0,
        le=1.0,
        description="Confiance globale d'extraction entre 0.0 et 1.0.",
    )


class SheetRowSchema(BaseModel):
    extracted_text: str = Field(
        default="",
        description="Nom complet (et eventuellement matricule) lu sur cette ligne.",
    )
    extracted_matricule: Optional[str] = Field(
        default=None,
        description="Matricule lu sur la ligne s'il est visible, sinon null.",
    )
    matched_participant_id: Optional[int] = Field(
        default=None,
        description="id_participant correspondant dans la liste fournie, sinon null.",
    )
    is_signed: bool = Field(
        default=False,
        description="true uniquement si une signature manuscrite, paraphe ou coche est presente dans la colonne signature.",
    )
    confidence: float = Field(
        default=0.0,
        ge=0.0,
        le=1.0,
        description="Confiance de lecture de la ligne entre 0.0 et 1.0.",
    )


class SheetStripExtractionSchema(BaseModel):
    rows: List[SheetRowSchema] = Field(
        default_factory=list,
        description="Liste ordonnee des lignes de presence detectees dans cette bande d'image.",
    )


def _normalize_text(text: str) -> str:
    """Fold accents, lowercase, and normalize whitespace for fuzzy comparison."""
    decomposed = unicodedata.normalize("NFKD", text or "")
    ascii_only = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    return " ".join(ascii_only.lower().strip().split())


def _normalize_matricule(value: Optional[str]) -> str:
    return "".join((value or "").strip().upper().split())


def _is_header_noise(text: str) -> bool:
    norm = _normalize_text(text)
    if not norm or len(norm) <= 1:
        return True
    return norm in _HEADER_NOISE


def _load_oriented_bgr(image_bytes: bytes) -> np.ndarray:
    """Load raw image bytes with EXIF auto-orientation into an OpenCV BGR array."""
    if not image_bytes:
        raise OcrServiceError("Le fichier image envoyé est vide.")

    try:
        with Image.open(BytesIO(image_bytes)) as img:
            oriented = ImageOps.exif_transpose(img).convert("RGB")
            rgb = np.array(oriented)
            return cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)
    except Exception:
        arr = np.frombuffer(image_bytes, dtype=np.uint8)
        bgr = cv2.imdecode(arr, cv2.IMREAD_COLOR)
        if bgr is None:
            raise OcrServiceError("Format d'image non supporté ou fichier corrompu.")
        return bgr


def _apply_clahe(bgr: np.ndarray, clip_limit: float = 2.2) -> np.ndarray:
    """Apply adaptive CLAHE contrast normalization on the L channel to remove shadows."""
    lab = cv2.cvtColor(bgr, cv2.COLOR_BGR2LAB)
    l_chan, a_chan, b_chan = cv2.split(lab)
    clahe = cv2.createCLAHE(clipLimit=clip_limit, tileGridSize=(8, 8))
    l_norm = clahe.apply(l_chan)
    merged = cv2.merge((l_norm, a_chan, b_chan))
    return cv2.cvtColor(merged, cv2.COLOR_LAB2BGR)


def _resize_max_dim(bgr: np.ndarray, max_dim: int = 1280) -> np.ndarray:
    """Resize image preserving aspect ratio so max(height, width) <= max_dim."""
    h, w = bgr.shape[:2]
    largest = max(h, w)
    if largest <= max_dim:
        return bgr
    scale = max_dim / float(largest)
    new_w = max(1, int(round(w * scale)))
    new_h = max(1, int(round(h * scale)))
    return cv2.resize(bgr, (new_w, new_h), interpolation=cv2.INTER_AREA)


def _encode_jpeg_b64(bgr: np.ndarray, quality: int = 92) -> str:
    ok, buf = cv2.imencode(".jpg", bgr, [cv2.IMWRITE_JPEG_QUALITY, quality])
    if not ok:
        raise OcrServiceError("Impossible d'encoder l'image prétraitée.")
    return base64.b64encode(buf.tobytes()).decode("ascii")


def _slice_into_3_overlapping_strips(bgr: np.ndarray) -> List[np.ndarray]:
    """Slice image into 3 horizontal strips with ~15% vertical overlap."""
    h, _ = bgr.shape[:2]
    if h < 120:
        return [bgr]

    strip_h = max(1, math.ceil(h / 2.7))
    step = max(1, round(0.85 * strip_h))

    strip0 = bgr[0 : min(h, strip_h), :]
    strip1 = bgr[min(h, step) : min(h, step + strip_h), :]
    strip2 = bgr[max(0, h - strip_h) : h, :]
    return [strip0, strip1, strip2]


def _call_ollama_structured(
    prompt: str,
    image_b64: str,
    schema_model: type[BaseModel],
    max_retries: int = 2,
) -> BaseModel:
    """Call local Ollama vision model with strict JSON schema and retry handling."""
    client = ollama.Client(
        host=settings.OLLAMA_HOST,
        timeout=float(settings.OLLAMA_TIMEOUT_SECONDS),
    )
    json_schema = schema_model.model_json_schema()

    last_error: Optional[Exception] = None
    for attempt in range(1, max_retries + 1):
        try:
            kwargs: Dict[str, Any] = {
                "model": settings.OLLAMA_MODEL,
                "messages": [
                    {
                        "role": "user",
                        "content": prompt,
                        "images": [image_b64],
                    }
                ],
                "format": json_schema,
                # Les fiches manuscrites peuvent demander plus de tokens que les badges.
                # En cas de JSON tronque, doubler le budget lors du deuxieme essai.
                "options": {
                    "temperature": 0.0,
                    "num_ctx": 8192,
                    "num_predict": 2048 if attempt == 1 else 4096,
                },
                "keep_alive": "15m",
            }
            if "instruct" not in settings.OLLAMA_MODEL.lower():
                kwargs["think"] = False

            response = client.chat(**kwargs)
            content = response.message.content if response and response.message else ""
            if not content:
                raise ValueError("Réponse vide du modèle Ollama.")
            return schema_model.model_validate_json(content)
        except Exception as exc:
            last_error = exc
            logger.warning(
                "Ollama OCR attempt %s/%s failed (%s): %s",
                attempt,
                max_retries,
                settings.OLLAMA_MODEL,
                exc,
            )
            if attempt < max_retries:
                time.sleep(0.8)

    # L'erreur de validation detaillee reste dans les journaux du serveur.
    # Cote mobile, ne pas afficher le JSON complet (il peut depasser l'ecran).
    if last_error is not None and any(
        keyword in str(last_error).lower()
        for keyword in ("invalid json", "json_invalid", "eof while parsing")
    ):
        raise OcrServiceError(
            f"Le modele OCR ({settings.OLLAMA_MODEL}) a produit un JSON incomplet "
            "apres plusieurs tentatives. Aucune presence n'a ete enregistree."
        ) from last_error
    raise OcrServiceError(
        f"Erreur du moteur OCR local ({settings.OLLAMA_MODEL}) : {last_error}"
    )


def extract_badge_info(image_bytes: bytes) -> BadgeExtractionSchema:
    """Mode A: Preprocess badge image and extract matricule, nom_complet, and entreprise."""
    bgr = _load_oriented_bgr(image_bytes)
    normalized = _apply_clahe(bgr, clip_limit=2.0)
    resized = _resize_max_dim(normalized, max_dim=768)
    img_b64 = _encode_jpeg_b64(resized)

    prompt = (
        "Tu es un agent OCR spécialisé dans la lecture de badges professionnels d'entreprise (OCP, UM6P, JESA, partenaires).\n"
        "Analyse attentivement cette image de badge.\n"
        "Extrais exactement les champs suivants en JSON strict :\n"
        "- matricule : le code ou numéro de badge exact (ex: OCP-4821, JESA-1092, NEW-9901). Conserve les tirets et majuscules exactement.\n"
        "- nom_complet : le prénom et nom complet du titulaire du badge.\n"
        "- entreprise : le nom de l'entreprise ou organisme affiché sur le badge (ou null si absent).\n"
        "- confidence : score de confiance entre 0.0 et 1.0 (sois honnête si le texte est flou, coupé ou incertain).\n"
        "Ne devine pas un matricule inexistant ; lis fidèlement les caractères visibles."
    )

    result = _call_ollama_structured(prompt, img_b64, BadgeExtractionSchema)
    assert isinstance(result, BadgeExtractionSchema)
    result.matricule = result.matricule.strip()
    result.nom_complet = " ".join(result.nom_complet.strip().split())
    if result.entreprise:
        result.entreprise = " ".join(result.entreprise.strip().split()) or None
    return result


def evaluate_badge_match(
    ocr_result: BadgeExtractionSchema,
    candidates: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """Match extracted badge OCR against DB participants and assess OCR reliability.

    Never auto-accepts fuzzy name matches as exact DB hits; exposes `possible_matches`
    and `ocr_uncertain` so the Security agent must verify uncertain or near-duplicate reads.
    """
    mat_norm = _normalize_matricule(ocr_result.matricule)
    name_norm = _normalize_text(ocr_result.nom_complet)

    exact_match: Optional[Dict[str, Any]] = None
    if mat_norm:
        for cand in candidates:
            if _normalize_matricule(cand.get("matricule")) == mat_norm:
                exact_match = cand
                break

    possible_matches: List[Dict[str, Any]] = []
    if exact_match is None:
        scored: List[Tuple[float, Dict[str, Any]]] = []
        for cand in candidates:
            score = 0.0
            if name_norm:
                score = max(
                    score,
                    float(fuzz.token_sort_ratio(name_norm, _normalize_text(cand["nom_complet"]))),
                )
            cand_mat = _normalize_matricule(cand.get("matricule"))
            if mat_norm and cand_mat:
                mat_score = float(fuzz.ratio(mat_norm, cand_mat))
                if mat_score >= 80.0:
                    score = max(score, mat_score)
            if score >= BADGE_POSSIBLE_MATCH_THRESHOLD:
                scored.append((round(score, 1), cand))

        scored.sort(key=lambda item: (-item[0], item[1]["nom_complet"].lower()))
        for score, cand in scored[:3]:
            possible_matches.append(
                {
                    "id_participant": cand["id_participant"],
                    "nom_complet": cand["nom_complet"],
                    "matricule": cand.get("matricule"),
                    "email": cand.get("email"),
                    "entreprise_nom": cand.get("entreprise_nom"),
                    "match_score": score,
                    "inscribed_in_formation": False,
                }
            )

    reasons: List[str] = []
    if not mat_norm and not name_norm:
        reasons.append("Aucune information lisible extraite du badge")
    elif not mat_norm:
        reasons.append("Matricule non détecté sur le badge")
    elif not name_norm and exact_match is None:
        reasons.append("Nom complet non détecté sur le badge")

    if ocr_result.confidence < BADGE_CONFIDENCE_THRESHOLD:
        reasons.append(
            f"Confiance OCR faible ({round(ocr_result.confidence * 100)}%) — vérification manuelle requise"
        )

    if exact_match is not None and name_norm:
        name_consistency = float(
            fuzz.token_sort_ratio(name_norm, _normalize_text(exact_match["nom_complet"]))
        )
        if name_consistency < 70.0:
            reasons.append(
                f"Écart entre le nom lu (« {ocr_result.nom_complet} ») et l'annuaire (« {exact_match['nom_complet']} »)"
            )

    if exact_match is None and possible_matches:
        top_names = ", ".join(
            f"{m['nom_complet']} ({round(m['match_score'])}%)" for m in possible_matches[:2]
        )
        reasons.append(
            f"Participant(s) proche(s) déjà présent(s) en base : {top_names} — vérifiez avant de créer un doublon"
        )

    return {
        "exact_match": exact_match,
        "possible_matches": possible_matches,
        "ocr_uncertain": bool(reasons),
        "uncertainty_reason": " · ".join(reasons) if reasons else None,
    }


def _to_candidate_info(cand: Dict[str, Any], score: float) -> Dict[str, Any]:
    return {
        "id_participant": cand["id_participant"],
        "nom_complet": cand["nom_complet"],
        "matricule": cand.get("matricule"),
        "email": cand.get("email"),
        "entreprise_nom": cand.get("entreprise_nom"),
        "match_score": round(score, 1),
        "inscribed_in_formation": bool(cand.get("inscribed_in_formation")),
    }


def _match_row_to_candidates(
    row: SheetRowSchema,
    candidates: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """Score an extracted sheet row against all DB candidates and detect ambiguity.

    Returns dict with keys:
      - best_cand: Optional[dict]
      - best_score: float
      - exact_matricule: bool
      - ambiguous: bool
      - top_candidates: List[dict] (up to 3 AgentCandidateInfo-compatible dicts)
    """
    by_id = {c["id_participant"]: c for c in candidates}
    row_mat = _normalize_matricule(row.extracted_matricule)
    row_name_norm = _normalize_text(row.extracted_text)

    # 1. Exact matricule match uniquely disambiguates even when two names look alike
    if row_mat:
        for cand in candidates:
            cand_mat = _normalize_matricule(cand.get("matricule"))
            if cand_mat and cand_mat == row_mat:
                return {
                    "best_cand": cand,
                    "best_score": 100.0,
                    "exact_matricule": True,
                    "ambiguous": False,
                    "top_candidates": [_to_candidate_info(cand, 100.0)],
                }

    # 2. Compute RapidFuzz similarity across all candidates
    scored: List[Tuple[float, Dict[str, Any]]] = []
    for cand in candidates:
        cand_name_norm = _normalize_text(cand["nom_complet"])
        score = float(fuzz.token_sort_ratio(row_name_norm, cand_name_norm)) if row_name_norm else 0.0

        # Check if matricule is embedded in extracted_text
        cand_mat = _normalize_matricule(cand.get("matricule"))
        embedded_mat = bool(cand_mat and cand_mat.lower() in row_name_norm)
        if embedded_mat:
            score = max(score, 96.0)

        scored.append((round(score, 1), cand))

    scored.sort(
        key=lambda item: (
            -item[0],
            not bool(item[1].get("inscribed_in_formation")),
            item[1]["nom_complet"].lower(),
        )
    )

    top_candidates = [
        _to_candidate_info(cand, sc)
        for sc, cand in scored[:3]
        if sc >= PARTIAL_CANDIDATE_THRESHOLD
    ]

    if not scored:
        return {
            "best_cand": None,
            "best_score": 0.0,
            "exact_matricule": False,
            "ambiguous": False,
            "top_candidates": [],
        }

    best_score, best_cand = scored[0]

    # 3. Detect ambiguity when two distinct participants have close scores
    ambiguous = False
    if len(scored) >= 2:
        second_score, _second_cand = scored[1]
        if (
            best_score >= 65.0
            and second_score >= AMBIGUITY_SECOND_MIN_SCORE
            and (best_score - second_score) < AMBIGUITY_MARGIN
        ):
            ambiguous = True

    # 4. If not ambiguous and the VLM suggested a candidate consistent with fuzzy text, verify it
    if not ambiguous and row.matched_participant_id in by_id and best_cand is not None:
        llm_cand = by_id[row.matched_participant_id]
        llm_score = round(
            float(fuzz.token_sort_ratio(row_name_norm, _normalize_text(llm_cand["nom_complet"]))),
            1,
        )
        if llm_score >= SHEET_MATCH_THRESHOLD and llm_score >= best_score - 3.0:
            best_cand = llm_cand
            best_score = llm_score

    return {
        "best_cand": best_cand,
        "best_score": best_score,
        "exact_matricule": False,
        "ambiguous": ambiguous,
        "top_candidates": top_candidates,
    }


def _compute_row_uncertainty(
    *,
    match_score: float,
    ocr_confidence: float,
    is_signed: bool,
    inscribed_in_formation: bool,
    exact_matricule: bool = False,
) -> Tuple[bool, Optional[str]]:
    """Determine if a recognized row requires human verification before being trusted."""
    reasons: List[str] = []
    if match_score < SHEET_RELIABLE_SCORE_THRESHOLD:
        reasons.append(f"Correspondance partielle ({round(match_score)}%)")
    if ocr_confidence < SHEET_RELIABLE_CONFIDENCE_THRESHOLD and not exact_matricule:
        reasons.append(f"Confiance OCR faible ({round(ocr_confidence * 100)}%)")
    if not inscribed_in_formation:
        reasons.append("Participant non inscrit à cette formation")

    return bool(reasons), (" · ".join(reasons) if reasons else None)


def resolve_sheet_rows(
    all_raw_rows: List[SheetRowSchema],
    candidates: List[Dict[str, Any]],
    match_threshold: float = SHEET_MATCH_THRESHOLD,
) -> Dict[str, Any]:
    """Match, disambiguate, deduplicate, and classify raw OCR sheet rows against DB candidates."""
    matched_by_id: Dict[int, Dict[str, Any]] = {}
    unmatched_items: List[Dict[str, Any]] = []

    for row in all_raw_rows:
        cleaned = " ".join((row.extracted_text or "").strip().split())
        if not cleaned or _is_header_noise(cleaned):
            continue

        row_clean = row.model_copy(update={"extracted_text": cleaned})
        match_info = _match_row_to_candidates(row_clean, candidates)
        best_cand = match_info["best_cand"]
        score = match_info["best_score"]
        ambiguous = match_info["ambiguous"]
        exact_matricule = match_info["exact_matricule"]
        top_candidates = match_info["top_candidates"]

        if best_cand is not None and score >= match_threshold and not ambiguous:
            pid = best_cand["id_participant"]
            inscribed = bool(best_cand.get("inscribed_in_formation"))
            recently_marked = bool(best_cand.get("recently_marked"))
            ocr_conf = round(float(row_clean.confidence), 3)

            uncertain, uncertainty_reason = _compute_row_uncertainty(
                match_score=score,
                ocr_confidence=ocr_conf,
                is_signed=row_clean.is_signed,
                inscribed_in_formation=inscribed,
                exact_matricule=exact_matricule,
            )

            existing = matched_by_id.get(pid)
            if existing is None:
                matched_by_id[pid] = {
                    "id_participant": pid,
                    "nom_complet": best_cand["nom_complet"],
                    "matricule": best_cand.get("matricule"),
                    "entreprise_nom": best_cand.get("entreprise_nom"),
                    "extracted_text": cleaned,
                    "is_signed": row_clean.is_signed,
                    "match_score": score,
                    "ocr_confidence": ocr_conf,
                    "uncertain": uncertain,
                    "uncertainty_reason": uncertainty_reason,
                    "auto_selectable": (not uncertain) and row_clean.is_signed and (not recently_marked),
                    "inscribed_in_formation": inscribed,
                    "already_marked": bool(best_cand.get("already_marked")),
                    "recently_marked": recently_marked,
                    "_exact_matricule": exact_matricule,
                }
            else:
                existing["is_signed"] = existing["is_signed"] or row_clean.is_signed
                existing["ocr_confidence"] = max(existing["ocr_confidence"], ocr_conf)
                existing["_exact_matricule"] = existing["_exact_matricule"] or exact_matricule
                if score > existing["match_score"]:
                    existing["match_score"] = score
                    existing["extracted_text"] = cleaned
                unc, unc_reason = _compute_row_uncertainty(
                    match_score=existing["match_score"],
                    ocr_confidence=existing["ocr_confidence"],
                    is_signed=existing["is_signed"],
                    inscribed_in_formation=existing["inscribed_in_formation"],
                    exact_matricule=existing["_exact_matricule"],
                )
                existing["uncertain"] = unc
                existing["uncertainty_reason"] = unc_reason
                existing["auto_selectable"] = (
                    (not unc) and existing["is_signed"] and (not existing["recently_marked"])
                )
        else:
            # Ambiguous or below threshold -> NEVER auto-recognized; send to manual verification & Agents IA
            row_norm = _normalize_text(cleaned)
            duplicate_idx: Optional[int] = None
            for idx, existing_u in enumerate(unmatched_items):
                if fuzz.token_sort_ratio(row_norm, _normalize_text(existing_u["extracted_text"])) >= 82.0:
                    duplicate_idx = idx
                    break

            if ambiguous and len(top_candidates) >= 2:
                issue_type = "ambiguous_name"
                c1, c2 = top_candidates[0], top_candidates[1]
                reason = (
                    f"Noms proches ambigus : {c1['nom_complet']} ({round(c1['match_score'])}%) / "
                    f"{c2['nom_complet']} ({round(c2['match_score'])}%) — choix manuel requis"
                )
            elif best_cand is not None and score >= PARTIAL_CANDIDATE_THRESHOLD:
                issue_type = "low_confidence_ocr"
                reason = (
                    f"Correspondance incertaine ({round(score)}% < {round(match_threshold)}%) — "
                    "vérification manuelle requise"
                )
            else:
                issue_type = "unmatched_participant"
                reason = "Aucun participant correspondant trouvé en base"

            if not row_clean.is_signed:
                reason += " (non signé)"

            item_payload = {
                "extracted_text": cleaned,
                "is_signed": row_clean.is_signed,
                "best_candidate_id": best_cand["id_participant"] if best_cand and score >= PARTIAL_CANDIDATE_THRESHOLD else None,
                "best_candidate_name": best_cand["nom_complet"] if best_cand and score >= PARTIAL_CANDIDATE_THRESHOLD else None,
                "match_score": score,
                "ocr_confidence": round(float(row_clean.confidence), 3),
                "issue_type": issue_type,
                "candidates": top_candidates,
                "reason": reason,
            }

            if duplicate_idx is None:
                unmatched_items.append(item_payload)
            else:
                prev = unmatched_items[duplicate_idx]
                prev["is_signed"] = prev["is_signed"] or row_clean.is_signed
                prev["ocr_confidence"] = max(prev["ocr_confidence"], item_payload["ocr_confidence"])
                # Prioritize keeping ambiguous_name classification and richer candidates list
                if (
                    item_payload["issue_type"] == "ambiguous_name"
                    and prev["issue_type"] != "ambiguous_name"
                ) or score > prev["match_score"]:
                    prev.update(
                        {
                            "extracted_text": cleaned,
                            "best_candidate_id": item_payload["best_candidate_id"],
                            "best_candidate_name": item_payload["best_candidate_name"],
                            "match_score": score,
                            "issue_type": item_payload["issue_type"],
                            "candidates": item_payload["candidates"] or prev["candidates"],
                            "reason": reason,
                        }
                    )

    # Strip internal tracking key before returning
    recognized_clean = []
    for item in matched_by_id.values():
        item.pop("_exact_matricule", None)
        recognized_clean.append(item)

    recognized_list = sorted(
        recognized_clean,
        key=lambda item: (
            not item["auto_selectable"],
            item["uncertain"],
            not item["is_signed"],
            -item["match_score"],
            item["nom_complet"],
        ),
    )

    # Sort unmatched with ambiguous cases first so the operator sees them immediately
    unmatched_list = sorted(
        unmatched_items,
        key=lambda item: (
            item["issue_type"] != "ambiguous_name",
            -item["match_score"],
            item["extracted_text"].lower(),
        ),
    )

    uncertain_count = sum(1 for item in recognized_list if item["uncertain"])
    ambiguous_count = sum(1 for item in unmatched_list if item["issue_type"] == "ambiguous_name")

    return {
        "recognized": recognized_list,
        "unmatched": unmatched_list,
        "total_detected": len(recognized_list) + len(unmatched_list),
        "uncertain_count": uncertain_count,
        "ambiguous_count": ambiguous_count,
    }


def extract_handwritten_attendance(
    image_bytes: bytes,
    candidates: List[Dict[str, Any]],
    match_threshold: float = SHEET_MATCH_THRESHOLD,
) -> Dict[str, Any]:
    """
    Mode B: Preprocess attendance sheet with CLAHE, slice into overlapping strips,
    run compact OCR without a database-name prompt, then resolve identities using
    RapidFuzz, matricule matches and an ambiguity guard.
    """
    bgr = _load_oriented_bgr(image_bytes)
    enhanced = _apply_clahe(bgr, clip_limit=2.5)
    strips = _slice_into_3_overlapping_strips(enhanced)

    # Ne pas transmettre au modele les noms de la base : il pouvait les
    # recopier comme s'ils figuraient sur la feuille, et produire un JSON long
    # ou incomplet. RapidFuzz effectue deja le matching apres l'OCR.

    all_raw_rows: List[SheetRowSchema] = []
    for idx, strip in enumerate(strips):
        strip_resized = _resize_max_dim(strip, max_dim=896)
        strip_b64 = _encode_jpeg_b64(strip_resized)

        prompt = (
            f"Tu es un agent OCR. Analyse UNIQUEMENT la bande {idx + 1}/{len(strips)} "
            "d'une feuille de presence.\n"
            "Renvoie UNIQUEMENT un objet JSON compact {\"rows\": [...]} conforme au schema, "
            "sans markdown, sans commentaire.\n"
            "Chaque row correspond a UNE ligne effectivement visible dans l'image. "
            "N'invente aucun nom et ne deduis aucun participant depuis une liste externe.\n"
            "Ignore les titres, les en-tetes et les lignes vides.\n"
            "IMPORTANT : une signature ou un paraphe seul n est PAS un nom. "
            "N ajoute une ligne que si un nom lisible est present ; ignore les signatures isolees "
            "et les gribouillis de la colonne signature.\n"
            "Pour chaque ligne, renseigne extracted_text (nom lu), extracted_matricule "
            "(sinon null), is_signed (signature/paraphe visible), confidence (0 a 1). "
            "Mets matched_participant_id a null : l'identification est faite "
            "ensuite dans PostgreSQL par RapidFuzz.\n"
            "Si aucune ligne n'est lisible, renvoie {\"rows\": []}. "
            "Termine le JSON par le caractere }."
        )

        strip_result = _call_ollama_structured(
            prompt, strip_b64, SheetStripExtractionSchema
        )
        assert isinstance(strip_result, SheetStripExtractionSchema)
        for row in strip_result.rows:
            cleaned = " ".join((row.extracted_text or "").strip().split())
            if not cleaned:
                continue
            row.extracted_text = cleaned
            all_raw_rows.append(row)

    return resolve_sheet_rows(all_raw_rows, candidates, match_threshold=match_threshold)
