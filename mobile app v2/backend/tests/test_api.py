"""Automated FastAPI & PostgreSQL RBAC, Security, and Pointages tests."""

from pathlib import Path
import sys
from unittest.mock import patch

from fastapi.testclient import TestClient
import pytest

BACKEND_ROOT = Path(__file__).resolve().parent.parent
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.database import SessionLocal
from app.main import app
from app.models import Formation, Inscription, Participant, Pointage
from app.services.cooldown import cooldown_store
from app.services.ocr_agent import BadgeExtractionSchema


client = TestClient(app)


def _login(identifiant: str, mot_de_passe: str) -> str:
    resp = client.post(
        "/api/auth/login",
        json={"identifiant": identifiant, "mot_de_passe": mot_de_passe},
    )
    assert resp.status_code == 200, resp.text
    return resp.json()["access_token"]


@pytest.fixture(autouse=True)
def clean_cooldown_and_test_artifacts():
    """Reset cooldown cache and clean up test-created DB artifacts after each test."""
    cooldown_store.clear()
    yield
    cooldown_store.clear()
    db = SessionLocal()
    try:
        # Remove test walk-in participant NEW-9901 if created during test
        p_new = db.query(Participant).filter(Participant.matricule == "NEW-9901").first()
        if p_new:
            db.query(Pointage).filter(Pointage.id_participant == p_new.id_participant).delete()
            db.query(Inscription).filter(Inscription.id_participant == p_new.id_participant).delete()
            db.delete(p_new)

        # Restore Sarah Bennani (OCP-4821) to no-inscription seeded state
        p_sarah = db.query(Participant).filter(Participant.matricule == "OCP-4821").first()
        if p_sarah:
            db.query(Pointage).filter(Pointage.id_participant == p_sarah.id_participant).delete()
            db.query(Inscription).filter(
                Inscription.id_participant == p_sarah.id_participant,
                Inscription.type_inscription == "sur_place",
            ).delete()

        # Restore Amine El Amrani (OCP-9482) to no-pointage seeded state
        p_amine = db.query(Participant).filter(Participant.matricule == "OCP-9482").first()
        if p_amine:
            db.query(Pointage).filter(Pointage.id_participant == p_amine.id_participant).delete()

        # Restore Mehdi El Fassi (JESA-1092) to no-pointage seeded state
        p_mehdi = db.query(Participant).filter(Participant.matricule == "JESA-1092").first()
        if p_mehdi:
            db.query(Pointage).filter(Pointage.id_participant == p_mehdi.id_participant).delete()

        db.commit()
    finally:
        db.close()


def test_health_and_login_rbac():
    health = client.get("/api/health")
    assert health.status_code == 200
    assert health.json()["database"] == "ok"

    bad_login = client.post(
        "/api/auth/login",
        json={"identifiant": "securite", "mot_de_passe": "wrongpass"},
    )
    assert bad_login.status_code == 401

    sec_token = _login("securite", "securite123")
    fmt_token = _login("formateur", "formateur123")
    rst_token = _login("restau", "restau123")

    # Unauthenticated access rejected
    assert client.get("/api/formations").status_code == 401

    # SECURITE blocked from pointages sheet endpoints
    r_sec_blocked = client.post(
        "/api/pointages/commit-sheet",
        headers={"Authorization": f"Bearer {sec_token}"},
        json={"id_formation": 1, "participant_ids": [1]},
    )
    assert r_sec_blocked.status_code == 403

    # FORMATEUR blocked from security endpoints
    r_fmt_blocked = client.post(
        "/api/security/scan-qr",
        headers={"Authorization": f"Bearer {fmt_token}"},
        json={"token_qr": "QR-UM6P-OCP9482-F1"},
    )
    assert r_fmt_blocked.status_code == 403

    # RESTAU blocked from security endpoints
    r_rst_blocked = client.post(
        "/api/security/checkin-qr",
        headers={"Authorization": f"Bearer {rst_token}"},
        json={"token_qr": "QR-UM6P-OCP9482-F1"},
    )
    assert r_rst_blocked.status_code == 403


