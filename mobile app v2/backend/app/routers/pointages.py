"""Attendance Sheet OCR routes for FORMATEUR (session only) and RESTAU (resto only) roles."""

from typing import Dict, List, Optional
from uuid import uuid4
import asyncio

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session, joinedload

from app.auth import require_roles
from app.database import get_db
from app.models import Formation, Inscription, Participant, Pointage, Utilisateur
from app.schemas import (
    CommitSheetRequest,
    CommitSheetResponse,
    CommittedDetail,
    ParticipantSummaryOut,
    ScanSheetResponse,
    SheetRecognizedRow,
    SheetUnmatchedRow,
    VisionDecisionsRequest,
)
from app.services.agent_messages import agent_message_buffer, build_sheet_agent_messages
from app.services.cooldown import cooldown_store
from app.services.ocr_agent import OcrServiceError, extract_handwritten_attendance
from app.services.vision_inbox import (
    VisionBridgeError, publish_scan, fetch_decisions, complete_decisions,
)


router = APIRouter(
    prefix="/pointages",
    tags=["pointages"],
)

ALLOWED_TARGET_FIELDS = {"session", "resto", "entree_cci"}
ROLE_ALLOWED_TARGET_FIELD: Dict[str, str] = {
    "FORMATEUR": "session",
    "RESTAU": "resto",
}


def _resolve_target_field(user: Utilisateur, requested: Optional[str]) -> str:
    """Resolve and strictly enforce the allowed pointage target_field from the authenticated role."""
    allowed = ROLE_ALLOWED_TARGET_FIELD.get(user.type_utilisateur)
    if not allowed:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=(
                f"Accès refusé : le rôle '{user.type_utilisateur}' n'est pas autorisé "
                "à effectuer de pointage par feuille."
            ),
        )

    if requested is not None and requested.strip():
        target = requested.strip().lower()
        if target not in ALLOWED_TARGET_FIELDS:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=(
                    f"target_field invalide : '{requested}'. "
                    "Valeurs reconnues : session, resto, entree_cci."
                ),
            )
        if target != allowed:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=(
                    f"Action non autorisée pour le rôle '{user.type_utilisateur}'. "
                    f"Seul le type de pointage '{allowed}' est permis (reçu : '{target}')."
                ),
            )

    return allowed


