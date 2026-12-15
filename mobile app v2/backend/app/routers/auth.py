"""Authentication, health diagnostics, formations, entreprises, and dashboard summary routes."""

from datetime import date
from typing import List, Optional

import httpx
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, text
from sqlalchemy.orm import Session, joinedload

from app.auth import create_access_token, get_current_user, verify_password
from app.config import settings
from app.database import get_db
from app.models import (
    Entreprise,
    Formateur,
    Formation,
    Inscription,
    Participant,
    Pointage,
    Salle,
    SessionFormation,
    Utilisateur,
)
from app.schemas import (
    DashboardSummaryOut,
    EntrepriseOut,
    FormationOut,
    HealthResponse,
    LoginRequest,
    LoginResponse,
    RecentPointageOut,
    UserInfo,
)


router = APIRouter(tags=["auth & metadata"])


ROLE_TARGET_FIELD = {
    "SECURITE": "entree_cci",
    "FORMATEUR": "session",
    "RESTAU": "resto",
}


def _build_user_info(user: Utilisateur, db: Session) -> UserInfo:
    nom_affiche = user.identifiant.capitalize()
    if user.id_formateur:
        formateur = db.query(Formateur).filter(Formateur.id_formateur == user.id_formateur).first()
        if formateur:
            nom_affiche = formateur.nom_complet
    elif user.type_utilisateur == "SECURITE":
        nom_affiche = "Agent Sécurité CCI"
    elif user.type_utilisateur == "RESTAU":
        nom_affiche = "Agent Restauration"

    return UserInfo(
        id_utilisateur=user.id_utilisateur,
        identifiant=user.identifiant,
        type_utilisateur=user.type_utilisateur,
        id_formateur=user.id_formateur,
        nom_affiche=nom_affiche,
        allowed_target_field=ROLE_TARGET_FIELD.get(user.type_utilisateur),
    )


def build_formation_out(formation: Formation, db: Session) -> FormationOut:
    today = date.today()
    next_session = (
        db.query(SessionFormation)
        .options(joinedload(SessionFormation.salle), joinedload(SessionFormation.formateur))
        .filter(
            SessionFormation.id_formation == formation.id_formation,
            SessionFormation.date_session >= today,
        )
        .order_by(SessionFormation.date_session.asc(), SessionFormation.heure_debut.asc())
        .first()
    )
    if not next_session:
        next_session = (
            db.query(SessionFormation)
            .options(joinedload(SessionFormation.salle), joinedload(SessionFormation.formateur))
            .filter(SessionFormation.id_formation == formation.id_formation)
            .order_by(SessionFormation.date_session.desc(), SessionFormation.heure_debut.asc())
            .first()
        )

    inscrits_count = (
        db.query(func.count(Inscription.id_inscription))
        .filter(Inscription.id_formation == formation.id_formation)
        .scalar()
        or 0
    )
    presents_count = (
        db.query(func.count(Pointage.id_pointage))
        .filter(
            Pointage.id_formation == formation.id_formation,
            (Pointage.entree_cci.is_(True)) | (Pointage.session.is_(True)) | (Pointage.resto.is_(True)),
        )
        .scalar()
        or 0
    )

    return FormationOut(
        id_formation=formation.id_formation,
        nom_formation=formation.nom_formation,
        description=formation.description,
        prochaine_session_date=next_session.date_session if next_session else None,
        prochaine_session_debut=next_session.heure_debut if next_session else None,
        prochaine_session_fin=next_session.heure_fin if next_session else None,
        salle_nom=next_session.salle.nom_salle if next_session and next_session.salle else None,
        formateur_nom=(
            next_session.formateur.nom_complet
            if next_session and next_session.formateur
            else None
        ),
        capacite=next_session.salle.capacite if next_session and next_session.salle else None,
        inscrits_count=int(inscrits_count),
        presents_count=int(presents_count),
    )


@router.get("/health", response_model=HealthResponse)
def health_check(db: Session = Depends(get_db)) -> HealthResponse:
    db_status = "ok"
    try:
        db.execute(text("SELECT 1"))
    except Exception as exc:
        db_status = f"error: {exc}"

    ollama_status = "unavailable"
    model_ready = False
    try:
        resp = httpx.get(f"{settings.OLLAMA_HOST.rstrip('/')}/api/tags", timeout=3.0)
        if resp.status_code == 200:
            ollama_status = "ok"
            models = [m.get("name", "") for m in resp.json().get("models", [])]
            target = settings.OLLAMA_MODEL
            model_ready = any(m == target or m.startswith(f"{target}:") for m in models)
        else:
            ollama_status = f"http_{resp.status_code}"
    except Exception:
        ollama_status = "unreachable"

    overall = "ok" if db_status == "ok" else "degraded"
    return HealthResponse(
        status=overall,
        database=db_status,
        ollama=ollama_status,
        ollama_model=settings.OLLAMA_MODEL,
        ollama_model_ready=model_ready,
    )


