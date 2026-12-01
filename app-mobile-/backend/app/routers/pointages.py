from typing import List, Optional
from datetime import datetime, date
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from sqlalchemy import func

from app.database import get_db
from app.models import (
    Pointage, Inscription, Participant, Formation, 
    Utilisateur, ScanLog
)
from app.schemas import (
    QRCheckInRequest,
    BadgeOCRCheckInRequest,
    ManualCheckInRequest,
    CheckInResult,
    PointageResponse,
    ParticipantResponse,
    DashboardStats
)
from app.auth import get_current_user

router = APIRouter(prefix="/pointages", tags=["Pointages & Présences"])

def _build_pointage_response(pointage: Pointage) -> PointageResponse:
    return PointageResponse(
        id_pointage=pointage.id_pointage,
        id_participant=pointage.id_participant,
        nom_participant=pointage.participant.nom_complet,
        matricule=pointage.participant.matricule,
        email=pointage.participant.email,
        nom_entreprise=pointage.participant.entreprise.nom if pointage.participant.entreprise else None,
        id_formation=pointage.id_formation,
        nom_formation=pointage.formation.nom_formation,
        resto=pointage.resto,
        session=pointage.session,
        entree_cci=pointage.entree_cci,
        nb_passages_resto=pointage.nb_passages_resto,
        nb_presences_salle=pointage.nb_presences_salle,
        derniere_mise_a_jour=pointage.derniere_mise_a_jour
    )

def _build_participant_response(p: Participant) -> ParticipantResponse:
    return ParticipantResponse(
        id_participant=p.id_participant,
        nom_complet=p.nom_complet,
        email=p.email,
        matricule=p.matricule,
        id_entreprise=p.id_entreprise,
        nom_entreprise=p.entreprise.nom if p.entreprise else None
    )

def _process_role_checkin(
    pointage: Pointage,
    role: str,
    method: str,
    user_id: int,
    db: Session
) -> tuple[bool, str, str]:
    """
    Applies role-specific attendance logic.
    Returns: (success, message, alert_type)
    """
    alert_type = "success"
    message = "Pointage enregistré"

    if role == "SECURITE":
        if pointage.entree_cci:
            message = f"Accès confirmé. Participant déjà enregistré à l'entrée."
            alert_type = "info"
        else:
            pointage.entree_cci = True
            message = f"Entrée CCI validée avec succès pour {pointage.participant.nom_complet}."
            alert_type = "success"

    elif role == "FORMATEUR":
        pointage.session = True
        pointage.nb_presences_salle += 1
        message = f"Présence en salle confirmée pour {pointage.participant.nom_complet} (Passage {pointage.nb_presences_salle})."
        alert_type = "success"

    elif role == "RESTAU":
        # Check meal limits / alerts
        if pointage.nb_passages_resto >= 1:
            pointage.nb_passages_resto += 1
            pointage.resto = True
            message = f"ALERTE: Repas supplémentaire! {pointage.participant.nom_complet} a déjà consommé {pointage.nb_passages_resto - 1} repas."
            alert_type = "warning"
        else:
            pointage.resto = True
            pointage.nb_passages_resto = 1
            message = f"Repas validé pour {pointage.participant.nom_complet}. Bon appétit!"
            alert_type = "success"
    else:
        pointage.session = True

    role_to_scan_type = {
        "SECURITE": "ENTREE_CCI",
        "FORMATEUR": "SESSION_SALLE",
        "RESTAU": "RESTAURATION"
    }
    actual_scan_type = role_to_scan_type.get(role, "SESSION_SALLE")

    # Audit log
    scan_log = ScanLog(
        id_participant=pointage.id_participant,
        id_formation=pointage.id_formation,
        id_utilisateur=user_id,
        scan_type=actual_scan_type,
        methode_pointage=method,
        succes=True,
        details=message
    )
    db.add(scan_log)
    db.commit()
    db.refresh(pointage)
    return True, message, alert_type


@router.post("/checkin-qr", response_model=CheckInResult)
def checkin_qr(
    req: QRCheckInRequest,
    db: Session = Depends(get_db),
    current_user: Utilisateur = Depends(get_current_user)
):
    """
    Check-in via live QR code scan.
    """
    inscription = (
        db.query(Inscription)
        .filter(Inscription.token_qr == req.token_qr.strip())
        .first()
    )
    if not inscription:
        raise HTTPException(
            status_code=404,
            detail="Code QR invalide ou non reconnu dans le système UM6P."
        )

    # Find or create pointage
    pointage = (
        db.query(Pointage)
        .filter(
            Pointage.id_participant == inscription.id_participant,
            Pointage.id_formation == inscription.id_formation
        )
        .first()
    )
    if not pointage:
        pointage = Pointage(
            id_participant=inscription.id_participant,
            id_formation=inscription.id_formation
        )
        db.add(pointage)
        db.flush()

    role = current_user.type_utilisateur
    success, msg, alert_type = _process_role_checkin(
        pointage=pointage,
        role=role,
        method="QR_CODE",
        user_id=current_user.id_utilisateur,
        db=db
    )

    return CheckInResult(
        success=success,
        message=msg,
        scan_type=role,
        participant=_build_participant_response(pointage.participant),
        pointage=_build_pointage_response(pointage),
        alert_type=alert_type
    )


