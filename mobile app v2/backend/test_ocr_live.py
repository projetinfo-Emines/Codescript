"""Live end-to-end test for local Ollama Vision OCR Agent (Badges, Sheet, Similar Names, Agents IA)."""

from io import BytesIO
import json
from pathlib import Path
import sys
import time

from PIL import Image, ImageDraw, ImageFont

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

BACKEND_ROOT = Path(__file__).resolve().parent
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.config import settings
from app.database import SessionLocal
from app.models import Participant
from app.services.agent_messages import build_sheet_agent_messages, to_messages_agent_record
from app.services.ocr_agent import (
    evaluate_badge_match,
    extract_badge_info,
    extract_handwritten_attendance,
)


def _load_font(size: int, bold: bool = False) -> ImageFont.ImageFont:
    paths = (
        ["C:/Windows/Fonts/arialbd.ttf", "C:/Windows/Fonts/segoeuib.ttf"]
        if bold
        else ["C:/Windows/Fonts/arial.ttf", "C:/Windows/Fonts/segoeui.ttf"]
    )
    for p in paths:
        if Path(p).exists():
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


def _render_similar_name_sheet_bytes() -> bytes:
    """Render an in-memory attendance sheet PNG containing an ambiguous name without matricule."""
    w, h = 1100, 720
    img = Image.new("RGB", (w, h), "#FFFFFF")
    draw = ImageDraw.Draw(img)

    f_title = _load_font(30, bold=True)
    f_head = _load_font(22, bold=True)
    f_row = _load_font(26, bold=False)

    draw.rectangle([40, 30, w - 40, 120], fill="#1C1D1F")
    draw.text((65, 58), "EMINES / UM6P — FEUILLE DE PRESENCE (TEST AMBIGUITE)", fill="#FFFFFF", font=f_title)

    top = 155
    row_h = 155
    cols = [50, 560, w - 50]
    draw.rectangle([cols[0], top, cols[2], top + 60], fill="#F1F1F3", outline="#333333", width=2)
    draw.text((cols[0] + 20, top + 16), "Nom Complet", fill="#1C1D1F", font=f_head)
    draw.text((cols[1] + 20, top + 16), "Signature", fill="#1C1D1F", font=f_head)

    rows = [
        ("Amin El Amran", True),
        ("Nadia El Mansouri", True),
        ("Participant Inconnu Test", True),
    ]
    y = top + 60
    for name, signed in rows:
        draw.rectangle([cols[0], y, cols[2], y + row_h], outline="#555555", width=2)
        draw.line([cols[1], y, cols[1], y + row_h], fill="#555555", width=2)
        draw.text((cols[0] + 22, y + 55), name, fill="#111111", font=f_row)
        if signed:
            sx = cols[1] + 55
            sy = y + 95
            draw.line(
                [(sx, sy), (sx + 30, sy - 40), (sx + 65, sy - 10), (sx + 120, sy - 42), (sx + 185, sy - 18)],
                fill="#1E40AF",
                width=5,
                joint="curve",
            )
        y += row_h

    buf = BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def main() -> int:
    sheet_only = "--sheet-only" in sys.argv
    print(f"Testing OCR Agent with OLLAMA_MODEL={settings.OLLAMA_MODEL} at {settings.OLLAMA_HOST}", flush=True)
    assets_dir = BACKEND_ROOT / "test_assets"

    db = SessionLocal()
    try:
        participants = db.query(Participant).all()
        candidates = [
            {
                "id_participant": p.id_participant,
                "nom_complet": p.nom_complet,
                "matricule": p.matricule,
                "email": p.email,
                "entreprise_nom": p.entreprise.nom if p.entreprise else None,
                "inscribed_in_formation": True,
                "already_marked": False,
                "recently_marked": False,
            }
            for p in participants
        ]
    finally:
        db.close()

    if not sheet_only:
        # 1. Mode A: Valid known badge (OCP-4821)
        t0 = time.time()
        badge_known_bytes = (assets_dir / "badge_known_OCP4821.png").read_bytes()
        res_known = extract_badge_info(badge_known_bytes)
        eval_known = evaluate_badge_match(res_known, candidates)
        print(
            f"\n[1. Mode A - Known Badge] ({time.time() - t0:.1f}s): "
            f"ocr={res_known.model_dump()} | matched={bool(eval_known['exact_match'])} | uncertain={eval_known['ocr_uncertain']}",
            flush=True,
        )
        assert res_known.matricule, "Expected non-empty matricule for known badge"
        assert eval_known["exact_match"] is not None, "Expected known badge OCP-4821 to match DB"

        # 2. Mode A: Unknown badge (NEW-9901)
        t1 = time.time()
        badge_new_bytes = (assets_dir / "badge_new_NEW9901.png").read_bytes()
        res_new = extract_badge_info(badge_new_bytes)
        eval_new = evaluate_badge_match(res_new, candidates)
        print(
            f"\n[2. Mode A - Unknown Badge] ({time.time() - t1:.1f}s): "
            f"ocr={res_new.model_dump()} | matched={bool(eval_new['exact_match'])} | possible_matches={len(eval_new['possible_matches'])}",
            flush=True,
        )
        assert res_new.matricule, "Expected non-empty matricule for new badge"
        assert eval_new["exact_match"] is None, "Expected unknown badge NEW-9901 to NOT match DB"

    # 3. Mode B: Multi-participant attendance sheet (signed + unsigned)
    t2 = time.time()
    sheet_bytes = (assets_dir / "attendance_sheet_sample.png").read_bytes()
    res_sheet = extract_handwritten_attendance(sheet_bytes, candidates)
    print(f"\n[3. Mode B - Multi-Participant Sheet] ({time.time() - t2:.1f}s):", flush=True)
    print(json.dumps(res_sheet, ensure_ascii=False, indent=2), flush=True)
    assert len(res_sheet["recognized"]) >= 2, "Expected multiple recognized participants from attendance sheet"

    # 4. Mode B: Similar names ambiguity + Agents IA structured message
    t3 = time.time()
    candidates_with_similar = list(candidates) + [
        {
            "id_participant": 99999,
            "nom_complet": "Amin El Amraoui",
            "matricule": "OCP-9483",
            "email": "amin.elamraoui@ocpgroup.ma",
            "entreprise_nom": "OCP Group",
            "inscribed_in_formation": True,
            "already_marked": False,
            "recently_marked": False,
        }
    ]
    amb_sheet_bytes = _render_similar_name_sheet_bytes()
    res_amb = extract_handwritten_attendance(amb_sheet_bytes, candidates_with_similar)
    agent_msgs = build_sheet_agent_messages(
        recognized=res_amb["recognized"],
        unmatched=res_amb["unmatched"],
        id_formation=1,
        nom_formation="Sécurité Industrielle & HSE",
        target_field="session",
        user_role="FORMATEUR",
        user_id=2,
        user_identifiant="formateur",
    )
    print(f"\n[4. Mode B - Similar Names Ambiguity] ({time.time() - t3:.1f}s):", flush=True)
    print(json.dumps(res_amb, ensure_ascii=False, indent=2), flush=True)
    print(
        f"\n[4b. Structured Agents IA Messages ({len(agent_msgs)})]:",
        json.dumps([to_messages_agent_record(m) for m in agent_msgs], ensure_ascii=False, indent=2),
        flush=True,
    )
    assert res_amb["ambiguous_count"] >= 1 or res_amb["unmatched_count"] >= 1, (
        "Expected ambiguous/unmatched detection for similar names & unknown participant"
    )
    assert len(agent_msgs) >= 1, "Expected at least one structured Agent IA message"
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
