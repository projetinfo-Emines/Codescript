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
from app.services.agent_messages import agent_message_buffer
from app.services.cooldown import cooldown_store
from app.services.ocr_agent import BadgeExtractionSchema, SheetRowSchema, resolve_sheet_rows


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
    """Reset cooldown/message buffers and clean up test-created DB artifacts after each test."""
    cooldown_store.clear()
    agent_message_buffer.clear()
    yield
    cooldown_store.clear()
    agent_message_buffer.clear()
    db = SessionLocal()
    try:
        # Remove test walk-in / ambiguity participants if created during test
        for test_mat in ("NEW-9901", "OCP-9483-TST", "UUID-TEST-99"):
            p_tmp = db.query(Participant).filter(Participant.matricule == test_mat).first()
            if p_tmp:
                db.query(Pointage).filter(Pointage.id_participant == p_tmp.id_participant).delete()
                db.query(Inscription).filter(Inscription.id_participant == p_tmp.id_participant).delete()
                db.delete(p_tmp)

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


def test_strict_role_target_field_enforcement():
    """FORMATEUR can ONLY record 'session'; RESTAU can ONLY record 'resto' (403 on tampering)."""
    sec_login = client.post(
        "/api/auth/login",
        json={"identifiant": "securite", "mot_de_passe": "securite123"},
    ).json()
    fmt_login = client.post(
        "/api/auth/login",
        json={"identifiant": "formateur", "mot_de_passe": "formateur123"},
    ).json()
    rst_login = client.post(
        "/api/auth/login",
        json={"identifiant": "restau", "mot_de_passe": "restau123"},
    ).json()

    assert sec_login["user"]["allowed_target_field"] == "entree_cci"
    assert fmt_login["user"]["allowed_target_field"] == "session"
    assert rst_login["user"]["allowed_target_field"] == "resto"

    fmt_headers = {"Authorization": f"Bearer {fmt_login['access_token']}"}
    rst_headers = {"Authorization": f"Bearer {rst_login['access_token']}"}
    sec_headers = {"Authorization": f"Bearer {sec_login['access_token']}"}

    db = SessionLocal()
    try:
        formation = db.query(Formation).order_by(Formation.id_formation.asc()).first()
        mehdi = db.query(Participant).filter(Participant.matricule == "JESA-1092").one()
        fid = formation.id_formation
        pid = mehdi.id_participant
    finally:
        db.close()

    sheet_bytes = (BACKEND_ROOT / "test_assets" / "attendance_sheet_sample.png").read_bytes()

    # FORMATEUR blocked from resto & entree_cci on both scan-sheet and commit-sheet
    for forbidden_target in ("resto", "entree_cci"):
        r_scan = client.post(
            "/api/pointages/scan-sheet",
            headers=fmt_headers,
            data={"id_formation": str(fid), "target_field": forbidden_target},
            files={"file": ("sheet.png", sheet_bytes, "image/png")},
        )
        assert r_scan.status_code == 403, f"FORMATEUR scan-sheet {forbidden_target}: {r_scan.text}"

        r_commit = client.post(
            "/api/pointages/commit-sheet",
            headers=fmt_headers,
            json={"id_formation": fid, "target_field": forbidden_target, "participant_ids": [pid]},
        )
        assert r_commit.status_code == 403, f"FORMATEUR commit-sheet {forbidden_target}: {r_commit.text}"

    # RESTAU blocked from session & entree_cci on both scan-sheet and commit-sheet
    for forbidden_target in ("session", "entree_cci"):
        r_scan = client.post(
            "/api/pointages/scan-sheet",
            headers=rst_headers,
            data={"id_formation": str(fid), "target_field": forbidden_target},
            files={"file": ("sheet.png", sheet_bytes, "image/png")},
        )
        assert r_scan.status_code == 403, f"RESTAU scan-sheet {forbidden_target}: {r_scan.text}"

        r_commit = client.post(
            "/api/pointages/commit-sheet",
            headers=rst_headers,
            json={"id_formation": fid, "target_field": forbidden_target, "participant_ids": [pid]},
        )
        assert r_commit.status_code == 403, f"RESTAU commit-sheet {forbidden_target}: {r_commit.text}"

    # SECURITE blocked from scan-sheet
    r_sec_scan = client.post(
        "/api/pointages/scan-sheet",
        headers=sec_headers,
        data={"id_formation": str(fid), "target_field": "entree_cci"},
        files={"file": ("sheet.png", sheet_bytes, "image/png")},
    )
    assert r_sec_scan.status_code == 403

    # Invalid target_field still returns 400
    r_invalid = client.post(
        "/api/pointages/commit-sheet",
        headers=fmt_headers,
        json={"id_formation": fid, "target_field": "invalid_target", "participant_ids": [pid]},
    )
    assert r_invalid.status_code == 400

    # Verify DB was NOT touched by any rejected call
    db = SessionLocal()
    try:
        pt = (
            db.query(Pointage)
            .filter(Pointage.id_participant == pid, Pointage.id_formation == fid)
            .first()
        )
        assert pt is None
    finally:
        db.close()


