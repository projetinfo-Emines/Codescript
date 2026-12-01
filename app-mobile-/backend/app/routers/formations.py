from typing import List, Optional
from datetime import date
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Formation, SessionModel, Salle, Formateur, Utilisateur
from app.schemas import FormationResponse, SessionResponse
from app.auth import get_current_user

router = APIRouter(prefix="/formations", tags=["Formations & Sessions"])

@router.get("", response_model=List[FormationResponse])
def list_formations(db: Session = Depends(get_db)):
    return db.query(Formation).order_by(Formation.id_formation.asc()).all()

@router.get("/{id_formation}", response_model=FormationResponse)
def get_formation(id_formation: int, db: Session = Depends(get_db)):
    f = db.query(Formation).filter(Formation.id_formation == id_formation).first()
    if not f:
        raise HTTPException(status_code=404, detail="Formation non trouvée")
    return f

@router.get("/sessions/list", response_model=List[SessionResponse])
def list_sessions(
    id_formation: Optional[int] = None,
    session_date: Optional[date] = None,
    db: Session = Depends(get_db),
    current_user: Utilisateur = Depends(get_current_user)
):
    query = db.query(SessionModel).join(Formation).join(Salle).join(Formateur)
    
    # If the current user is a trainer (FORMATEUR), restrict to their assigned sessions by default
    if current_user.type_utilisateur == "FORMATEUR" and current_user.id_formateur:
        query = query.filter(SessionModel.id_formateur == current_user.id_formateur)
        
    if id_formation:
        query = query.filter(SessionModel.id_formation == id_formation)
    if session_date:
        query = query.filter(SessionModel.date_session == session_date)

    sessions = query.order_by(SessionModel.date_session.desc(), SessionModel.heure_debut.asc()).all()

    result = []
    for s in sessions:
        result.append(SessionResponse(
            id_session=s.id_session,
            id_formation=s.id_formation,
            nom_formation=s.formation.nom_formation,
            id_salle=s.id_salle,
            nom_salle=s.salle.nom_salle,
            id_formateur=s.id_formateur,
            nom_formateur=s.formateur.nom_complet,
            date_session=s.date_session,
            heure_debut=s.heure_debut,
            heure_fin=s.heure_fin
        ))
    return result