def test_qr_scan_and_checkin_sets_entree_cci():
    sec_token = _login("securite", "securite123")
    headers = {"Authorization": f"Bearer {sec_token}"}

    # Invalid QR returns 404
    bad_qr = client.post(
        "/api/security/scan-qr",
        headers=headers,
        json={"token_qr": "INVALID-QR-TOKEN"},
    )
    assert bad_qr.status_code == 404

    # Valid seeded QR for Amine El Amrani
    scan = client.post(
        "/api/security/scan-qr",
        headers=headers,
        json={"token_qr": "QR-UM6P-OCP9482-F1"},
    )
    assert scan.status_code == 200, scan.text
    scan_data = scan.json()
    assert scan_data["nom_complet"] == "Amine El Amrani"
    assert scan_data["matricule"] == "OCP-9482"

    checkin = client.post(
        "/api/security/checkin-qr",
        headers=headers,
        json={"token_qr": "QR-UM6P-OCP9482-F1"},
    )
    assert checkin.status_code == 200, checkin.text
    chk_data = checkin.json()
    assert chk_data["entree_cci"] is True

    db = SessionLocal()
    try:
        pt = (
            db.query(Pointage)
            .filter(
                Pointage.id_participant == scan_data["id_participant"],
                Pointage.id_formation == scan_data["id_formation"],
            )
            .one()
        )
        assert pt.entree_cci is True
    finally:
        db.close()


def test_known_badge_flow_4b_manuel():
    sec_token = _login("securite", "securite123")
    headers = {"Authorization": f"Bearer {sec_token}"}
    badge_bytes = (BACKEND_ROOT / "test_assets" / "badge_known_OCP4821.png").read_bytes()

    mocked = BadgeExtractionSchema(
        matricule="OCP-4821",
        nom_complet="Sarah Bennani",
        entreprise="OCP Group",
        confidence=0.98,
    )
    with patch("app.routers.security.extract_badge_info", return_value=mocked):
        scan_resp = client.post(
            "/api/security/scan-badge",
            headers=headers,
            files={"file": ("badge.png", badge_bytes, "image/png")},
        )

    assert scan_resp.status_code == 200, scan_resp.text
    payload = scan_resp.json()
    assert payload["exists_in_db"] is True
    assert payload["participant"]["matricule"] == "OCP-4821"
    assert len(payload["formations"]) >= 3

    formation_id = payload["formations"][0]["id_formation"]
    confirm_resp = client.post(
        "/api/security/confirm-badge",
        headers=headers,
        json={
            "exists_in_db": True,
            "id_participant": payload["participant"]["id_participant"],
            "id_formation": formation_id,
            "validate_attendance": True,
        },
    )
    assert confirm_resp.status_code == 200, confirm_resp.text
    conf_data = confirm_resp.json()
    assert conf_data["created_participant"] is False
    assert conf_data["type_inscription"] == "sur_place"
    assert conf_data["entree_cci"] is True


def test_unknown_badge_flow_4b_manuel_2():
    sec_token = _login("securite", "securite123")
    headers = {"Authorization": f"Bearer {sec_token}"}
    badge_bytes = (BACKEND_ROOT / "test_assets" / "badge_new_NEW9901.png").read_bytes()

    mocked = BadgeExtractionSchema(
        matricule="NEW-9901",
        nom_complet="Ayoub Benmoussa",
        entreprise="OCP Group",
        confidence=0.95,
    )
    with patch("app.routers.security.extract_badge_info", return_value=mocked):
        scan_resp = client.post(
            "/api/security/scan-badge",
            headers=headers,
            files={"file": ("badge_new.png", badge_bytes, "image/png")},
        )

    assert scan_resp.status_code == 200, scan_resp.text
    payload = scan_resp.json()
    assert payload["exists_in_db"] is False
    assert payload["ocr"]["matricule"] == "NEW-9901"

    formation_id = payload["formations"][0]["id_formation"]

    # Missing email must fail cleanly with 400
    missing_email = client.post(
        "/api/security/confirm-badge",
        headers=headers,
        json={
            "exists_in_db": False,
            "matricule": "NEW-9901",
            "nom_complet": "Ayoub Benmoussa",
            "id_formation": formation_id,
            "validate_attendance": True,
        },
    )
    assert missing_email.status_code == 400

    # Valid email creates participant, sur_place inscription, and entree_cci = TRUE
    confirm_resp = client.post(
        "/api/security/confirm-badge",
        headers=headers,
        json={
            "exists_in_db": False,
            "matricule": "NEW-9901",
            "nom_complet": "Ayoub Benmoussa",
            "email": "ayoub.benmoussa.new9901@ocpgroup.ma",
            "entreprise_nom": "OCP Group",
            "id_formation": formation_id,
            "validate_attendance": True,
        },
    )
    assert confirm_resp.status_code == 200, confirm_resp.text
    conf_data = confirm_resp.json()
    assert conf_data["created_participant"] is True
    assert conf_data["participant"]["matricule"] == "NEW-9901"
    assert conf_data["type_inscription"] == "sur_place"
    assert conf_data["entree_cci"] is True