def test_qr_uuid_and_json_formats_compatible_with_platform():
    """UUID tokens (invitation_system format) and JSON QR payloads are recognized cleanly."""
    sec_token = _login("securite", "securite123")
    headers = {"Authorization": f"Bearer {sec_token}"}

    uuid_token = "550e8400-e29b-41d4-a716-446655440099"
    db = SessionLocal()
    try:
        formation = db.query(Formation).order_by(Formation.id_formation.asc()).first()
        p = Participant(
            nom_complet="Test UUID Participant",
            email="uuid.test99@um6p.ma",
            matricule="UUID-TEST-99",
        )
        db.add(p)
        db.flush()
        ins = Inscription(
            id_participant=p.id_participant,
            id_formation=formation.id_formation,
            type_inscription="prealable",
            token_qr=uuid_token,
        )
        db.add(ins)
        db.commit()
    finally:
        db.close()

    # Raw UUID scan
    r1 = client.post("/api/security/scan-qr", headers=headers, json={"token_qr": uuid_token})
    assert r1.status_code == 200, r1.text
    assert r1.json()["nom_complet"] == "Test UUID Participant"

    # JSON ticket_token wrapper scan
    r2 = client.post(
        "/api/security/scan-qr",
        headers=headers,
        json={"token_qr": f'{{"ticket_token": "{uuid_token}"}}'},
    )
    assert r2.status_code == 200, r2.text

    # Check-in sets entree_cci=True
    r3 = client.post("/api/security/checkin-qr", headers=headers, json={"token_qr": uuid_token})
    assert r3.status_code == 200, r3.text
    assert r3.json()["entree_cci"] is True


