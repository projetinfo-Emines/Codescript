"""Unit tests for Vision OCR reliability, similar-name ambiguity detection, and Agents IA payloads."""

from pathlib import Path
import sys

BACKEND_ROOT = Path(__file__).resolve().parent.parent
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.services.agent_messages import (
    AGENT_SOURCE_VISION,
    build_badge_agent_messages,
    build_sheet_agent_messages,
    to_messages_agent_record,
)
from app.services.ocr_agent import (
    BadgeExtractionSchema,
    SheetRowSchema,
    evaluate_badge_match,
    resolve_sheet_rows,
)


SAMPLE_CANDIDATES = [
    {
        "id_participant": 1,
        "nom_complet": "Amine El Amrani",
        "matricule": "OCP-9482",
        "email": "amine.elamrani@ocpgroup.ma",
        "entreprise_nom": "OCP Group",
        "inscribed_in_formation": True,
        "already_marked": False,
        "recently_marked": False,
    },
    {
        "id_participant": 2,
        "nom_complet": "Amin El Amraoui",
        "matricule": "OCP-9483",
        "email": "amin.elamraoui@ocpgroup.ma",
        "entreprise_nom": "OCP Group",
        "inscribed_in_formation": True,
        "already_marked": False,
        "recently_marked": False,
    },
    {
        "id_participant": 3,
        "nom_complet": "Nadia El Mansouri",
        "matricule": "OCP-7241",
        "email": "nadia.elmansouri@ocpgroup.ma",
        "entreprise_nom": "OCP Group",
        "inscribed_in_formation": True,
        "already_marked": False,
        "recently_marked": False,
    },
    {
        "id_participant": 4,
        "nom_complet": "Sarah Bennani",
        "matricule": "OCP-4821",
        "email": "sarah.bennani@ocpgroup.ma",
        "entreprise_nom": "OCP Group",
        "inscribed_in_formation": False,
        "already_marked": False,
        "recently_marked": False,
    },
    {
        "id_participant": 5,
        "nom_complet": "Mehdi El Fassi",
        "matricule": "JESA-1092",
        "email": "mehdi.elfassi@jesagroup.com",
        "entreprise_nom": "JESA Engineering",
        "inscribed_in_formation": True,
        "already_marked": False,
        "recently_marked": False,
    },
]


def test_similar_names_without_matricule_flagged_as_ambiguous():
    """Two very similar names without matricule must NEVER be auto-validated."""
    raw_rows = [
        SheetRowSchema(
            extracted_text="Amin El Amran",
            extracted_matricule=None,
            matched_participant_id=1,
            is_signed=True,
            confidence=0.90,
        )
    ]

    result = resolve_sheet_rows(raw_rows, SAMPLE_CANDIDATES)
    assert result["recognized"] == []
    assert result["ambiguous_count"] == 1
    assert len(result["unmatched"]) == 1

    amb = result["unmatched"][0]
    assert amb["issue_type"] == "ambiguous_name"
    assert len(amb["candidates"]) >= 2
    cand_names = {c["nom_complet"] for c in amb["candidates"][:2]}
    assert cand_names == {"Amine El Amrani", "Amin El Amraoui"}

    messages = build_sheet_agent_messages(
        recognized=result["recognized"],
        unmatched=result["unmatched"],
        id_formation=1,
        nom_formation="Sécurité Industrielle & HSE",
        target_field="session",
        user_role="FORMATEUR",
        user_id=2,
        user_identifiant="formateur",
    )
    assert len(messages) == 1
    record = to_messages_agent_record(messages[0])
    assert record["agent_source"] == AGENT_SOURCE_VISION
    assert record["issue_type"] == "ambiguous_name"
    assert record["severity"] == "action_required"
    assert len(record["candidates"]) >= 2
    assert record["context"]["id_formation"] == 1
    assert record["context"]["target_field"] == "session"
    assert record["human_validation"]["required"] is True
    assert record["human_validation"]["recommended_action"] == "select_candidate"


def test_exact_matricule_disambiguates_similar_names():
    """When an exact matricule is present, it resolves the ambiguity reliably."""
    raw_rows = [
        SheetRowSchema(
            extracted_text="Amin El Amran",
            extracted_matricule="OCP-9483",
            matched_participant_id=None,
            is_signed=True,
            confidence=0.92,
        )
    ]

    result = resolve_sheet_rows(raw_rows, SAMPLE_CANDIDATES)
    assert result["ambiguous_count"] == 0
    assert len(result["recognized"]) == 1
    row = result["recognized"][0]
    assert row["id_participant"] == 2
    assert row["nom_complet"] == "Amin El Amraoui"
    assert row["uncertain"] is False
    assert row["auto_selectable"] is True


