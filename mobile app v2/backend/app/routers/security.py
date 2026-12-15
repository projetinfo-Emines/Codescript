"""Security Agent (SECURITE) routes: QR invitation check-in and Badge OCR walk-in flow."""

from datetime import date, datetime, timezone
import json
from typing import Optional

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from sqlalchemy import func
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session, joinedload

from app.auth import require_roles
from app.database import get_db
from app.models import (
    Entreprise,
    Formation,
    Inscription,
    Participant,
    Pointage,
    SessionFormation,
    Utilisateur,
)
from app.routers.auth import build_formation_out
from app.schemas import (
    AgentCandidateInfo,
    BadgeOcrData,
    CheckinQrRequest,
    CheckinQrResponse,
    ConfirmBadgeRequest,
    ConfirmBadgeResponse,
    EntrepriseOut,
    ParticipantSummaryOut,
    ScanBadgeResponse,
    ScanQrRequest,
    ScanQrResponse,
)
from app.services.agent_messages import agent_message_buffer, build_badge_agent_messages
from app.services.ocr_agent import OcrServiceError, evaluate_badge_match, extract_badge_info


router = APIRouter(
    prefix="/security",
    tags=["security"],
    dependencies=[Depends(require_roles("SECURITE"))],
)


def _extract_qr_token(raw: str) -> str:
    cleaned = raw.strip()
    if cleaned.startswith("{") and cleaned.endswith("}"):
        try:
            data = json.loads(cleaned)
            if isinstance(data, dict):
                for key in ("token_qr", "ticket_token", "token"):
                    val = data.get(key)
                    if val:
                        return str(val).strip()
        except Exception:
            pass
    return cleaned


def _get_formation_session_info(id_formation: int, db: Session) -> Optional[SessionFormation]:
    today = date.today()
    sess = (
        db.query(SessionFormation)
        .options(joinedload(SessionFormation.salle))
        .filter(
            SessionFormation.id_formation == id_formation,
            SessionFormation.date_session >= today,
        )
        .order_by(SessionFormation.date_session.asc(), SessionFormation.heure_debut.asc())
        .first()
    )
    if not sess:
        sess = (
            db.query(SessionFormation)
            .options(joinedload(SessionFormation.salle))
            .filter(SessionFormation.id_formation == id_formation)
            .order_by(SessionFormation.date_session.desc())
            .first()
        )
    return sess


def _upsert_entree_cci(db: Session, id_participant: int, id_formation: int) -> Pointage:
    stmt = (
        pg_insert(Pointage)
        .values(
            id_participant=id_participant,
            id_formation=id_formation,
            entree_cci=True,
            resto=False,
            session=False,
            nb_passages_resto=0,
            nb_presences_salle=0,
        )
        .on_conflict_do_update(
            constraint="uq_pointage_participant_formation",
            set_={"entree_cci": True},
        )
        .returning(Pointage.id_pointage)
    )
    pointage_id = db.execute(stmt).scalar_one()
    db.flush()
    return db.query(Pointage).filter(Pointage.id_pointage == pointage_id).one()


@router.post("/scan-qr", response_model=ScanQrResponse)
def scan_qr(payload: ScanQrRequest, db: Session = Depends(get_db)) -> ScanQrResponse:
    token = _extract_qr_token(payload.token_qr)
    inscription = (
        db.query(Inscription)
        .options(
            joinedload(Inscription.participant).joinedload(Participant.entreprise),
            joinedload(Inscription.formation),
        )
        .filter(Inscription.token_qr == token)
        .first()
    )
    if not inscription:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Aucune invitation valide trouvée pour ce QR code.",
        )

    participant = inscription.participant
    formation = inscription.formation
    sess = _get_formation_session_info(formation.id_formation, db)
    existing_pt = (
        db.query(Pointage)
        .filter(
            Pointage.id_participant == participant.id_participant,
            Pointage.id_formation == formation.id_formation,
        )
        .first()
    )

    return ScanQrResponse(
        id_participant=participant.id_participant,
        nom_complet=participant.nom_complet,
        matricule=participant.matricule,
        email=participant.email,
        entreprise_nom=participant.entreprise.nom if participant.entreprise else None,
        entreprise_type=participant.entreprise.type_organisme if participant.entreprise else None,
        id_formation=formation.id_formation,
        nom_formation=formation.nom_formation,
        salle_nom=sess.salle.nom_salle if sess and sess.salle else None,
        date_session=sess.date_session if sess else None,
        heure_debut=sess.heure_debut if sess else None,
        heure_fin=sess.heure_fin if sess else None,
        id_inscription=inscription.id_inscription,
        type_inscription=inscription.type_inscription,
        token_qr=token,
        already_checked_in=bool(existing_pt and existing_pt.entree_cci),
    )


