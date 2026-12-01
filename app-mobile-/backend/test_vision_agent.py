import sys
import os
import io
from PIL import Image, ImageDraw, ImageFont
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)

def create_synthetic_badge_image():
    img = Image.new("RGB", (600, 380), color=(250, 250, 250))
    d = ImageDraw.Draw(img)
    # Header bar
    d.rectangle([(0, 0), (600, 60)], fill=(200, 70, 32))
    d.text((20, 18), "UNIVERSITÉ MOHAMMED VI POLYTECHNIQUE (UM6P)", fill=(255, 255, 255))
    # Body
    d.text((40, 100), "BADGE PARTICIPANT - EMINES", fill=(50, 50, 50))
    d.text((40, 140), "Nom: KARIM MANSOURI", fill=(20, 20, 20))
    d.text((40, 180), "Organisme: OCP GROUP", fill=(20, 20, 20))
    d.text((40, 230), "Matricule: UM6P-2026-001", fill=(200, 70, 32))
    d.rectangle([(450, 120), (550, 220)], outline=(100, 100, 100), width=2)
    d.text((465, 160), "[ PHOTO ]", fill=(120, 120, 120))
    
    buf = io.BytesIO()
    img.save(buf, format="JPEG")
    return buf.getvalue()

def create_synthetic_sheet_image():
    img = Image.new("RGB", (800, 1000), color=(255, 255, 255))
    d = ImageDraw.Draw(img)
    d.rectangle([(0, 0), (800, 70)], fill=(200, 70, 32))
    d.text((30, 25), "FEUILLE D'ÉMARGEMENT - SESSION DU JOUR (UM6P/EMINES)", fill=(255, 255, 255))
    # Table header
    d.rectangle([(30, 100), (770, 140)], fill=(240, 240, 240), outline=(200, 200, 200))
    d.text((50, 112), "Nom & Prénom", fill=(0, 0, 0))
    d.text((350, 112), "Heure d'arrivée", fill=(0, 0, 0))
    d.text((550, 112), "Signature / Émargement", fill=(0, 0, 0))

    # Rows
    rows = [
        ("Mansouri Karim", "08:45", "✓ [Signé]"),
        ("Berrada Salma", "08:50", "✓ [Signé]"),
        ("El Amrani Youssef", "08:55", "✓ [Signé]"),
        ("Chraibi Mehdi", "09:00", "✓ [Signé]"),
        ("Benjelloun Leila", "09:05", "✓ [Signé]"),
        ("Alaoui Hicham", "--:--", "[ABSENT]"),
    ]
    y = 140
    for name, heure, sign in rows:
        d.rectangle([(30, y), (770, y + 45)], outline=(220, 220, 220))
        d.text((50, y + 12), name, fill=(30, 30, 30))
        d.text((350, y + 12), heure, fill=(30, 30, 30))
        d.text((550, y + 12), sign, fill=(0, 120, 0) if "Signé" in sign else (180, 0, 0))
        y += 45

    buf = io.BytesIO()
    img.save(buf, format="JPEG")
    return buf.getvalue()

def test_ocr_vision_agent():
    print("\n🔍 [OCR TEST] Authenticating Formateur...")
    login_res = client.post("/api/auth/login", json={"identifiant": "formateur", "mot_de_passe": "um6p2026!"})
    token = login_res.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    print("🔍 [OCR TEST] Testing Physical Badge Zero-Shot Scan...")
    badge_bytes = create_synthetic_badge_image()
    res = client.post(
        "/api/vision/badge-scan",
        files={"file": ("badge.jpg", badge_bytes, "image/jpeg")},
        data={"id_formation": 1},
        headers=headers
    )
    assert res.status_code == 200, res.text
    data = res.json()
    print(f"   ✅ Badge Scan Result: Extracted Matricule: {data['extracted']['matricule']}, Found: {data['found']}")
    if data["matched_participant"]:
        print(f"      Matched Database Participant: {data['matched_participant']['nom_complet']} ({data['matched_participant']['nom_entreprise']})")

    print("\n🔍 [OCR TEST] Testing Handwritten Sheet (Feuille d'émargement) Scan & Fuzzy Matching...")
    sheet_bytes = create_synthetic_sheet_image()
    res_sheet = client.post(
        "/api/vision/sheet-scan",
        files={"file": ("emargement.jpg", sheet_bytes, "image/jpeg")},
        data={"id_formation": 1},
        headers=headers
    )
    assert res_sheet.status_code == 200, res_sheet.text
    sheet_data = res_sheet.json()
    print(f"   ✅ Sheet Scan Result: Total Detected: {sheet_data['total_detected']} | Total Matched: {sheet_data['total_matched']}")
    
    to_commit = []
    for r in sheet_data["rows"]:
        match_str = f"-> Matched '{r['nom_complet_db']}' (Sim: {r['similarity_score']}%)" if r['is_matched'] else "-> NO MATCH"
        sign_str = "SIGNED" if r['a_signe'] else "NOT SIGNED"
        print(f"      [{sign_str}] '{r['nom_detecte']}' {match_str} [Select: {r['selected_for_commit']}]")
        if r['selected_for_commit'] and r['id_participant']:
            to_commit.append(r['id_participant'])

    print(f"\n🔍 [OCR TEST] Committing {len(to_commit)} presences in bulk from OCR sheet...")
    commit_res = client.post(
        "/api/vision/sheet-commit",
        json={"id_formation": 1, "participant_ids": to_commit},
        headers=headers
    )
    assert commit_res.status_code == 200, commit_res.text
    print(f"   ✅ Bulk Commit Result: {commit_res.json()['message']}")
    print("\n🎉 VISION OCR AGENT TESTS COMPLETED SUCCESSFULLY!\n")

if __name__ == "__main__":
    test_ocr_vision_agent()