def test_sheet_scan_commit_and_cooldown_guard():
    fmt_token = _login("formateur", "formateur123")
    rst_token = _login("restau", "restau123")

    db = SessionLocal()
    try:
        formation = db.query(Formation).order_by(Formation.id_formation.asc()).first()
        mehdi = db.query(Participant).filter(Participant.matricule == "JESA-1092").one()
        fid = formation.id_formation
        pid = mehdi.id_participant
    finally:
        db.close()

    sheet_bytes = (BACKEND_ROOT / "test_assets" / "attendance_sheet_sample.png").read_bytes()
    mocked_ocr = {
        "recognized": [
            {
                "id_participant": pid,
                "nom_complet": "Mehdi El Fassi",
                "matricule": "JESA-1092",
                "entreprise_nom": "JESA Engineering",
                "extracted_text": "Mehdi El Fassi",
                "is_signed": True,
                "match_score": 100.0,
                "uncertain": False,
                "inscribed_in_formation": True,
                "already_marked": False,
                "recently_marked": False,
            }
        ],
        "unmatched": [],
        "total_detected": 1,
    }
    with patch("app.routers.pointages.extract_handwritten_attendance", return_value=mocked_ocr):
        scan_resp = client.post(
            "/api/pointages/scan-sheet",
            headers={"Authorization": f"Bearer {fmt_token}"},
            data={"id_formation": str(fid)},
            files={"file": ("sheet.png", sheet_bytes, "image/png")},
        )
    assert scan_resp.status_code == 200, scan_resp.text
    assert scan_resp.json()["target_field"] == "session"
    assert scan_resp.json()["recognized_count"] == 1

    # First FORMATEUR commit increments nb_presences_salle from 0 to 1
    c1 = client.post(
        "/api/pointages/commit-sheet",
        headers={"Authorization": f"Bearer {fmt_token}"},
        json={"id_formation": fid, "participant_ids": [pid]},
    )
    assert c1.status_code == 200, c1.text
    d1 = c1.json()["details"][0]
    assert d1["session"] is True
    assert d1["nb_presences_salle"] == 1

    # Immediate accidental repeat without force=true is blocked by 5-minute cooldown
    c2_blocked = client.post(
        "/api/pointages/commit-sheet",
        headers={"Authorization": f"Bearer {fmt_token}"},
        json={"id_formation": fid, "participant_ids": [pid]},
    )
    assert c2_blocked.status_code == 409

    # Explicit force=true bypasses cooldown and increments nb_presences_salle to 2
    c2_forced = client.post(
        "/api/pointages/commit-sheet",
        headers={"Authorization": f"Bearer {fmt_token}"},
        json={"id_formation": fid, "participant_ids": [pid], "force": True},
    )
    assert c2_forced.status_code == 200, c2_forced.text
    assert c2_forced.json()["details"][0]["nb_presences_salle"] == 2

    # RESTAU commit increments nb_passages_resto and enforces cooldown separately
    r1 = client.post(
        "/api/pointages/commit-sheet",
        headers={"Authorization": f"Bearer {rst_token}"},
        json={"id_formation": fid, "participant_ids": [pid]},
    )
    assert r1.status_code == 200, r1.text
    assert r1.json()["target_field"] == "resto"
    assert r1.json()["details"][0]["resto"] is True
    assert r1.json()["details"][0]["nb_passages_resto"] == 1

    r2_blocked = client.post(
        "/api/pointages/commit-sheet",
        headers={"Authorization": f"Bearer {rst_token}"},
        json={"id_formation": fid, "participant_ids": [pid]},
    )
    assert r2_blocked.status_code == 409