@router.post("/checkin-badge", response_model=CheckInResult)
def checkin_badge(
    req: BadgeOCRCheckInRequest,
    db: Session = Depends(get_db),
    current_user: Utilisateur = Depends(get_current_user)
):
    """
    Check-in via physical badge OCR (matricule).
    """
    clean_mat = req.matricule.strip()
    participant = (
        db.query(Participant)
        .filter(Participant.matricule.ilike(clean_mat))
        .first()
    )
    if not participant:
        raise HTTPException(
            status_code=404,
            detail=f"Aucun participant trouvé avec le matricule '{clean_mat}'."
        )

    # Determine formation
    target_formation_id = req.id_formation
    if not target_formation_id:
        # Check active inscription
        insc = db.query(Inscription).filter(Inscription.id_participant == participant.id_participant).first()
        if not insc:
            raise HTTPException(
                status_code=400,
                detail=f"Le participant {participant.nom_complet} n'est inscrit à aucune formation active."
            )
        target_formation_id = insc.id_formation

    pointage = (
        db.query(Pointage)
        .filter(
            Pointage.id_participant == participant.id_participant,
            Pointage.id_formation == target_formation_id
        )
        .first()
    )
    if not pointage:
        pointage = Pointage(
            id_participant=participant.id_participant,
            id_formation=target_formation_id
        )
        db.add(pointage)
        db.flush()

    role = current_user.type_utilisateur
    success, msg, alert_type = _process_role_checkin(
        pointage=pointage,
        role=role,
        method="OCR_BADGE",
        user_id=current_user.id_utilisateur,
        db=db
    )

    return CheckInResult(
        success=success,
        message=msg,
        scan_type=role,
        participant=_build_participant_response(participant),
        pointage=_build_pointage_response(pointage),
        alert_type=alert_type
    )


@router.post("/manual-toggle", response_model=CheckInResult)
def manual_toggle(
    req: ManualCheckInRequest,
    db: Session = Depends(get_db),
    current_user: Utilisateur = Depends(get_current_user)
):
    """
    Manual toggle of presence by authorized staff.
    """
    pointage = (
        db.query(Pointage)
        .filter(
            Pointage.id_participant == req.id_participant,
            Pointage.id_formation == req.id_formation
        )
        .first()
    )
    if not pointage:
        pointage = Pointage(
            id_participant=req.id_participant,
            id_formation=req.id_formation
        )
        db.add(pointage)
        db.flush()

    if req.scan_type == "ENTREE_CCI":
        pointage.entree_cci = not pointage.entree_cci if req.toggle_value is None else req.toggle_value
    elif req.scan_type == "SESSION_SALLE":
        pointage.session = not pointage.session if req.toggle_value is None else req.toggle_value
        if pointage.session and pointage.nb_presences_salle == 0:
            pointage.nb_presences_salle = 1
    elif req.scan_type == "RESTAURATION":
        pointage.resto = not pointage.resto if req.toggle_value is None else req.toggle_value
        if pointage.resto and pointage.nb_passages_resto == 0:
            pointage.nb_passages_resto = 1

    pointage.derniere_mise_a_jour = datetime.utcnow()
    db.commit()
    db.refresh(pointage)

    return CheckInResult(
        success=True,
        message="Statut de pointage mis à jour manuellement",
        scan_type=req.scan_type,
        participant=_build_participant_response(pointage.participant),
        pointage=_build_pointage_response(pointage),
        alert_type="info"
    )


@router.get("/list", response_model=List[PointageResponse])
def get_pointages_list(
    id_formation: Optional[int] = None,
    filter_status: Optional[str] = Query(None, description="all, cci, session, resto, absent"),
    db: Session = Depends(get_db),
    current_user: Utilisateur = Depends(get_current_user)
):
    query = db.query(Pointage).join(Participant).join(Formation)
    if id_formation:
        query = query.filter(Pointage.id_formation == id_formation)
    
    if filter_status == "cci":
        query = query.filter(Pointage.entree_cci == True)
    elif filter_status == "session":
        query = query.filter(Pointage.session == True)
    elif filter_status == "resto":
        query = query.filter(Pointage.resto == True)
    elif filter_status == "absent":
        query = query.filter(Pointage.session == False, Pointage.entree_cci == False)

    records = query.order_by(Pointage.derniere_mise_a_jour.desc()).all()
    return [_build_pointage_response(p) for p in records]


@router.get("/stats", response_model=DashboardStats)
def get_dashboard_stats(
    id_formation: Optional[int] = None,
    db: Session = Depends(get_db),
    current_user: Utilisateur = Depends(get_current_user)
):
    """
    Real-time attendance metrics.
    """
    query_inscriptions = db.query(func.count(Inscription.id_inscription))
    query_pointages = db.query(Pointage)

    if id_formation:
        query_inscriptions = query_inscriptions.filter(Inscription.id_formation == id_formation)
        query_pointages = query_pointages.filter(Pointage.id_formation == id_formation)

    total_inscrits = query_inscriptions.scalar() or 0
    all_ptg = query_pointages.all()

    total_entrees_cci = sum(1 for p in all_ptg if p.entree_cci)
    total_presences_session = sum(1 for p in all_ptg if p.session)
    total_repas_servis = sum(p.nb_passages_resto for p in all_ptg)

    taux_presence = round((total_presences_session / total_inscrits * 100), 1) if total_inscrits > 0 else 0.0

    total_formations = db.query(func.count(Formation.id_formation)).scalar() or 0

    return DashboardStats(
        total_inscrits=total_inscrits,
        total_entrees_cci=total_entrees_cci,
        total_presences_session=total_presences_session,
        total_repas_servis=total_repas_servis,
        taux_presence_global=taux_presence,
        formations_actives=total_formations,
        sessions_aujourdhui=1
    )
