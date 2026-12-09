"""Live end-to-end test for local Ollama Vision OCR Agent (Mode A & Mode B)."""

import json
from pathlib import Path
import sys
import time

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

BACKEND_ROOT = Path(__file__).resolve().parent
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.config import settings
from app.database import SessionLocal
from app.models import Participant
from app.services.ocr_agent import extract_badge_info, extract_handwritten_attendance


def main() -> int:
    sheet_only = "--sheet-only" in sys.argv
    print(f"Testing OCR Agent with OLLAMA_MODEL={settings.OLLAMA_MODEL} at {settings.OLLAMA_HOST}", flush=True)
    assets_dir = BACKEND_ROOT / "test_assets"

    if not sheet_only:
        # Mode A: Known badge (OCP-4821)
        t0 = time.time()
        badge_known_bytes = (assets_dir / "badge_known_OCP4821.png").read_bytes()
        res_known = extract_badge_info(badge_known_bytes)
        print(f"\n[Mode A - Known Badge] ({time.time() - t0:.1f}s): {res_known.model_dump()}", flush=True)
        assert res_known.matricule, "Expected non-empty matricule for known badge"

        # Mode A: Unknown badge (NEW-9901)
        t1 = time.time()
        badge_new_bytes = (assets_dir / "badge_new_NEW9901.png").read_bytes()
        res_new = extract_badge_info(badge_new_bytes)
        print(f"\n[Mode A - New Badge] ({time.time() - t1:.1f}s): {res_new.model_dump()}", flush=True)
        assert res_new.matricule, "Expected non-empty matricule for new badge"

    # Mode B: Handwritten sheet
    db = SessionLocal()
    try:
        participants = db.query(Participant).all()
        candidates = [
            {
                "id_participant": p.id_participant,
                "nom_complet": p.nom_complet,
                "matricule": p.matricule,
                "entreprise_nom": p.entreprise.nom if p.entreprise else None,
                "inscribed_in_formation": True,
                "already_marked": False,
                "recently_marked": False,
            }
            for p in participants
        ]
    finally:
        db.close()

    t2 = time.time()
    sheet_bytes = (assets_dir / "attendance_sheet_sample.png").read_bytes()
    res_sheet = extract_handwritten_attendance(sheet_bytes, candidates)
    print(f"\n[Mode B - Attendance Sheet] ({time.time() - t2:.1f}s):", flush=True)
    print(json.dumps(res_sheet, ensure_ascii=False, indent=2), flush=True)
    assert len(res_sheet["recognized"]) > 0, "Expected recognized participants from attendance sheet"
    time.sleep(0.3)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
