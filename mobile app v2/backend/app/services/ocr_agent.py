"""Local Offline Vision OCR Agent powered by Ollama (qwen3-vl) and OpenCV."""

from __future__ import annotations

import base64
from io import BytesIO
import logging
import math
import time
import unicodedata
from typing import Any, Dict, List, Optional

import cv2
import numpy as np
import ollama
from PIL import Image, ImageOps
from pydantic import BaseModel, Field
from rapidfuzz import fuzz

from app.config import settings


logger = logging.getLogger(__name__)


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
        "- confidence : score de confiance entre 0.0 et 1.0.\n"
        "Ne devine pas un matricule inexistant ; lis fidèlement les caractères visibles."
    )

    result = _call_ollama_structured(prompt, img_b64, BadgeExtractionSchema)
    assert isinstance(result, BadgeExtractionSchema)
    result.matricule = result.matricule.strip()
    result.nom_complet = " ".join(result.nom_complet.strip().split())
    if result.entreprise:
        result.entreprise = " ".join(result.entreprise.strip().split()) or None
    return result


def _match_row_to_candidates(
    row: SheetRowSchema,
    candidates: List[Dict[str, Any]],
) -> tuple[Optional[Dict[str, Any]], float]:
    """Match an extracted sheet row against candidate DB participants via RapidFuzz."""
    by_id = {c["id_participant"]: c for c in candidates}
    row_mat = _normalize_matricule(row.extracted_matricule)
    row_name_norm = _normalize_text(row.extracted_text)

    if row_mat:
        for cand in candidates:
            cand_mat = _normalize_matricule(cand.get("matricule"))
            if cand_mat and cand_mat == row_mat:
                return cand, 100.0

    best_cand: Optional[Dict[str, Any]] = None
    best_score = 0.0

    for cand in candidates:
        cand_name_norm = _normalize_text(cand["nom_complet"])
        score = float(fuzz.token_sort_ratio(row_name_norm, cand_name_norm))
        # Bonus check if extracted_text also embedded matricule
        cand_mat = _normalize_matricule(cand.get("matricule"))
        if cand_mat and cand_mat.lower() in row_name_norm:
            score = max(score, 96.0)
        if score > best_score:
            best_score = score
            best_cand = cand

    # If the LLM selected a candidate id and fuzzy text supports it, verify consistency
    if row.matched_participant_id in by_id and best_cand is not None:
        llm_cand = by_id[row.matched_participant_id]
        llm_score = float(
            fuzz.token_sort_ratio(row_name_norm, _normalize_text(llm_cand["nom_complet"]))
        )
        if llm_score >= 78.0 and llm_score >= best_score - 3.0:
            return llm_cand, round(llm_score, 1)

    return best_cand, round(best_score, 1)


def extract_handwritten_attendance(
    image_bytes: bytes,
    candidates: List[Dict[str, Any]],
    match_threshold: float = 78.0,
) -> Dict[str, Any]:
    """
    Mode B: Preprocess attendance sheet with CLAHE, slice into 3 overlapping horizontal strips
    (15% overlap), run context-injected OCR on each strip, and deduplicate with RapidFuzz.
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

    # Merge and deduplicate across strips
    matched_by_id: Dict[int, Dict[str, Any]] = {}
    unmatched_items: List[Dict[str, Any]] = []

    for row in all_raw_rows:
        best_cand, score = _match_row_to_candidates(row, candidates)
        if best_cand is not None and score >= match_threshold:
            pid = best_cand["id_participant"]
            # Une signature mal détectée ne rend pas l'identité ambiguë :
            # le formateur vérifie la signature séparément sur le mobile.
            uncertain = score < 88.0 or row.confidence < 0.72
            existing = matched_by_id.get(pid)
            if existing is None:
                matched_by_id[pid] = {
                    "id_participant": pid,
                    "nom_complet": best_cand["nom_complet"],
                    "matricule": best_cand.get("matricule"),
                    "entreprise_nom": best_cand.get("entreprise_nom"),
                    "extracted_text": row.extracted_text,
                    "is_signed": row.is_signed,
                    "match_score": score,
                    "uncertain": uncertain,
                    "_ocr_confidence": row.confidence,
                    "inscribed_in_formation": bool(best_cand.get("inscribed_in_formation")),
                    "already_marked": bool(best_cand.get("already_marked")),
                    "recently_marked": bool(best_cand.get("recently_marked")),
                }
            else:
                existing["is_signed"] = existing["is_signed"] or row.is_signed
                if score > existing["match_score"]:
                    existing["match_score"] = score
                    existing["extracted_text"] = row.extracted_text
                existing["_ocr_confidence"] = max(existing["_ocr_confidence"], row.confidence)
                existing["uncertain"] = (
                    existing["match_score"] < 88.0 or existing["_ocr_confidence"] < 0.72
                )
        else:
            # Deduplicate unmatched entries across strip overlap zones
            row_norm = _normalize_text(row.extracted_text)
            duplicate_idx: Optional[int] = None
            for idx, existing_u in enumerate(unmatched_items):
                if fuzz.token_sort_ratio(row_norm, _normalize_text(existing_u["extracted_text"])) >= 82.0:
                    duplicate_idx = idx
                    break

            reason = (
                "Correspondance partielle (< 78%) — vérification manuelle requise"
                if best_cand is not None and score >= 45.0
                else "Aucun participant correspondant trouvé en base"
            )
            if not row.is_signed:
                reason += " (non signé)"

            if duplicate_idx is None:
                unmatched_items.append(
                    {
                        "extracted_text": row.extracted_text,
                        "is_signed": row.is_signed,
                        "best_candidate_id": best_cand["id_participant"] if best_cand else None,
                        "best_candidate_name": best_cand["nom_complet"] if best_cand else None,
                        "match_score": score,
                        "reason": reason,
                    }
                )
            else:
                prev = unmatched_items[duplicate_idx]
                prev["is_signed"] = prev["is_signed"] or row.is_signed
                if score > prev["match_score"]:
                    prev["match_score"] = score
                    prev["extracted_text"] = row.extracted_text
                    prev["best_candidate_id"] = best_cand["id_participant"] if best_cand else None
                    prev["best_candidate_name"] = best_cand["nom_complet"] if best_cand else None
                    prev["reason"] = reason

    for entry in matched_by_id.values():
        entry.pop("_ocr_confidence", None)

    recognized_list = sorted(
        matched_by_id.values(),
        key=lambda item: (not item["is_signed"], -item["match_score"], item["nom_complet"]),
    )

    return {
        "recognized": recognized_list,
        "unmatched": unmatched_items,
        "total_detected": len(recognized_list) + len(unmatched_items),
    }
