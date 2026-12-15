"""Structured Agent Vision -> Agents IA (messages_agent) review message routes."""

from datetime import datetime, timezone
from typing import Dict, List, Optional
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.auth import get_current_user
from app.database import get_db
from app.models import Formation, Utilisateur
from app.schemas import (
    AgentContextInfo,
    AgentHumanValidationInfo,
    AgentMessageReportRequest,
    AgentMessageReportResponse,
    AgentReviewMessage,
)
from app.services.agent_messages import (
    AGENT_SOURCE_VISION,
    AGENT_VERSION,
    agent_message_buffer,
)


router = APIRouter(
    prefix="/agent-vision",
    tags=["agent-vision"],
)

ROLE_TO_TARGET: Dict[str, str] = {
    "SECURITE": "entree_cci",
    "FORMATEUR": "session",
    "RESTAU": "resto",
}


@router.get("/messages", response_model=List[AgentReviewMessage])
def list_agent_vision_messages(
    id_formation: Optional[int] = Query(default=None),
    issue_type: Optional[str] = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    _current_user: Utilisateur = Depends(get_current_user),
) -> List[AgentReviewMessage]:
    """Return recent structured review messages emitted by the Vision OCR agent.

    Ready to be polled by Django's 'Agents IA' admin page or mapped to `messages_agent`.
    """
    return agent_message_buffer.list_recent(
        limit=limit,
        id_formation=id_formation,
        issue_type=issue_type,
    )


@router.post(
    "/messages",
    response_model=AgentMessageReportResponse,
    status_code=status.HTTP_201_CREATED,
)
def report_agent_vision_message(
    payload: AgentMessageReportRequest,
    current_user: Utilisateur = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AgentMessageReportResponse:
    """Queue a structured human-review request from the Vision OCR workflow."""
    allowed_target = ROLE_TO_TARGET.get(current_user.type_utilisateur)
    if not allowed_target:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Rôle non autorisé : {current_user.type_utilisateur}.",
        )

    if payload.target_field and payload.target_field.strip().lower() != allowed_target:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=(
                f"Le rôle '{current_user.type_utilisateur}' ne peut signaler que des pointages "
                f"de type '{allowed_target}'."
            ),
        )

    nom_formation = payload.nom_formation
    if payload.id_formation is not None and not nom_formation:
        formation = (
            db.query(Formation).filter(Formation.id_formation == payload.id_formation).first()
        )
        if formation:
            nom_formation = formation.nom_formation

    flow = "scan_badge" if allowed_target == "entree_cci" else "scan_sheet"
    suggested_id = payload.suggested_candidate_id or (
        payload.candidates[0].id_participant if payload.candidates else None
    )

    msg = AgentReviewMessage(
        message_id=str(uuid4()),
        agent_source=AGENT_SOURCE_VISION,
        agent_version=AGENT_VERSION,
        issue_type=payload.issue_type.strip(),
        severity="action_required",
        status="pending_human_review",
        created_at=datetime.now(timezone.utc),
        summary=payload.summary.strip(),
        details=payload.details.strip(),
        extracted_data=payload.extracted_data,
        candidates=payload.candidates,
        context=AgentContextInfo(
            flow=flow,
            id_formation=payload.id_formation,
            nom_formation=nom_formation,
            target_field=allowed_target,
            user_role=current_user.type_utilisateur,
            triggered_by_user_id=current_user.id_utilisateur,
            triggered_by_identifiant=current_user.identifiant,
        ),
        human_validation=AgentHumanValidationInfo(
            required=True,
            recommended_action=payload.recommended_action or "select_candidate",
            allowed_actions=["select_candidate", "confirm_attendance", "ignore_row"],
            suggested_candidate_id=suggested_id,
            payload_template={
                "endpoint": "/api/security/confirm-badge"
                if flow == "scan_badge"
                else "/api/pointages/commit-sheet",
                "id_formation": payload.id_formation,
                "target_field": allowed_target,
                "participant_ids": [suggested_id] if suggested_id else [],
            },
        ),
    )
    agent_message_buffer.append(msg)

    return AgentMessageReportResponse(
        queued=True,
        message="Demande de validation structurée transmise à la file Agents IA.",
        agent_message=msg,
    )
