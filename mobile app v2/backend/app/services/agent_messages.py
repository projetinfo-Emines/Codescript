"""Structured output builder and queue for Agent Vision -> Agents IA (messages_agent) integration.

This module intentionally does NOT alter or migrate the shared PostgreSQL schema.
It builds normalized, self-contained JSON messages ready to be persisted into
`messages_agent` or consumed directly by the Django "Agents IA" admin interface.
"""

from __future__ import annotations

from collections import deque
from datetime import datetime, timezone
from threading import Lock
from typing import Any, Deque, Dict, List, Optional
from uuid import uuid4

from app.schemas import (
    AgentCandidateInfo,
    AgentContextInfo,
    AgentExtractedData,
    AgentHumanValidationInfo,
    AgentReviewMessage,
)


AGENT_SOURCE_VISION = "agent_vision_ocr"
AGENT_VERSION = "2.0"


class AgentMessageBuffer:
    """Thread-safe bounded buffer storing recent Agent Vision review messages."""

    def __init__(self, max_items: int = 200) -> None:
        self._lock = Lock()
        self._messages: Deque[AgentReviewMessage] = deque(maxlen=max_items)

    def append(self, message: AgentReviewMessage) -> AgentReviewMessage:
        with self._lock:
            self._messages.appendleft(message)
        return message

    def extend(self, messages: List[AgentReviewMessage]) -> None:
        with self._lock:
            for msg in messages:
                self._messages.appendleft(msg)

    def list_recent(
        self,
        *,
        limit: int = 50,
        id_formation: Optional[int] = None,
        issue_type: Optional[str] = None,
    ) -> List[AgentReviewMessage]:
        with self._lock:
            items = list(self._messages)
        if id_formation is not None:
            items = [m for m in items if m.context.id_formation == id_formation]
        if issue_type:
            items = [m for m in items if m.issue_type == issue_type]
        return items[: max(1, min(limit, 200))]

    def clear(self) -> None:
        with self._lock:
            self._messages.clear()


agent_message_buffer = AgentMessageBuffer()


def _coerce_candidate(raw: Dict[str, Any] | AgentCandidateInfo) -> AgentCandidateInfo:
    if isinstance(raw, AgentCandidateInfo):
        return raw
    return AgentCandidateInfo(
        id_participant=int(raw["id_participant"]),
        nom_complet=str(raw.get("nom_complet", "")),
        matricule=raw.get("matricule"),
        email=raw.get("email"),
        entreprise_nom=raw.get("entreprise_nom"),
        match_score=float(raw.get("match_score", 0.0)),
        inscribed_in_formation=bool(raw.get("inscribed_in_formation", False)),
    )