@router.post("/scan-sheet", response_model=ScanSheetResponse)
async def scan_sheet(
    file: UploadFile = File(...),
    id_formation: int = Form(...),
    target_field: Optional[str] = Form(default=None),
    current_user: Utilisateur = Depends(require_roles("FORMATEUR", "RESTAU")),
    db: Session = Depends(get_db),
) -> ScanSheetResponse:
    formation = db.query(Formation).filter(Formation.id_formation == id_formation).first()
    if not formation:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Formation introuvable.",
        )

    effective_target = _resolve_target_field(current_user, target_field)
    image_bytes = await file.read()
    if not image_bytes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Image de feuille d'émargement vide ou manquante.",
        )

    # Fetch inscribed participants for id_formation + remaining participants
    inscribed_ids = {
        row[0]
        for row in db.query(Inscription.id_participant)
        .filter(Inscription.id_formation == id_formation)
        .all()
    }
    pointages_by_pid: Dict[int, Pointage] = {
        pt.id_participant: pt
        for pt in db.query(Pointage).filter(Pointage.id_formation == id_formation).all()
    }

    participants = (
        db.query(Participant)
        .options(joinedload(Participant.entreprise))
        .order_by(Participant.nom_complet.asc())
        .all()
    )

    candidates: List[dict] = []
    all_participants_out: List[ParticipantSummaryOut] = []

    # Prioritize formation-registered participants first for context injection
    ordered_participants = sorted(
        participants,
        key=lambda p: (p.id_participant not in inscribed_ids, p.nom_complet.lower()),
    )

    for p in ordered_participants:
        pt = pointages_by_pid.get(p.id_participant)
        already_marked = bool(
            pt
            and (
                (effective_target == "session" and pt.session)
                or (effective_target == "resto" and pt.resto)
            )
        )
        recently_marked = cooldown_store.is_recent(
            p.id_participant, id_formation, effective_target
        )
        ent_nom = p.entreprise.nom if p.entreprise else None

        candidates.append(
            {
                "id_participant": p.id_participant,
                "nom_complet": p.nom_complet,
                "matricule": p.matricule,
                "email": p.email,
                "entreprise_nom": ent_nom,
                "inscribed_in_formation": p.id_participant in inscribed_ids,
                "already_marked": already_marked,
                "recently_marked": recently_marked,
            }
        )
        all_participants_out.append(
            ParticipantSummaryOut(
                id_participant=p.id_participant,
                nom_complet=p.nom_complet,
                matricule=p.matricule,
                email=p.email,
                id_entreprise=p.id_entreprise,
                entreprise_nom=ent_nom,
            )
        )

    try:
        ocr_output = extract_handwritten_attendance(image_bytes, candidates)
    except OcrServiceError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc

    scan_id = uuid4().hex
    recognized_raw = ocr_output.get("recognized", [])
    unmatched_raw = ocr_output.get("unmatched", [])
    rows_recognized = [SheetRecognizedRow(**row) for row in recognized_raw]
    rows_unmatched = [SheetUnmatchedRow(**row) for row in unmatched_raw]

    # File temporaire conservee pour compatibilite avec l'API du collegue.
    # La validation administrateur utilise uniquement le pont Django persistant.
    agent_messages = build_sheet_agent_messages(
        recognized=recognized_raw,
        unmatched=unmatched_raw,
        id_formation=formation.id_formation,
        nom_formation=formation.nom_formation,
        target_field=effective_target,
        user_role=current_user.type_utilisateur,
        user_id=current_user.id_utilisateur,
        user_identifiant=current_user.identifiant,
    )
    if agent_messages:
        agent_message_buffer.extend(agent_messages)

    uncertain_count = ocr_output.get(
        "uncertain_count", sum(1 for row in recognized_raw if row.get("uncertain"))
    )
    ambiguous_count = ocr_output.get(
        "ambiguous_count",
        sum(1 for row in unmatched_raw if row.get("issue_type") == "ambiguous_name"),
    )
    result = ScanSheetResponse(
        scan_id=scan_id,
        id_formation=formation.id_formation,
        nom_formation=formation.nom_formation,
        target_field=effective_target,
        total_detected=ocr_output["total_detected"],
        recognized_count=len(rows_recognized),
        unmatched_count=len(rows_unmatched),
        uncertain_count=uncertain_count,
        ambiguous_count=ambiguous_count,
        recognized=rows_recognized,
        unmatched=rows_unmatched,
        all_participants=all_participants_out,
        agent_messages=agent_messages,
    )
    cases_count = sum(row.uncertain for row in rows_recognized) + len(rows_unmatched)
    result.vision_pending_count = cases_count
    if cases_count:
        try:
            response = await asyncio.to_thread(publish_scan, result.model_dump())
            result.vision_status = response['status']
            result.vision_message_ids = response.get('pending_ids', [])
        except VisionBridgeError as exc:
            result.vision_status = 'erreur'
            result.vision_detail = str(exc)
    return result


@router.post("/vision-decisions")
def vision_decisions(
    payload: VisionDecisionsRequest,
    current_user: Utilisateur = Depends(require_roles("FORMATEUR", "RESTAU")),
):
    effective_target = _resolve_target_field(current_user, payload.target_field)
    try:
        return fetch_decisions(payload.scan_id, payload.id_formation, effective_target)
    except VisionBridgeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@router.post("/commit-sheet", response_model=CommitSheetResponse)
