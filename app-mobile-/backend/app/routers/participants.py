import uuid
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Participant, Entreprise, Inscription, Pointage, Utilisateur
from app.schemas import (
    ParticipantResponse,
    SurPlaceRegistrationRequest,
    CheckInResult,
    PointageResponse
)
from app.auth import get_current_user, require_roles
from app.services.fuzzy_matcher import search_participant_trgm

router = APIRouter(prefix="/participants", tags=["Participants"])

@router.get("/search")
def search_participants(
    q: str = Query(..., min_length=1, description="Nom, prénom ou matricule"),
    id_formation: Optional[int] = Query(None, description="Filtrer par formation"),
    db: Session = Depends(get_db),
    current_user: Utilisateur = Depends(get_current_user)
):
    matches = search_participant_trgm(db, query_name=q, id_formation=id_formation, limit=10)
    return matches

@router.get("/formation/{id_formation}", response_model=List[ParticipantResponse])
def get_participants_by_formation(
    id_formation: int,
    db: Session = Depends(get_db),
    current_user: Utilisateur = Depends(get_current_user)
):
    participants = (
        db.query(Participant)
        .join(Inscription, Inscription.id_participant == Participant.id_participant)
        .filter(Inscription.id_formation == id_formation)
        .order_by(Participant.nom_complet.asc())
        .all()
    )
    result = []
    for p in participants:
        result.append(ParticipantResponse(
            id_participant=p.id_participant,
            nom_complet=p.nom_complet,
            email=p.email,
            matricule=p.matricule,
            id_entreprise=p.id_entreprise,
            nom_entreprise=p.entreprise.nom if p.entreprise else None
        ))
    return result

@router.post("/sur-place", response_model=CheckInResult)
def register_sur_place(
    req: SurPlaceRegistrationRequest,
    db: Session = Depends(get_db),
    current_user: Utilisateur = Depends(require_roles(["SECURITE", "FORMATEUR"]))
):
    """
    On-site (sur place) participant registration.
    Creates participant record, links or creates company, creates 'sur_place' inscription,
    and initializes pointages based on the user's role.
    """
    # 1. Check or create entreprise
    id_entreprise = None
    if req.nom_entreprise:
        ent = db.query(Entreprise).filter(Entreprise.nom.ilike(req.nom_entreprise.strip())).first()
        if not ent:
            ent = Entreprise(nom=req.nom_entreprise.strip())
            db.add(ent)
            db.flush()
        id_entreprise = ent.id_entreprise

    # 2. Check if participant exists by email or matricule
    participant = None
    if req.matricule:
        participant = db.query(Participant).filter(Participant.matricule == req.matricule.strip()).first()
    if not participant and req.email:
        participant = db.query(Participant).filter(Participant.email == req.email.strip()).first()

    if not participant:
        participant = Participant(
            nom_complet=req.nom_complet.strip(),
            email=req.email.strip() if req.email else None,
            matricule=req.matricule.strip() if req.matricule else f"MAT-{uuid.uuid4().hex[:6].upper()}",
            id_entreprise=id_entreprise
        )
        db.add(participant)
        db.flush()

    # 3. Create inscription if not already enrolled
    inscription = (
        db.query(Inscription)
        .filter(
            Inscription.id_participant == participant.id_participant,
            Inscription.id_formation == req.id_formation
        )
        .first()
    )
    if not inscription:
        token_qr = f"QR-SURPLACE-{uuid.uuid4().hex[:12].upper()}"
        inscription = Inscription(
            id_participant=participant.id_participant,
            id_formation=req.id_formation,
            type_inscription="sur_place",
            token_qr=token_qr
        )
        db.add(inscription)
        db.flush()

    # 4. Create or update pointage based on role
    pointage = (
        db.query(Pointage)
        .filter(
            Pointage.id_participant == participant.id_participant,
            Pointage.id_formation == req.id_formation
        )
        .first()
    )
    if not pointage:
        pointage = Pointage(
            id_participant=participant.id_participant,
            id_formation=req.id_formation,
            entree_cci=(current_user.type_utilisateur == "SECURITE"),
            session=(current_user.type_utilisateur == "FORMATEUR"),
            nb_presences_salle=1 if current_user.type_utilisateur == "FORMATEUR" else 0,
            resto=False,
            nb_passages_resto=0
        )
        db.add(pointage)
    else:
        if current_user.type_utilisateur == "SECURITE":
            pointage.entree_cci = True
        elif current_user.type_utilisateur == "FORMATEUR":
            pointage.session = True
            pointage.nb_presences_salle += 1

    db.commit()
    db.refresh(participant)
    db.refresh(pointage)

    return CheckInResult(
        success=True,
        message=f"Participant {participant.nom_complet} inscrit sur place avec succès",
        scan_type=f"INSCRIPTION_{current_user.type_utilisateur}",
        participant=ParticipantResponse(
            id_participant=participant.id_participant,
            nom_complet=participant.nom_complet,
            email=participant.email,
            matricule=participant.matricule,
            id_entreprise=participant.id_entreprise,
            nom_entreprise=participant.entreprise.nom if participant.entreprise else None
        ),
        pointage=PointageResponse(
            id_pointage=pointage.id_pointage,
            id_participant=pointage.id_participant,
            nom_participant=participant.nom_complet,
            matricule=participant.matricule,
            email=participant.email,
            nom_entreprise=participant.entreprise.nom if participant.entreprise else None,
            id_formation=pointage.id_formation,
            nom_formation=pointage.formation.nom_formation,
            resto=pointage.resto,
            session=pointage.session,
            entree_cci=pointage.entree_cci,
            nb_passages_resto=pointage.nb_passages_resto,
            nb_presences_salle=pointage.nb_presences_salle,
            derniere_mise_a_jour=pointage.derniere_mise_a_jour
        ),
        alert_type="success"
    )