@router.post("/checkin-qr", response_model=CheckinQrResponse)
def checkin_qr(payload: CheckinQrRequest, db: Session = Depends(get_db)) -> CheckinQrResponse:
    participant: Optional[Participant] = None
    formation: Optional[Formation] = None

    if payload.token_qr:
        token = _extract_qr_token(payload.token_qr)
        inscription = (
            db.query(Inscription)
            .options(
                joinedload(Inscription.participant).joinedload(Participant.entreprise),
                joinedload(Inscription.formation),
            )
            .filter(Inscription.token_qr == token)
            .first()
        )
        if not inscription:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Aucune invitation valide trouvée pour ce QR code.",
            )
        participant = inscription.participant
        formation = inscription.formation
    elif payload.id_participant and payload.id_formation:
        participant = (
            db.query(Participant)
            .options(joinedload(Participant.entreprise))
            .filter(Participant.id_participant == payload.id_participant)
            .first()
        )
        formation = (
            db.query(Formation).filter(Formation.id_formation == payload.id_formation).first()
        )
        if not participant or not formation:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Participant ou formation introuvable.",
            )
    else:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Veuillez fournir token_qr ou (id_participant, id_formation).",
        )

    pt = _upsert_entree_cci(db, participant.id_participant, formation.id_formation)
    db.commit()
    db.refresh(pt)

    sess = _get_formation_session_info(formation.id_formation, db)
    return CheckinQrResponse(
        message="Entrée CCI validée avec succès.",
        checked_in_at=datetime.now(timezone.utc),
        id_pointage=pt.id_pointage,
        id_participant=participant.id_participant,
        nom_complet=participant.nom_complet,
        matricule=participant.matricule,
        entreprise_nom=participant.entreprise.nom if participant.entreprise else None,
        id_formation=formation.id_formation,
        nom_formation=formation.nom_formation,
        salle_nom=sess.salle.nom_salle if sess and sess.salle else None,
        entree_cci=pt.entree_cci,
        session=pt.session,
        resto=pt.resto,
    )


@router.post("/scan-badge", response_model=ScanBadgeResponse)
async def scan_badge(
    file: UploadFile = File(...),
    current_user: Utilisateur = Depends(require_roles("SECURITE")),
    db: Session = Depends(get_db),
) -> ScanBadgeResponse:
    image_bytes = await file.read()
    if not image_bytes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Image de badge vide ou manquante.",
        )

    try:
        ocr_result = extract_badge_info(image_bytes)
    except OcrServiceError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc

    all_participants = (
        db.query(Participant)
        .options(joinedload(Participant.entreprise))
        .order_by(Participant.nom_complet.asc())
        .all()
    )
    by_pid = {p.id_participant: p for p in all_participants}
    candidate_dicts = [
        {
            "id_participant": p.id_participant,
            "nom_complet": p.nom_complet,
            "matricule": p.matricule,
            "email": p.email,
            "entreprise_nom": p.entreprise.nom if p.entreprise else None,
        }
        for p in all_participants
    ]

    match_eval = evaluate_badge_match(ocr_result, candidate_dicts)
    exact_match_dict = match_eval["exact_match"]
    participant: Optional[Participant] = (
        by_pid.get(exact_match_dict["id_participant"]) if exact_match_dict else None
    )

    formations = db.query(Formation).order_by(Formation.id_formation.asc()).all()
    entreprises = db.query(Entreprise).order_by(Entreprise.id_entreprise.asc()).all()

    participant_out: Optional[ParticipantSummaryOut] = None
    if participant:
        participant_out = ParticipantSummaryOut(
            id_participant=participant.id_participant,
            nom_complet=participant.nom_complet,
            matricule=participant.matricule,
            email=participant.email,
            id_entreprise=participant.id_entreprise,
            entreprise_nom=participant.entreprise.nom if participant.entreprise else None,
        )

    possible_matches = [AgentCandidateInfo(**m) for m in match_eval["possible_matches"]]
    agent_messages = build_badge_agent_messages(
        exists_in_db=participant is not None,
        matricule=ocr_result.matricule,
        nom_complet=ocr_result.nom_complet,
        entreprise=ocr_result.entreprise,
        confidence=ocr_result.confidence,
        ocr_uncertain=bool(match_eval["ocr_uncertain"]),
        uncertainty_reason=match_eval["uncertainty_reason"],
        participant=exact_match_dict,
        possible_matches=possible_matches,
        user_id=current_user.id_utilisateur,
        user_identifiant=current_user.identifiant,
    )
    if agent_messages:
        agent_message_buffer.extend(agent_messages)

    return ScanBadgeResponse(
        exists_in_db=participant is not None,
        ocr=BadgeOcrData(
            matricule=ocr_result.matricule,
            nom_complet=ocr_result.nom_complet,
            entreprise=ocr_result.entreprise,
            confidence=ocr_result.confidence,
        ),
        participant=participant_out,
        formations=[build_formation_out(f, db) for f in formations],
        entreprises=[
            EntrepriseOut(id_entreprise=e.id_entreprise, nom=e.nom, type_organisme=e.type_organisme)
            for e in entreprises
        ],
        ocr_uncertain=bool(match_eval["ocr_uncertain"]),
        uncertainty_reason=match_eval["uncertainty_reason"],
        possible_matches=possible_matches,
        agent_messages=agent_messages,
    )


