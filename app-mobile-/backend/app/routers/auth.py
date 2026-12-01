from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Utilisateur, Formateur
from app.schemas import Token, LoginRequest, UserResponse
from app.auth import verify_password, create_access_token, get_current_user

router = APIRouter(prefix="/auth", tags=["Authentification"])

@router.post("/login", response_model=Token)
def login(login_req: LoginRequest, db: Session = Depends(get_db)):
    user = db.query(Utilisateur).filter(Utilisateur.identifiant == login_req.identifiant).first()
    if not user or not verify_password(login_req.mot_de_passe, user.mot_de_passe_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Identifiant ou mot de passe incorrect",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    # If OAuth2PasswordRequestForm is also used:
    token_payload = {
        "sub": user.identifiant,
        "role": user.type_utilisateur,
        "user_id": user.id_utilisateur
    }
    
    nom_formateur = None
    if user.id_formateur:
        formateur = db.query(Formateur).filter(Formateur.id_formateur == user.id_formateur).first()
        if formateur:
            nom_formateur = formateur.nom_complet
            token_payload["id_formateur"] = user.id_formateur
            token_payload["nom_formateur"] = nom_formateur

    access_token = create_access_token(data=token_payload)

    return Token(
        access_token=access_token,
        token_type="bearer",
        user_id=user.id_utilisateur,
        identifiant=user.identifiant,
        role=user.type_utilisateur,
        id_formateur=user.id_formateur,
        nom_formateur=nom_formateur
    )

@router.get("/me", response_model=UserResponse)
def get_current_user_profile(current_user: Utilisateur = Depends(get_current_user)):
    return current_user