def commit_sheet(
    payload: CommitSheetRequest,
    current_user: Utilisateur = Depends(require_roles("FORMATEUR", "RESTAU")),
    db: Session = Depends(get_db),
) -> CommitSheetResponse:
    formation = (
        db.query(Formation).filter(Formation.id_formation == payload.id_formation).first()
    )
    if not formation:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Formation introuvable.",
        )

    effective_target = _resolve_target_field(current_user, payload.target_field)

    # Deduplicate participant IDs preserving order
    unique_pids = list(dict.fromkeys(payload.participant_ids))
    existing_participants = {
        p.id_participant: p
        for p in db.query(Participant)
        .filter(Participant.id_participant.in_(unique_pids))
        .all()
    }
    missing = [pid for pid in unique_pids if pid not in existing_participants]
    if missing:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Participant(s) introuvable(s) : {missing}",
        )

    committed_ids: List[int] = []
    skipped_cooldown: List[int] = []

    for pid in unique_pids:
        if not payload.force and cooldown_store.is_recent(
            pid, payload.id_formation, effective_target
        ):
            skipped_cooldown.append(pid)
            continue

        if effective_target == "session":
            stmt = (
                pg_insert(Pointage)
                .values(
                    id_participant=pid,
                    id_formation=payload.id_formation,
                    resto=False,
                    session=True,
                    entree_cci=False,
                    nb_passages_resto=0,
                    nb_presences_salle=1,
                )
                .on_conflict_do_update(
                    constraint="uq_pointage_participant_formation",
                    set_={
                        "session": True,
                        "nb_presences_salle": Pointage.nb_presences_salle + 1,
                    },
                )
            )
        elif effective_target == "resto":
            stmt = (
                pg_insert(Pointage)
                .values(
                    id_participant=pid,
                    id_formation=payload.id_formation,
                    resto=True,
                    session=False,
                    entree_cci=False,
                    nb_passages_resto=1,
                    nb_presences_salle=0,
                )
                .on_conflict_do_update(
                    constraint="uq_pointage_participant_formation",
                    set_={
                        "resto": True,
                        "nb_passages_resto": Pointage.nb_passages_resto + 1,
                    },
                )
            )
        else:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Seuls les pointages 'session' et 'resto' sont autorisés sur cette route.",
            )

        db.execute(stmt)
        committed_ids.append(pid)

    if not committed_ids and skipped_cooldown:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                "Double-scan détecté (délai de protection de 5 minutes actif). "
                "Aucun compteur n'a été ré-incrémenté. Utilisez force=true pour confirmer."
            ),
        )

    db.commit()

    vision_note = ""
    if payload.scan_id and committed_ids:
        try:
            ack = complete_decisions(payload.scan_id, payload.id_formation,
                                     effective_target, committed_ids)
            if ack.get('resolved'):
                vision_note = f" {ack['resolved']} validation(s) Vision clôturée(s)."
        except VisionBridgeError:
            vision_note = " Attention : pointage validé, accusé Vision non transmis."

    for pid in committed_ids:
        cooldown_store.mark_committed(pid, payload.id_formation, effective_target)

    updated_rows = (
        db.query(Pointage)
        .filter(
            Pointage.id_formation == payload.id_formation,
            Pointage.id_participant.in_(committed_ids),
        )
        .all()
    )
    by_pid = {pt.id_participant: pt for pt in updated_rows}

    details = [
        CommittedDetail(
            id_participant=pid,
            nom_complet=existing_participants[pid].nom_complet,
            id_pointage=by_pid[pid].id_pointage,
            entree_cci=by_pid[pid].entree_cci,
            session=by_pid[pid].session,
            resto=by_pid[pid].resto,
            nb_presences_salle=by_pid[pid].nb_presences_salle,
            nb_passages_resto=by_pid[pid].nb_passages_resto,
        )
        for pid in committed_ids
        if pid in by_pid
    ]

    label = "Salle (Session)" if effective_target == "session" else "Restaurant"
    msg = f"{len(committed_ids)} pointage(s) {label} enregistré(s)." + vision_note
    if skipped_cooldown:
        msg += f" {len(skipped_cooldown)} ignoré(s) (délai anti-doublon 5 min)."

    return CommitSheetResponse(
        message=msg,
        id_formation=payload.id_formation,
        target_field=effective_target,
        committed_ids=committed_ids,
        committed_count=len(committed_ids),
        skipped_cooldown=skipped_cooldown,
        details=details,
    )
