"""Pydantic schemas for request validation and API responses."""

from datetime import date, datetime, time
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class LoginRequest(BaseModel):
    identifiant: str = Field(..., min_length=1, max_length=100)
    mot_de_passe: str = Field(..., min_length=1, max_length=255)


class UserInfo(BaseModel):
    id_utilisateur: int
    identifiant: str
    type_utilisateur: str
    id_formateur: Optional[int] = None
    nom_affiche: str
    allowed_target_field: Optional[str] = None


class LoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserInfo


class HealthResponse(BaseModel):
    status: str
    database: str
    ollama: str
    ollama_model: str
    ollama_model_ready: bool


class EntrepriseOut(BaseModel):
    id_entreprise: int
    nom: str
    type_organisme: Optional[str] = None


class FormationOut(BaseModel):
    id_formation: int
    nom_formation: str
    description: Optional[str] = None
    prochaine_session_date: Optional[date] = None
    prochaine_session_debut: Optional[time] = None
    prochaine_session_fin: Optional[time] = None
    salle_nom: Optional[str] = None
    formateur_nom: Optional[str] = None
    capacite: Optional[int] = None
    inscrits_count: int = 0
    presents_count: int = 0


class RecentPointageOut(BaseModel):
    id_pointage: int
    id_participant: int
    id_formation: int
    nom_complet: str
    matricule: Optional[str] = None
    entreprise_nom: Optional[str] = None
    nom_formation: str
    entree_cci: bool
    session: bool
    resto: bool
    nb_presences_salle: int
    nb_passages_resto: int


class DashboardSummaryOut(BaseModel):
    user: UserInfo
    active_formation: Optional[FormationOut] = None
    total_inscrits: int
    total_emarges: int
    total_entree_cci: int
    total_session: int
    total_resto: int
    recent_pointages: List[RecentPointageOut]


class ScanQrRequest(BaseModel):
    token_qr: str = Field(..., min_length=1, max_length=200)


class ScanQrResponse(BaseModel):
    id_participant: int
    nom_complet: str
    matricule: Optional[str] = None
    email: Optional[str] = None
    entreprise_nom: Optional[str] = None
    entreprise_type: Optional[str] = None
    id_formation: int
    nom_formation: str
    salle_nom: Optional[str] = None
    date_session: Optional[date] = None
    heure_debut: Optional[time] = None
    heure_fin: Optional[time] = None
    id_inscription: int
    type_inscription: str
    token_qr: str
    already_checked_in: bool = False


class CheckinQrRequest(BaseModel):
    token_qr: Optional[str] = None
    id_participant: Optional[int] = None
    id_formation: Optional[int] = None


class CheckinQrResponse(BaseModel):
    message: str
    checked_in_at: datetime
    id_pointage: int
    id_participant: int
    nom_complet: str
    matricule: Optional[str] = None
    entreprise_nom: Optional[str] = None
    id_formation: int
    nom_formation: str
    salle_nom: Optional[str] = None
    entree_cci: bool
    session: bool
    resto: bool


class BadgeOcrData(BaseModel):
    matricule: str = ""
    nom_complet: str = ""
    entreprise: Optional[str] = None
    confidence: float = 0.0


class ParticipantSummaryOut(BaseModel):
    id_participant: int
    nom_complet: str
    matricule: Optional[str] = None
    email: Optional[str] = None
    id_entreprise: Optional[int] = None
    entreprise_nom: Optional[str] = None


class AgentCandidateInfo(BaseModel):
    id_participant: int
    nom_complet: str
    matricule: Optional[str] = None
    email: Optional[str] = None
    entreprise_nom: Optional[str] = None
    match_score: float = 0.0
    inscribed_in_formation: bool = False


class AgentExtractedData(BaseModel):
    extracted_text: str = ""
    extracted_matricule: Optional[str] = None
    entreprise: Optional[str] = None
    is_signed: Optional[bool] = None
    ocr_confidence: Optional[float] = None
    match_score: Optional[float] = None


class AgentContextInfo(BaseModel):
    flow: str
    id_formation: Optional[int] = None
    nom_formation: Optional[str] = None
    target_field: str
    user_role: str
    triggered_by_user_id: Optional[int] = None
    triggered_by_identifiant: Optional[str] = None


class AgentHumanValidationInfo(BaseModel):
    required: bool = True
    recommended_action: str
    allowed_actions: List[str] = Field(default_factory=list)
    suggested_candidate_id: Optional[int] = None
    payload_template: Dict[str, Any] = Field(default_factory=dict)