def test_vision_ambiguity_uncertain_ocr_and_agent_ia_messages():
    """Ambiguous similar names and uncertain OCR produce structured Agents IA messages & never auto-select."""
    fmt_token = _login("formateur", "formateur123")
    fmt_headers = {"Authorization": f"Bearer {fmt_token}"}

    db = SessionLocal()
    try:
        formation = db.query(Formation).order_by(Formation.id_formation.asc()).first()
        fid = formation.id_formation
        # Insert a temporary participant whose name closely resembles Amine El Amrani
        similar_p = Participant(
            nom_complet="Amin El Amraoui",
            email="amin.elamraoui.test@ocpgroup.ma",
            matricule="OCP-9483-TST",
        )
        db.add(similar_p)
        db.flush()
        db.add(
            Inscription(
                id_participant=similar_p.id_participant,
                id_formation=fid,
                type_inscription="prealable",
                token_qr=None,
            )
        )
        db.commit()
        similar_pid = similar_p.id_participant
    finally:
        db.close()

    def _fake_extract(_img_bytes, candidates):
        raw_rows = [
            # 1. Ambiguous similar name without matricule
            SheetRowSchema(
                extracted_text="Amin El Amran",
                extracted_matricule=None,
                is_signed=True,
                confidence=0.88,
            ),
            # 2. Reliable clear participant
            SheetRowSchema(
                extracted_text="Mehdi El Fassi",
                extracted_matricule="JESA-1092",
                is_signed=True,
                confidence=0.96,
            ),
            # 3. Uncertain low-confidence participant
            SheetRowSchema(
                extracted_text="Youssef Alaoui",
                extracted_matricule=None,
                is_signed=True,
                confidence=0.55,
            ),
        ]
        return resolve_sheet_rows(raw_rows, candidates)

    sheet_bytes = (BACKEND_ROOT / "test_assets" / "attendance_sheet_sample.png").read_bytes()
    with patch("app.routers.pointages.extract_handwritten_attendance", side_effect=_fake_extract):
        resp = client.post(
            "/api/pointages/scan-sheet",
            headers=fmt_headers,
            data={"id_formation": str(fid), "target_field": "session"},
            files={"file": ("sheet.png", sheet_bytes, "image/png")},
        )

    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["ambiguous_count"] == 1
    assert data["uncertain_count"] >= 1
    assert data["unmatched_count"] == 1

    amb_row = data["unmatched"][0]
    assert amb_row["issue_type"] == "ambiguous_name"
    assert len(amb_row["candidates"]) >= 2

    rec_by_name = {r["nom_complet"]: r for r in data["recognized"]}
    assert rec_by_name["Mehdi El Fassi"]["uncertain"] is False
    assert rec_by_name["Mehdi El Fassi"]["auto_selectable"] is True
    assert rec_by_name["Youssef Alaoui"]["uncertain"] is True
    assert rec_by_name["Youssef Alaoui"]["auto_selectable"] is False

    # Structured Agent IA messages emitted with full required metadata
    msgs = data["agent_messages"]
    assert len(msgs) >= 2
    amb_msg = next(m for m in msgs if m["issue_type"] == "ambiguous_name")
    assert amb_msg["agent_source"] == "agent_vision_ocr"
    assert amb_msg["context"]["id_formation"] == fid
    assert amb_msg["context"]["target_field"] == "session"
    assert amb_msg["context"]["user_role"] == "FORMATEUR"
    assert len(amb_msg["candidates"]) >= 2
    assert amb_msg["human_validation"]["required"] is True

    # GET /api/agent-vision/messages returns queued structured messages
    list_resp = client.get("/api/agent-vision/messages", headers=fmt_headers)
    assert list_resp.status_code == 200
    assert any(m["issue_type"] == "ambiguous_name" for m in list_resp.json())

    # POST /api/agent-vision/messages enforces caller role target_field
    tampered_report = client.post(
        "/api/agent-vision/messages",
        headers=fmt_headers,
        json={
            "issue_type": "ambiguous_name",
            "summary": "Tentative non autorisée",
            "details": "Test RBAC",
            "id_formation": fid,
            "target_field": "resto",
        },
    )
    assert tampered_report.status_code == 403

    valid_report = client.post(
        "/api/agent-vision/messages",
        headers=fmt_headers,
        json={
            "issue_type": "ambiguous_name",
            "summary": "Confirmation demandée pour Amin El Amran",
            "details": "Deux noms proches en base",
            "id_formation": fid,
            "target_field": "session",
            "candidates": amb_row["candidates"],
        },
    )
    assert valid_report.status_code == 201, valid_report.text
    assert valid_report.json()["queued"] is True

    # Manual disambiguation: Formateur picks the temporary similar participant and commits
    commit_resp = client.post(
        "/api/pointages/commit-sheet",
        headers=fmt_headers,
        json={"id_formation": fid, "target_field": "session", "participant_ids": [similar_pid]},
    )
    assert commit_resp.status_code == 200, commit_resp.text
    assert commit_resp.json()["details"][0]["session"] is True
    assert commit_resp.json()["details"][0]["nb_presences_salle"] == 1


def test_badge_uncertain_ocr_and_near_duplicate_warning():
    """Uncertain badge OCR or near-duplicate name never silently auto-trusts the read."""
    sec_token = _login("securite", "securite123")
    headers = {"Authorization": f"Bearer {sec_token}"}
    badge_bytes = (BACKEND_ROOT / "test_assets" / "badge_known_OCP4821.png").read_bytes()

    # Typo in matricule + close name to Sarah Bennani (OCP-4821)
    mocked_typo = BadgeExtractionSchema(
        matricule="OCP-482I",
        nom_complet="Sara Benani",
        entreprise="OCP Group",
        confidence=0.68,
    )
    with patch("app.routers.security.extract_badge_info", return_value=mocked_typo):
        resp = client.post(
            "/api/security/scan-badge",
            headers=headers,
            files={"file": ("badge.png", badge_bytes, "image/png")},
        )

    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["exists_in_db"] is False
    assert data["ocr_uncertain"] is True
    assert data["uncertainty_reason"]
    assert any(m["matricule"] == "OCP-4821" for m in data["possible_matches"])
    assert len(data["agent_messages"]) >= 1
    assert data["agent_messages"][0]["agent_source"] == "agent_vision_ocr"