@router.post("/auth/login", response_model=LoginResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)) -> LoginResponse:
    ident = payload.identifiant.strip().lower()
    user = (
        db.query(Utilisateur)
        .filter(func.lower(Utilisateur.identifiant) == ident)
        .first()
    )
    if not user or not verify_password(payload.mot_de_passe, user.mot_de_passe_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Identifiant ou mot de passe incorrect.",
        )

    token = create_access_token(user)
    return LoginResponse(
        access_token=token,
        token_type="bearer",
        user=_build_user_info(user, db),
    )


@router.get("/auth/me", response_model=UserInfo)
def get_me(
    current_user: Utilisateur = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserInfo:
    return _build_user_info(current_user, db)


@router.get("/formations", response_model=List[FormationOut])
def list_formations(
    _current_user: Utilisateur = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> List[FormationOut]:
    formations = db.query(Formation).order_by(Formation.id_formation.asc()).all()
    return [build_formation_out(f, db) for f in formations]


@router.get("/entreprises", response_model=List[EntrepriseOut])
def list_entreprises(
    _current_user: Utilisateur = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> List[EntrepriseOut]:
    rows = db.query(Entreprise).order_by(Entreprise.id_entreprise.asc()).all()
    return [
        EntrepriseOut(id_entreprise=e.id_entreprise, nom=e.nom, type_organisme=e.type_organisme)
        for e in rows
    ]


@router.get("/dashboard/summary", response_model=DashboardSummaryOut)
def dashboard_summary(
    id_formation: Optional[int] = Query(default=None),
    current_user: Utilisateur = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DashboardSummaryOut:
    user_info = _build_user_info(current_user, db)

    formation: Optional[Formation] = None
    if id_formation is not None:
        formation = db.query(Formation).filter(Formation.id_formation == id_formation).first()
    else:
        today = date.today()
        sess = (
            db.query(SessionFormation)
            .filter(SessionFormation.date_session >= today)
            .order_by(SessionFormation.date_session.asc(), SessionFormation.heure_debut.asc())
            .first()
        )
        if sess:
            formation = db.query(Formation).filter(Formation.id_formation == sess.id_formation).first()
        if not formation:
            formation = db.query(Formation).order_by(Formation.id_formation.asc()).first()

    active_out = build_formation_out(formation, db) if formation else None
    fid = formation.id_formation if formation else None

    ins_q = db.query(func.count(Inscription.id_inscription))
    pt_base = db.query(Pointage)
    if fid is not None:
        ins_q = ins_q.filter(Inscription.id_formation == fid)
        pt_base = pt_base.filter(Pointage.id_formation == fid)

    total_inscrits = int(ins_q.scalar() or 0)
    all_pts = pt_base.all()
    total_entree = sum(1 for p in all_pts if p.entree_cci)
    total_session = sum(1 for p in all_pts if p.session)
    total_resto = sum(1 for p in all_pts if p.resto)

    if current_user.type_utilisateur == "SECURITE":
        total_emarges = total_entree
    elif current_user.type_utilisateur == "FORMATEUR":
        total_emarges = total_session
    else:
        total_emarges = total_resto

    recent_q = (
        db.query(Pointage)
        .options(
            joinedload(Pointage.participant).joinedload(Participant.entreprise),
            joinedload(Pointage.formation),
        )
        .order_by(Pointage.id_pointage.desc())
    )
    if fid is not None:
        recent_q = recent_q.filter(Pointage.id_formation == fid)
    if current_user.type_utilisateur == "SECURITE":
        recent_q = recent_q.filter(Pointage.entree_cci.is_(True))
    elif current_user.type_utilisateur == "FORMATEUR":
        recent_q = recent_q.filter(Pointage.session.is_(True))
    elif current_user.type_utilisateur == "RESTAU":
        recent_q = recent_q.filter(Pointage.resto.is_(True))
    recent_rows = recent_q.limit(10).all()

    recent_out = [
        RecentPointageOut(
            id_pointage=pt.id_pointage,
            id_participant=pt.id_participant,
            id_formation=pt.id_formation,
            nom_complet=pt.participant.nom_complet if pt.participant else "",
            matricule=pt.participant.matricule if pt.participant else None,
            entreprise_nom=(
                pt.participant.entreprise.nom
                if pt.participant and pt.participant.entreprise
                else None
            ),
            nom_formation=pt.formation.nom_formation if pt.formation else "",
            entree_cci=pt.entree_cci,
            session=pt.session,
            resto=pt.resto,
            nb_presences_salle=pt.nb_presences_salle,
            nb_passages_resto=pt.nb_passages_resto,
        )
        for pt in recent_rows
    ]

    return DashboardSummaryOut(
        user=user_info,
        active_formation=active_out,
        total_inscrits=total_inscrits,
        total_emarges=total_emarges,
        total_entree_cci=total_entree,
        total_session=total_session,
        total_resto=total_resto,
        recent_pointages=recent_out,
    )