class AgentReviewMessage(BaseModel):
    """Structured output contract ready for PostgreSQL `messages_agent` and Django Agents IA page."""

    message_id: str
    agent_source: str = "agent_vision_ocr"
    agent_version: str = "2.0"
    issue_type: str
    severity: str = "warning"
    status: str = "pending_human_review"
    created_at: datetime
    summary: str
    details: str
    extracted_data: AgentExtractedData
    candidates: List[AgentCandidateInfo] = Field(default_factory=list)
    context: AgentContextInfo
    human_validation: AgentHumanValidationInfo


class AgentMessageReportRequest(BaseModel):
    """Payload to submit or escalate an Agent Vision review message toward the Agents IA hub."""

    issue_type: str = Field(..., min_length=1, max_length=60)
    summary: str = Field(..., min_length=1, max_length=255)
    details: str = Field(..., min_length=1, max_length=2000)
    id_formation: Optional[int] = None
    nom_formation: Optional[str] = None
    target_field: Optional[str] = None
    extracted_data: AgentExtractedData = Field(default_factory=AgentExtractedData)
    candidates: List[AgentCandidateInfo] = Field(default_factory=list)
    recommended_action: Optional[str] = None
    suggested_candidate_id: Optional[int] = None


class AgentMessageReportResponse(BaseModel):
    queued: bool = True
    message: str
    agent_message: AgentReviewMessage


class ScanBadgeResponse(BaseModel):
    exists_in_db: bool
    ocr: BadgeOcrData
    participant: Optional[ParticipantSummaryOut] = None
    formations: List[FormationOut]
    entreprises: List[EntrepriseOut]
    ocr_uncertain: bool = False
    uncertainty_reason: Optional[str] = None
    possible_matches: List[AgentCandidateInfo] = Field(default_factory=list)
    agent_messages: List[AgentReviewMessage] = Field(default_factory=list)


class ConfirmBadgeRequest(BaseModel):
    exists_in_db: bool
    id_participant: Optional[int] = None
    matricule: Optional[str] = Field(default=None, max_length=50)
    nom_complet: Optional[str] = Field(default=None, max_length=150)
    email: Optional[str] = Field(default=None, max_length=150)
    id_entreprise: Optional[int] = None
    entreprise_nom: Optional[str] = Field(default=None, max_length=150)
    id_formation: int
    validate_attendance: bool = True


class ConfirmBadgeResponse(BaseModel):
    message: str
    created_participant: bool
    participant: ParticipantSummaryOut
    id_formation: int
    nom_formation: str
    type_inscription: str
    entree_cci: bool
    id_pointage: Optional[int] = None


class SheetRecognizedRow(BaseModel):
    id_participant: int
    nom_complet: str
    matricule: Optional[str] = None
    entreprise_nom: Optional[str] = None
    extracted_text: str
    is_signed: bool
    match_score: float
    ocr_confidence: float = 1.0
    uncertain: bool = False
    uncertainty_reason: Optional[str] = None
    auto_selectable: bool = True
    inscribed_in_formation: bool = False
    already_marked: bool = False
    recently_marked: bool = False


class SheetUnmatchedRow(BaseModel):
    extracted_text: str
    is_signed: bool
    best_candidate_id: Optional[int] = None
    best_candidate_name: Optional[str] = None
    match_score: float = 0.0
    ocr_confidence: float = 0.0
    issue_type: str = "unmatched_participant"
    candidates: List[AgentCandidateInfo] = Field(default_factory=list)
    reason: str


class ScanSheetResponse(BaseModel):
    scan_id: str = ""
    vision_status: str = "aucun_cas"
    vision_pending_count: int = 0
    vision_message_ids: List[int] = Field(default_factory=list)
    vision_detail: Optional[str] = None
    id_formation: int
    nom_formation: str
    target_field: str
    total_detected: int
    recognized_count: int
    unmatched_count: int
    uncertain_count: int = 0
    ambiguous_count: int = 0
    recognized: List[SheetRecognizedRow]
    unmatched: List[SheetUnmatchedRow]
    all_participants: List[ParticipantSummaryOut]
    agent_messages: List[AgentReviewMessage] = Field(default_factory=list)


class VisionDecisionsRequest(BaseModel):
    scan_id: str = Field(..., min_length=8, max_length=90)
    id_formation: int
    target_field: str


class CommitSheetRequest(BaseModel):
    scan_id: Optional[str] = Field(default=None, max_length=90)
    id_formation: int
    target_field: Optional[str] = None
    participant_ids: List[int] = Field(..., min_length=1)
    force: bool = False


class CommittedDetail(BaseModel):
    id_participant: int
    nom_complet: str
    id_pointage: int
    entree_cci: bool
    session: bool
    resto: bool
    nb_presences_salle: int
    nb_passages_resto: int


class CommitSheetResponse(BaseModel):
    message: str
    id_formation: int
    target_field: str
    committed_ids: List[int]
    committed_count: int
    skipped_cooldown: List[int]
    details: List[CommittedDetail]