def build_sheet_agent_messages(
    *,
    recognized: List[Dict[str, Any]],
    unmatched: List[Dict[str, Any]],
    id_formation: int,
    nom_formation: str,
    target_field: str,
    user_role: str,
    user_id: Optional[int] = None,
    user_identifiant: Optional[str] = None,
) -> List[AgentReviewMessage]:
    """Build structured Agents IA review messages for ambiguous, unmatched, or uncertain sheet rows."""
    messages: List[AgentReviewMessage] = []
    now = datetime.now(timezone.utc)

    context = AgentContextInfo(
        flow="scan_sheet",
        id_formation=id_formation,
        nom_formation=nom_formation,
        target_field=target_field,
        user_role=user_role,
        triggered_by_user_id=user_id,
        triggered_by_identifiant=user_identifiant,
    )

    for item in unmatched:
        issue_type = item.get("issue_type") or "unmatched_participant"
        candidates = [_coerce_candidate(c) for c in item.get("candidates", [])]
        extracted_text = item.get("extracted_text", "")
        is_signed = bool(item.get("is_signed", False))
        match_score = float(item.get("match_score", 0.0))
        ocr_conf = float(item.get("ocr_confidence", 0.0))

        if issue_type == "ambiguous_name":
            cand_preview = ", ".join(
                f"{c.nom_complet} ({round(c.match_score)}%)" for c in candidates[:3]
            )
            summary = f"Nom ambigu sur feuille ({target_field}) : « {extracted_text} »"
            details = (
                f"Plusieurs participants proches ont été détectés pour « {extracted_text} » "
                f"dans la formation « {nom_formation} » : {cand_preview}."
            )
            severity = "action_required"
            recommended_action = "select_candidate"
            allowed_actions = ["select_candidate", "ignore_row"]
        else:
            summary = f"Participant non reconnu sur feuille ({target_field}) : « {extracted_text} »"
            details = item.get("reason") or (
                f"Aucune correspondance fiable trouvée pour « {extracted_text} » "
                f"dans la formation « {nom_formation} »."
            )
            severity = "action_required" if is_signed else "warning"
            recommended_action = "manual_match_or_register" if is_signed else "verify_or_ignore"
            allowed_actions = ["select_candidate", "create_or_enroll_participant", "ignore_row"]

        suggested_id = candidates[0].id_participant if candidates else item.get("best_candidate_id")

        messages.append(
            AgentReviewMessage(
                message_id=str(uuid4()),
                agent_source=AGENT_SOURCE_VISION,
                agent_version=AGENT_VERSION,
                issue_type=issue_type,
                severity=severity,
                status="pending_human_review",
                created_at=now,
                summary=summary,
                details=details,
                extracted_data=AgentExtractedData(
                    extracted_text=extracted_text,
                    is_signed=is_signed,
                    ocr_confidence=ocr_conf,
                    match_score=match_score,
                ),
                candidates=candidates,
                context=context,
                human_validation=AgentHumanValidationInfo(
                    required=True,
                    recommended_action=recommended_action,
                    allowed_actions=allowed_actions,
                    suggested_candidate_id=suggested_id,
                    payload_template={
                        "endpoint": "/api/pointages/commit-sheet",
                        "id_formation": id_formation,
                        "target_field": target_field,
                        "participant_ids": [suggested_id] if suggested_id else [],
                    },
                ),
            )
        )

    for row in recognized:
        if not row.get("uncertain"):
            continue

        is_signed = bool(row.get("is_signed", False))
        inscribed = bool(row.get("inscribed_in_formation", False))
        match_score = float(row.get("match_score", 0.0))
        ocr_conf = float(row.get("ocr_confidence", 0.0))

        if not is_signed:
            issue_type = "unsigned_entry"
            summary = f"Signature absente ou incertaine : {row['nom_complet']}"
            recommended_action = "verify_signature"
            allowed_actions = ["confirm_attendance", "reject_attendance"]
        elif not inscribed:
            issue_type = "unregistered_participant"
            summary = f"Participant reconnu mais non inscrit : {row['nom_complet']}"
            recommended_action = "verify_enrollment"
            allowed_actions = ["confirm_attendance", "enroll_and_confirm", "reject_attendance"]
        else:
            issue_type = "low_confidence_ocr"
            summary = f"Lecture OCR incertaine : « {row['extracted_text']} » -> {row['nom_complet']}"
            recommended_action = "confirm_identity"
            allowed_actions = ["confirm_attendance", "select_candidate", "reject_attendance"]

        candidate = AgentCandidateInfo(
            id_participant=int(row["id_participant"]),
            nom_complet=str(row["nom_complet"]),
            matricule=row.get("matricule"),
            entreprise_nom=row.get("entreprise_nom"),
            match_score=match_score,
            inscribed_in_formation=inscribed,
        )

        messages.append(
            AgentReviewMessage(
                message_id=str(uuid4()),
                agent_source=AGENT_SOURCE_VISION,
                agent_version=AGENT_VERSION,
                issue_type=issue_type,
                severity="warning",
                status="pending_human_review",
                created_at=now,
                summary=summary,
                details=row.get("uncertainty_reason")
                or f"Vérification humaine requise pour {row['nom_complet']} (score {match_score}%).",
                extracted_data=AgentExtractedData(
                    extracted_text=str(row.get("extracted_text", "")),
                    extracted_matricule=row.get("matricule"),
                    entreprise=row.get("entreprise_nom"),
                    is_signed=is_signed,
                    ocr_confidence=ocr_conf,
                    match_score=match_score,
                ),
                candidates=[candidate],
                context=context,
                human_validation=AgentHumanValidationInfo(
                    required=True,
                    recommended_action=recommended_action,
                    allowed_actions=allowed_actions,
                    suggested_candidate_id=candidate.id_participant,
                    payload_template={
                        "endpoint": "/api/pointages/commit-sheet",
                        "id_formation": id_formation,
                        "target_field": target_field,
                        "participant_ids": [candidate.id_participant],
                    },
                ),
            )
        )

    return messages