@router.post("/confirm-badge", response_model=ConfirmBadgeResponse)
def confirm_badge(
    payload: ConfirmBadgeRequest,
    db: Session = Depends(get_db),
) -> ConfirmBadgeResponse:
    formation = (
        db.query(Formation).filter(Formation.id_formation == payload.id_formation).first()
    )
    if not formation:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Formation sélectionnée introuvable.",
        )

    created_participant = False
    participant: Optional[Participant] = None

    if payload.exists_in_db:
        if payload.id_participant is not None:
            participant = (
                db.query(Participant)
                .options(joinedload(Participant.entreprise))
                .filter(Participant.id_participant == payload.id_participant)
                .first()
            )
        elif payload.matricule:
            mat_clean = payload.matricule.strip().lower()
            participant = (
                db.query(Participant)
                .options(joinedload(Participant.entreprise))
                .filter(func.lower(func.trim(Participant.matricule)) == mat_clean)
                .first()
            )
        if not participant:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Participant existant introuvable en base.",
            )
    else:
        nom_clean = " ".join((payload.nom_complet or "").strip().split())
        mat_clean = (payload.matricule or "").strip() or None
        email_clean = (payload.email or "").strip() or None

        if not nom_clean:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Le nom complet est obligatoire pour un nouveau participant.",
            )
        if not email_clean or "@" not in email_clean:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Veuillez saisir une adresse email valide pour inscrire ce nouveau participant.",
            )

        if mat_clean:
            existing_mat = (
                db.query(Participant)
                .filter(func.lower(func.trim(Participant.matricule)) == mat_clean.lower())
                .first()
            )
            if existing_mat:
                participant = existing_mat

        if participant is None:
            existing_email = (
                db.query(Participant)
                .filter(func.lower(func.trim(Participant.email)) == email_clean.lower())
                .first()
            )
            if existing_email:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Un participant existe déjà avec cette adresse email.",
                )

            id_entreprise = payload.id_entreprise
            if id_entreprise is None and payload.entreprise_nom:
                ent_match = (
                    db.query(Entreprise)
                    .filter(func.lower(Entreprise.nom).contains(payload.entreprise_nom.strip().lower()))
                    .first()
                )
                if ent_match:
                    id_entreprise = ent_match.id_entreprise

            participant = Participant(
                nom_complet=nom_clean,
                matricule=mat_clean,
                email=email_clean,
                id_entreprise=id_entreprise,
            )
            db.add(participant)
            db.flush()
            created_participant = True

    # 2. Insert sur_place inscription (ON CONFLICT DO NOTHING)
    ins_stmt = (
        pg_insert(Inscription)
        .values(
            id_participant=participant.id_participant,
            id_formation=formation.id_formation,
            type_inscription="sur_place",
            token_qr=None,
        )
        .on_conflict_do_nothing(constraint="uq_inscription_participant_formation")
    )
    db.execute(ins_stmt)
    db.flush()

    inscription = (
        db.query(Inscription)
        .filter(
            Inscription.id_participant == participant.id_participant,
            Inscription.id_formation == formation.id_formation,
        )
        .one()
    )

    # 3. Upsert pointages setting entree_cci = TRUE when validate_attendance is True
    pointage: Optional[Pointage] = None
    if payload.validate_attendance:
        pointage = _upsert_entree_cci(db, participant.id_participant, formation.id_formation)

    db.commit()
    db.refresh(participant)
    if participant.id_entreprise and not participant.entreprise:
        db.refresh(participant, attribute_names=["entreprise"])

    return ConfirmBadgeResponse(
        message="Inscription sur place et pointage d'entrée enregistrés.",
        created_participant=created_participant,
        participant=ParticipantSummaryOut(
            id_participant=participant.id_participant,
            nom_complet=participant.nom_complet,
            matricule=participant.matricule,
            email=participant.email,
            id_entreprise=participant.id_entreprise,
            entreprise_nom=participant.entreprise.nom if participant.entreprise else None,
        ),
        id_formation=formation.id_formation,
        nom_formation=formation.nom_formation,
        type_inscription=inscription.type_inscription,
        entree_cci=bool(pointage.entree_cci) if pointage else False,
        id_pointage=pointage.id_pointage if pointage else None,
    )
