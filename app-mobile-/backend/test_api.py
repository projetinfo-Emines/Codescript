import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)

def test_full_system():
    print("\n🧪 [1/9] Testing Health Check Endpoint...")
    res = client.get("/health")
    assert res.status_code == 200, res.text
    data = res.json()
    assert data["status"] == "healthy"
    assert data["database"] == "connected"
    print(f"   ✅ Health OK: {data}")

    print("\n🧪 [2/9] Testing RBAC Authentication for all roles...")
    tokens = {}
    for role_user in ["securite", "formateur", "restau"]:
        res = client.post("/api/auth/login", json={
            "identifiant": role_user,
            "mot_de_passe": "um6p2026!"
        })
        assert res.status_code == 200, res.text
        data = res.json()
        assert "access_token" in data
        assert data["role"] == role_user.upper()
        tokens[role_user] = data["access_token"]
        print(f"   ✅ Logged in as {role_user.upper()}: User ID {data['user_id']}")

    # Headers for each role
    h_sec = {"Authorization": f"Bearer {tokens['securite']}"}
    h_fmt = {"Authorization": f"Bearer {tokens['formateur']}"}
    h_res = {"Authorization": f"Bearer {tokens['restau']}"}

    print("\n🧪 [3/9] Testing Formations & Active Sessions...")
    res = client.get("/api/formations", headers=h_sec)
    assert res.status_code == 200
    formations = res.json()
    assert len(formations) >= 3
    id_formation = formations[0]["id_formation"]
    print(f"   ✅ Formations listed: {len(formations)} found. Active: '{formations[0]['nom_formation'][:40]}...'")

    print("\n🧪 [4/9] Testing pg_trgm Fuzzy Search on Participants...")
    # Intentionally misspell "Mansouri" as "Mansori" or "Karim"
    res = client.get("/api/participants/search?q=Mansori", headers=h_fmt)
    assert res.status_code == 200
    results = res.json()
    assert len(results) > 0
    matched = results[0]
    print(f"   ✅ Fuzzy Match on 'Mansori' -> Found: '{matched['nom_complet']}' (Similarity: {matched.get('sim', 'N/A')})")

    print("\n🧪 [5/9] Testing Live QR Code Check-In (SÉCURITÉ role)...")
    res = client.post("/api/pointages/checkin-qr", json={"token_qr": "QR-UM6P-001"}, headers=h_sec)
    assert res.status_code == 200
    checkin_data = res.json()
    assert checkin_data["success"] is True
    assert checkin_data["pointage"]["entree_cci"] is True
    print(f"   ✅ QR Check-in Success: {checkin_data['message']}")

    print("\n🧪 [6/9] Testing Physical Badge OCR Check-In (FORMATEUR role)...")
    res = client.post("/api/pointages/checkin-badge", json={
        "matricule": "UM6P-2026-002",
        "id_formation": id_formation
    }, headers=h_fmt)
    assert res.status_code == 200
    badge_data = res.json()
    assert badge_data["success"] is True
    assert badge_data["pointage"]["session"] is True
    print(f"   ✅ Badge OCR Check-in: {badge_data['message']}")

    print("\n🧪 [7/9] Testing Restaurant / Catering Check-In & Anti-Fraud Alert (RESTAU role)...")
    res1 = client.post("/api/pointages/checkin-qr", json={"token_qr": "QR-UM6P-006"}, headers=h_res)
    assert res1.status_code == 200
    assert res1.json()["alert_type"] in ("success", "warning")
    print(f"   ✅ Restaurant Check-in: {res1.json()['message']} (Alert: {res1.json()['alert_type']})")

    # Second meal attempt -> triggers repetitive meal fraud warning
    res2 = client.post("/api/pointages/checkin-qr", json={"token_qr": "QR-UM6P-006"}, headers=h_res)
    assert res2.status_code == 200
    assert res2.json()["alert_type"] == "warning"
    print(f"   ⚠️ Anti-Fraud Repetitive Meal Warning Confirmed: {res2.json()['message']}")

    print("\n🧪 [8/9] Testing On-site ('Sur Place') Participant Registration...")
    res = client.post("/api/participants/sur-place", json={
        "id_formation": id_formation,
        "nom_complet": "Dr. Nabil Choukri",
        "email": "n.choukri@ocpgroup.ma",
        "matricule": "UM6P-2026-099",
        "nom_entreprise": "OCP Innovation Labs"
    }, headers=h_sec)
    assert res.status_code == 200
    sur_place_data = res.json()
    assert sur_place_data["success"] is True
    print(f"   ✅ Inscription Sur Place: {sur_place_data['participant']['nom_complet']} ({sur_place_data['participant']['matricule']})")

    print("\n🧪 [9/9] Testing Real-Time Attendance Statistics Dashboard...")
    res = client.get("/api/pointages/stats", headers=h_sec)
    assert res.status_code == 200
    stats = res.json()
    print(f"   📊 Global Metrics: Inscrits: {stats['total_inscrits']} | Entrées CCI: {stats['total_entrees_cci']} | Présents Salle: {stats['total_presences_session']} | Repas: {stats['total_repas_servis']} | Taux: {stats['taux_presence_global']}%")

    print("\n🎉 ALL 9 TEST SUITES PASSED FLAWLESSLY!\n")

if __name__ == "__main__":
    test_full_system()