def build_badge_agent_messages(
    *,
    exists_in_db: bool,
    matricule: str,
    nom_complet: str,
    entreprise: Optional[str],
    confidence: float,
    ocr_uncertain: bool,
    uncertainty_reason: Optional[str],
    participant: Optional[Dict[str, Any]],
    possible_matches: List[AgentCandidateInfo],
    user_id: Optional[int] = None,
    user_identifiant: Optional[str] = None,
) -> List[AgentReviewMessage]:
    """Build structured Agents IA review messages for unknown, ambiguous, or low-confidence badges."""
    if exists_in_db and not ocr_uncertain:
        return []

    now = datetime.now(timezone.utc)
    context = AgentContextInfo(
        flow="scan_badge",
        id_formation=None,
        nom_formation=None,
        target_field="entree_cci",
        user_role="SECURITE",
        triggered_by_user_id=user_id,
        triggered_by_identifiant=user_identifiant,
    )

    candidates = list(possible_matches)
    if participant and not any(c.id_participant == participant["id_participant"] for c in candidates):
        candidates.insert(
            0,
            AgentCandidateInfo(
                id_participant=int(participant["id_participant"]),
                nom_complet=str(participant["nom_complet"]),
                matricule=participant.get("matricule"),
                email=participant.get("email"),
                entreprise_nom=participant.get("entreprise_nom"),
                match_score=100.0,
                inscribed_in_formation=False,
            ),
        )

    if not exists_in_db and len(possible_matches) > 0:
        issue_type = "ambiguous_name" if len(possible_matches) > 1 else "low_confidence_ocr"
        severity = "action_required"
        summary = f"Badge sans correspondance exacte mais candidat(s) proche(s) : {nom_complet or matricule or 'Inconnu'}"
        details = uncertainty_reason or (
            "Le matricule du badge n'a pas de correspondance exacte en base, "
            "mais un ou plusieurs participants similaires existent."
        )
        recommended_action = "verify_existing_or_create"
        allowed_actions = ["select_existing_participant", "create_walkin_participant", "rescan_badge"]
    elif ocr_uncertain:
        issue_type = "low_confidence_ocr"
        severity = "warning"
        summary = f"Lecture OCR badge incertaine ({round(confidence * 100)}%) : {nom_complet or matricule or 'Illisible'}"
        details = uncertainty_reason or "La confiance OCR du badge est insuffisante pour une validation automatique."
        recommended_action = "verify_badge_fields"
        allowed_actions = ["confirm_and_enroll", "edit_fields_manually", "rescan_badge"]
    else:
        issue_type = "unknown_badge"
        severity = "info"
        summary = f"Nouveau badge détecté à l'entrée CCI : {nom_complet or 'Inconnu'} ({matricule or 'sans matricule'})"
        details = "Participant absent de la base ; inscription sur place requise avec vérification d'identité."
        recommended_action = "create_walkin_participant"
        allowed_actions = ["create_walkin_participant", "reject_entry"]

    suggested_id = candidates[0].id_participant if candidates else None

    return [
        AgentReviewMessage(
            message_id=str(uuid4()),
            agent_source=AGENT_SOURCE_VISION,
            agent_version=AGENT_VERSION,
            issue_type=issue_type,
            severity=severity,
            status="pending_human_review",
            created_at=now,
            summary=summary,
            details=details,
            extracted_data=AgentExtractedData(
                extracted_text=nom_complet,
                extracted_matricule=matricule or None,
                entreprise=entreprise,
                ocr_confidence=confidence,
                match_score=candidates[0].match_score if candidates else 0.0,
            ),
            candidates=candidates,
            context=context,
            human_validation=AgentHumanValidationInfo(
                required=True,
                recommended_action=recommended_action,
                allowed_actions=allowed_actions,
                suggested_candidate_id=suggested_id,
                payload_template={
                    "endpoint": "/api/security/confirm-badge",
                    "exists_in_db": exists_in_db,
                    "id_participant": suggested_id,
                    "matricule": matricule or None,
                    "nom_complet": nom_complet or None,
                    "validate_attendance": True,
                },
            ),
        )
    ]


def to_messages_agent_record(message: AgentReviewMessage) -> Dict[str, Any]:
    """Serialize an AgentReviewMessage into a clean JSON-ready dict for Django / `messages_agent`."""
    return message.model_dump(mode="json")
