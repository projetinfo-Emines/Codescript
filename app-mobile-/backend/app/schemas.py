from datetime import datetime, date, time
from typing import Optional, List
from pydantic import BaseModel, EmailStr, Field

# Auth Schemas
class Token(BaseModel):
    access_token: str
    token_type: str
    user_id: int
    identifiant: str
    role: str
    id_formateur: Optional[int] = None
    nom_formateur: Optional[str] = None

class TokenData(BaseModel):
    identifiant: Optional[str] = None
    role: Optional[str] = None
    user_id: Optional[int] = None

class LoginRequest(BaseModel):
    identifiant: str
    mot_de_passe: str

# User Schemas
class UserResponse(BaseModel):
    id_utilisateur: int
    identifiant: str
    type_utilisateur: str
    id_formateur: Optional[int] = None

    class Config:
        from_attributes = True

# Entreprise Schemas
class EntrepriseBase(BaseModel):
    nom: str
    type_organisme: Optional[str] = None

class EntrepriseResponse(EntrepriseBase):
    id_entreprise: int

    class Config:
        from_attributes = True

# Formation & Session Schemas
class FormationBase(BaseModel):
    nom_formation: str
    description: Optional[str] = None

class FormationResponse(FormationBase):
    id_formation: int

    class Config:
        from_attributes = True

class SessionResponse(BaseModel):
    id_session: int
    id_formation: int
    nom_formation: str
    id_salle: int
    nom_salle: str
    id_formateur: int
    nom_formateur: str
    date_session: date
    heure_debut: time
    heure_fin: time

    class Config:
        from_attributes = True

# Participant Schemas
class ParticipantBase(BaseModel):
    nom_complet: str
    email: Optional[str] = None
    matricule: Optional[str] = None
    id_entreprise: Optional[int] = None

class ParticipantCreate(ParticipantBase):
    nom_entreprise: Optional[str] = None

class ParticipantResponse(ParticipantBase):
    id_participant: int
    nom_entreprise: Optional[str] = None

    class Config:
        from_attributes = True

# Pointage Schemas
class PointageResponse(BaseModel):
    id_pointage: int
    id_participant: int
    nom_participant: str
    matricule: Optional[str] = None
    email: Optional[str] = None
    nom_entreprise: Optional[str] = None
    id_formation: int
    nom_formation: str
    resto: bool
    session: bool
    entree_cci: bool
    nb_passages_resto: int
    nb_presences_salle: int
    derniere_mise_a_jour: datetime

    class Config:
        from_attributes = True

# Check-in Requests
class QRCheckInRequest(BaseModel):
    token_qr: str
    id_formation: Optional[int] = None
    action_type: Optional[str] = None  # Auto-inferred from role if omitted

class BadgeOCRCheckInRequest(BaseModel):
    matricule: str
    nom_complet: Optional[str] = None
    id_formation: Optional[int] = None
    action_type: Optional[str] = None

class ManualCheckInRequest(BaseModel):
    id_participant: int
    id_formation: int
    scan_type: str  # 'ENTREE_CCI', 'SESSION_SALLE', 'RESTAURATION'
    toggle_value: Optional[bool] = None

class SurPlaceRegistrationRequest(BaseModel):
    id_formation: int
    nom_complet: str
    email: Optional[str] = None
    matricule: Optional[str] = None
    nom_entreprise: Optional[str] = None

class CheckInResult(BaseModel):
    success: bool
    message: str
    scan_type: str
    participant: Optional[ParticipantResponse] = None
    pointage: Optional[PointageResponse] = None
    alert_type: str = "info"  # "success", "warning", "error", "info"

# OCR Agent Schemas
class ExtractedBadgeData(BaseModel):
    matricule: Optional[str] = Field(None, description="Physical Badge ID or student/staff number")
    nom_complet: Optional[str] = Field(None, description="Full name printed on the badge")
    organisme: Optional[str] = Field(None, description="Company, University or department name")
    confidence: float = Field(0.0, description="Confidence score from 0.0 to 1.0")

class ExtractedHandwrittenRow(BaseModel):
    nom_detecte: str = Field(..., description="Handwritten participant name detected on the sheet")
    a_signe: bool = Field(True, description="Whether a valid signature/check mark is present")
    heure_detectee: Optional[str] = Field(None, description="Detected arrival time if specified")
    confidence: float = Field(0.85, description="Confidence score")

class MatchedParticipantRow(BaseModel):
    id_participant: Optional[int] = None
    nom_detecte: str
    nom_complet_db: Optional[str] = None
    matricule: Optional[str] = None
    nom_entreprise: Optional[str] = None
    a_signe: bool
    similarity_score: float
    is_matched: bool
    deja_present: bool = False
    selected_for_commit: bool = True

class HandwrittenSheetOCRResponse(BaseModel):
    id_formation: int
    total_detected: int
    total_matched: int
    rows: List[MatchedParticipantRow]

class CommitAttendanceBatchRequest(BaseModel):
    id_formation: int
    participant_ids: List[int]

# Dashboard Stats Schemas
class DashboardStats(BaseModel):
    total_inscrits: int
    total_entrees_cci: int
    total_presences_session: int
    total_repas_servis: int
    taux_presence_global: float
    formations_actives: int
    sessions_aujourdhui: int