def test_uncertain_ocr_and_unsigned_never_auto_selectable():
    """Low OCR confidence, unsigned rows, unregistered rows, and header noise are handled safely."""
    raw_rows = [
        # Table header noise should be ignored
        SheetRowSchema(extracted_text="Nom Complet", is_signed=False, confidence=0.99),
        SheetRowSchema(extracted_text="Signature", is_signed=False, confidence=0.99),
        # Reliable signed participant
        SheetRowSchema(
            extracted_text="Nadia El Mansouri",
            extracted_matricule="OCP-7241",
            is_signed=True,
            confidence=0.96,
        ),
        # Low OCR confidence -> uncertain=True, auto_selectable=False
        SheetRowSchema(
            extracted_text="Mehdi El Fassi",
            extracted_matricule=None,
            is_signed=True,
            confidence=0.58,
        ),
        # Unregistered participant -> uncertain=True, auto_selectable=False
        SheetRowSchema(
            extracted_text="Sarah Bennani",
            extracted_matricule="OCP-4821",
            is_signed=True,
            confidence=0.95,
        ),
        # Completely unknown handwritten name -> unmatched
        SheetRowSchema(
            extracted_text="Zineb Benkaddour",
            extracted_matricule=None,
            is_signed=True,
            confidence=0.80,
        ),
    ]

    result = resolve_sheet_rows(raw_rows, SAMPLE_CANDIDATES)
    by_id = {r["id_participant"]: r for r in result["recognized"]}

    assert 3 in by_id
    assert by_id[3]["uncertain"] is False
    assert by_id[3]["auto_selectable"] is True

    assert 5 in by_id
    assert by_id[5]["uncertain"] is True
    assert by_id[5]["auto_selectable"] is False
    assert "Confiance OCR faible" in (by_id[5]["uncertainty_reason"] or "")

    assert 4 in by_id
    assert by_id[4]["uncertain"] is True
    assert by_id[4]["auto_selectable"] is False
    assert "non inscrit" in (by_id[4]["uncertainty_reason"] or "").lower()

    assert len(result["unmatched"]) == 1
    assert result["unmatched"][0]["extracted_text"] == "Zineb Benkaddour"
    assert result["unmatched"][0]["issue_type"] == "unmatched_participant"


def test_badge_evaluation_handles_reliable_uncertain_and_near_duplicate():
    """Badge OCR distinguishes exact valid badge, low-confidence badge, and fuzzy near-duplicate."""
    # 1. Valid reliable badge
    ok_eval = evaluate_badge_match(
        BadgeExtractionSchema(
            matricule="OCP-4821",
            nom_complet="Sarah Bennani",
            entreprise="OCP Group",
            confidence=0.96,
        ),
        SAMPLE_CANDIDATES,
    )
    assert ok_eval["exact_match"] is not None
    assert ok_eval["exact_match"]["id_participant"] == 4
    assert ok_eval["ocr_uncertain"] is False

    # 2. Low-confidence badge -> flagged uncertain
    low_eval = evaluate_badge_match(
        BadgeExtractionSchema(
            matricule="OCP-4821",
            nom_complet="Sarah Bennani",
            entreprise="OCP Group",
            confidence=0.52,
        ),
        SAMPLE_CANDIDATES,
    )
    assert low_eval["exact_match"] is not None
    assert low_eval["ocr_uncertain"] is True
    assert low_eval["uncertainty_reason"] is not None

    # 3. Typo matricule + close name -> NOT auto-matched, surfaces possible_matches + Agent IA message
    typo_eval = evaluate_badge_match(
        BadgeExtractionSchema(
            matricule="OCP-482I",
            nom_complet="Sara Benani",
            entreprise="OCP Group",
            confidence=0.82,
        ),
        SAMPLE_CANDIDATES,
    )
    assert typo_eval["exact_match"] is None
    assert typo_eval["ocr_uncertain"] is True
    assert len(typo_eval["possible_matches"]) >= 1
    assert typo_eval["possible_matches"][0]["id_participant"] == 4

    badge_msgs = build_badge_agent_messages(
        exists_in_db=False,
        matricule="OCP-482I",
        nom_complet="Sara Benani",
        entreprise="OCP Group",
        confidence=0.82,
        ocr_uncertain=True,
        uncertainty_reason=typo_eval["uncertainty_reason"],
        participant=None,
        possible_matches=[],
        user_id=1,
        user_identifiant="securite",
    )
    assert len(badge_msgs) == 1
    assert badge_msgs[0].agent_source == AGENT_SOURCE_VISION
    assert badge_msgs[0].context.target_field == "entree_cci"
