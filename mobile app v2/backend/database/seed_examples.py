"""Idempotent seeding script for um6p_attendance_v2 and test_assets PNG generation."""

from __future__ import annotations

from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path
import sys

from PIL import Image, ImageDraw, ImageFont
import qrcode

# Allow direct execution: python database/seed_examples.py
BACKEND_ROOT = Path(__file__).resolve().parent.parent
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.database import SessionLocal, engine
from sqlalchemy import text
from app.auth import hash_password
from app.models import (
    Entreprise,
    Formateur,
    Formation,
    Inscription,
    Invitation,
    Participant,
    Pointage,
    Salle,
    SessionFormation,
    Utilisateur,
)


TEST_ASSETS_DIR = BACKEND_ROOT / "test_assets"


def ensure_utilisateurs_table() -> None:
    """Create pg_trgm extension and utilisateurs table if not already present."""
    with engine.begin() as conn:
        conn.execute(text("CREATE EXTENSION IF NOT EXISTS pg_trgm;"))
        conn.execute(
            text(
                """
                CREATE TABLE IF NOT EXISTS utilisateurs (
                    id_utilisateur SERIAL PRIMARY KEY,
                    identifiant VARCHAR(100) NOT NULL UNIQUE,
                    mot_de_passe_hash VARCHAR(255) NOT NULL,
                    type_utilisateur VARCHAR(20) NOT NULL CHECK (type_utilisateur IN ('SECURITE', 'FORMATEUR', 'RESTAU')),
                    id_formateur INTEGER REFERENCES formateurs(id_formateur) ON DELETE SET NULL
                );
                """
            )
        )


def seed_database() -> dict:
    """Populate realistic demo records idempotently into um6p_attendance_v2."""
    ensure_utilisateurs_table()
    db = SessionLocal()
    try:
        # 1. Entreprises (4)
        entreprises_spec = [
            ("OCP Group", "Interne"),
            ("UM6P", "Partenaire"),
            ("JESA Engineering", "Partenaire"),
            ("Atlas Industrial Solutions", "Externe"),
        ]
        entreprises: dict[str, Entreprise] = {}
        for nom, org_type in entreprises_spec:
            ent = db.query(Entreprise).filter(Entreprise.nom == nom).first()
            if not ent:
                ent = Entreprise(nom=nom, type_organisme=org_type)
                db.add(ent)
                db.flush()
            else:
                ent.type_organisme = org_type
            entreprises[nom] = ent

        # 2. Formations (3)
        formations_spec = [
            (
                "Sécurité Industrielle & HSE",
                "Maîtrise des risques industriels, protocoles HSE et interventions d'urgence sur site.",
            ),
            (
                "Data Science pour l'Industrie 4.0",
                "Analyse prédictive, capteurs IIoT et optimisation des procédés par apprentissage automatique.",
            ),
            (
                "Lean Management & Supply Chain",
                "Excellence opérationnelle, flux tirés et pilotage de la chaîne logistique industrielle.",
            ),
        ]
        formations: dict[str, Formation] = {}
        for nom_f, desc in formations_spec:
            form = db.query(Formation).filter(Formation.nom_formation == nom_f).first()
            if not form:
                form = Formation(nom_formation=nom_f, description=desc)
                db.add(form)
                db.flush()
            else:
                form.description = desc
            formations[nom_f] = form

        # 3. Salles (3)
        salles_spec = [
            ("Amphi EMINES A", 120),
            ("Salle CCI-104", 35),
            ("Salle Workshop B2", 25),
        ]
        salles: dict[str, Salle] = {}
        for nom_s, cap in salles_spec:
            salle = db.query(Salle).filter(Salle.nom_salle == nom_s).first()
            if not salle:
                salle = Salle(nom_salle=nom_s, capacite=cap)
                db.add(salle)
                db.flush()
            else:
                salle.capacite = cap
            salles[nom_s] = salle

        # 4. Formateurs (3)
        formateurs_spec = [
            ("Dr. Rachid Benjelloun", "r.benjelloun@emines-um6p.ma", "Sécurité Industrielle & HSE"),
            ("Pr. Salma El Haddadi", "s.elhaddadi@emines-um6p.ma", "IA & Data Science Industrielle"),
            ("Ing. Karim Tazi", "k.tazi@emines-um6p.ma", "Lean Manufacturing & Supply Chain"),
        ]
        formateurs: dict[str, Formateur] = {}
        for nom_fr, email_fr, spec in formateurs_spec:
            fr = db.query(Formateur).filter(Formateur.email == email_fr).first()
            if not fr:
                fr = Formateur(nom_complet=nom_fr, email=email_fr, specialite=spec)
                db.add(fr)
                db.flush()
            else:
                fr.nom_complet = nom_fr
                fr.specialite = spec
            formateurs[email_fr] = fr

        # 5. Sessions (5) across multiple days without room/trainer conflicts
        base_day = date.today()
        sessions_spec = [
            (
                "Sécurité Industrielle & HSE",
                "Amphi EMINES A",
                "r.benjelloun@emines-um6p.ma",
                base_day,
                time(9, 0),
                time(12, 30),
            ),
            (
                "Sécurité Industrielle & HSE",
                "Salle CCI-104",
                "r.benjelloun@emines-um6p.ma",
                base_day + timedelta(days=1),
                time(14, 0),
                time(17, 30),
            ),
            (
                "Data Science pour l'Industrie 4.0",
                "Salle CCI-104",
                "s.elhaddadi@emines-um6p.ma",
                base_day,
                time(9, 0),
                time(12, 30),
            ),
            (
                "Data Science pour l'Industrie 4.0",
                "Amphi EMINES A",
                "s.elhaddadi@emines-um6p.ma",
                base_day + timedelta(days=2),
                time(9, 0),
                time(12, 30),
            ),
            (
                "Lean Management & Supply Chain",
                "Salle Workshop B2",
                "k.tazi@emines-um6p.ma",
                base_day + timedelta(days=1),
                time(9, 0),
                time(13, 0),
            ),
        ]
        existing_sessions_count = db.query(SessionFormation).count()
        if existing_sessions_count == 0:
            for f_name, s_name, fr_email, s_date, h_deb, h_fin in sessions_spec:
                db.add(
                    SessionFormation(
                        id_formation=formations[f_name].id_formation,
                        id_salle=salles[s_name].id_salle,
                        id_formateur=formateurs[fr_email].id_formateur,
                        date_session=s_date,
                        heure_debut=h_deb,
                        heure_fin=h_fin,
                    )
                )
            db.flush()

        # 6. Participants (12): 8 pre-registered + 4 known badges with NO inscription yet
        participants_spec = [
            # 8 pre-registered
            ("Nadia El Mansouri", "nadia.elmansouri@ocpgroup.ma", "OCP-7241", "OCP Group", "Sécurité Industrielle & HSE", "QR-UM6P-OCP7241-F1"),
            ("Youssef Alaoui", "youssef.alaoui@ocpgroup.ma", "OCP-6392", "OCP Group", "Sécurité Industrielle & HSE", "QR-UM6P-OCP6392-F1"),
            ("Kenza Berrada", "kenza.berrada@um6p.ma", "UM6P-8821", "UM6P", "Sécurité Industrielle & HSE", "QR-UM6P-UM6P8821-F1"),
            ("Amine El Amrani", "amine.elamrani@ocpgroup.ma", "OCP-9482", "OCP Group", "Sécurité Industrielle & HSE", "QR-UM6P-OCP9482-F1"),
            ("Mehdi El Fassi", "mehdi.elfassi@jesagroup.com", "JESA-1092", "JESA Engineering", "Sécurité Industrielle & HSE", "QR-UM6P-JESA1092-F1"),
            ("Salma Lahlou", "salma.lahlou@um6p.ma", "UM6P-7734", "UM6P", "Data Science pour l'Industrie 4.0", "QR-UM6P-UM6P7734-F2"),
            ("Claire Moreau", "claire.moreau@atlas-ind.ma", "EXT-3310", "Atlas Industrial Solutions", "Data Science pour l'Industrie 4.0", "QR-UM6P-EXT3310-F2"),
            ("Omar Chraibi", "omar.chraibi@jesagroup.com", "JESA-2045", "JESA Engineering", "Lean Management & Supply Chain", "QR-UM6P-JESA2045-F3"),
            # 4 known participants WITHOUT invitation / inscription yet (for 4B Manuel)
            ("Sarah Bennani", "sarah.bennani@ocpgroup.ma", "OCP-4821", "OCP Group", None, None),
            ("Tariq Benjelloun", "tariq.benjelloun@jesagroup.com", "JESA-4418", "JESA Engineering", None, None),
            ("Hajar Sqalli", "hajar.sqalli@um6p.ma", "UM6P-5503", "UM6P", None, None),
            ("Yassine Kettani", "yassine.kettani@atlas-ind.ma", "EXT-6190", "Atlas Industrial Solutions", None, None),
        ]

        participants: dict[str, Participant] = {}
        for nom_p, email_p, mat, ent_name, f_name, qr_tok in participants_spec:
            p = db.query(Participant).filter(Participant.matricule == mat).first()
            if not p:
                p = Participant(
                    nom_complet=nom_p,
                    email=email_p,
                    matricule=mat,
                    id_entreprise=entreprises[ent_name].id_entreprise,
                )
                db.add(p)
                db.flush()
            participants[mat] = p

            if f_name and qr_tok:
                fid = formations[f_name].id_formation
                ins = (
                    db.query(Inscription)
                    .filter(
                        Inscription.id_participant == p.id_participant,
                        Inscription.id_formation == fid,
                    )
                    .first()
                )
                if not ins:
                    ins = Inscription(
                        id_participant=p.id_participant,
                        id_formation=fid,
                        type_inscription="prealable",
                        token_qr=qr_tok,
                    )
                    db.add(ins)
                    db.flush()

                inv = (
                    db.query(Invitation)
                    .filter(Invitation.id_inscription == ins.id_inscription)
                    .first()
                )
                if not inv:
                    db.add(
                        Invitation(
                            id_inscription=ins.id_inscription,
                            date_envoi=datetime.now(timezone.utc).replace(tzinfo=None),
                            statut_envoi="envoyee",
                            tentatives=1,
                        )
                    )
                    db.flush()

        # 7. Sample pointages for 3 participants
        f1_id = formations["Sécurité Industrielle & HSE"].id_formation
        sample_pointages = [
            ("OCP-7241", True, True, True, 1, 1),
            ("OCP-6392", True, True, False, 0, 1),
            ("UM6P-8821", True, False, False, 0, 0),
        ]
        for mat, entree, sess, resto, nb_r, nb_s in sample_pointages:
            pid = participants[mat].id_participant
            pt = (
                db.query(Pointage)
                .filter(Pointage.id_participant == pid, Pointage.id_formation == f1_id)
                .first()
            )
            if not pt:
                db.add(
                    Pointage(
                        id_participant=pid,
                        id_formation=f1_id,
                        entree_cci=entree,
                        session=sess,
                        resto=resto,
                        nb_passages_resto=nb_r,
                        nb_presences_salle=nb_s,
                    )
                )
        db.flush()

        # 8. RBAC login accounts (3)
        first_formateur = formateurs["r.benjelloun@emines-um6p.ma"]
        users_spec = [
            ("securite", "securite123", "SECURITE", None),
            ("formateur", "formateur123", "FORMATEUR", first_formateur.id_formateur),
            ("restau", "restau123", "RESTAU", None),
        ]
        for ident, raw_pw, role, f_id in users_spec:
            u = db.query(Utilisateur).filter(Utilisateur.identifiant == ident).first()
            if not u:
                u = Utilisateur(
                    identifiant=ident,
                    mot_de_passe_hash=hash_password(raw_pw),
                    type_utilisateur=role,
                    id_formateur=f_id,
                )
                db.add(u)
            else:
                u.mot_de_passe_hash = hash_password(raw_pw)
                u.type_utilisateur = role
                u.id_formateur = f_id

        db.commit()

        return {
            "entreprises": db.query(Entreprise).count(),
            "formations": db.query(Formation).count(),
            "salles": db.query(Salle).count(),
            "formateurs": db.query(Formateur).count(),
            "sessions": db.query(SessionFormation).count(),
            "participants": db.query(Participant).count(),
            "inscriptions": db.query(Inscription).count(),
            "invitations": db.query(Invitation).count(),
            "pointages": db.query(Pointage).count(),
            "utilisateurs": db.query(Utilisateur).count(),
        }
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def _load_font(size: int, bold: bool = False) -> ImageFont.ImageFont:
    candidates = (
        ["C:/Windows/Fonts/arialbd.ttf", "C:/Windows/Fonts/segoeuib.ttf"]
        if bold
        else ["C:/Windows/Fonts/arial.ttf", "C:/Windows/Fonts/segoeui.ttf"]
    )
    for path in candidates:
        if Path(path).exists():
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def _generate_qr_png(token: str, label: str, output_path: Path) -> None:
    qr = qrcode.QRCode(box_size=10, border=3)
    qr.add_data(token)
    qr.make(fit=True)
    qr_img = qr.make_image(fill_color="#1C1D1F", back_color="white").convert("RGB")
    canvas = Image.new("RGB", (qr_img.width + 80, qr_img.height + 120), "white")
    draw = ImageDraw.Draw(canvas)
    canvas.paste(qr_img, (40, 25))
    font_b = _load_font(20, bold=True)
    font_s = _load_font(16, bold=False)
    draw.text((40, qr_img.height + 35), label, fill="#1C1D1F", font=font_b)
    draw.text((40, qr_img.height + 65), f"Token: {token}", fill="#D04A26", font=font_s)
    canvas.save(output_path)


def _generate_badge_png(
    nom_complet: str,
    matricule: str,
    entreprise: str,
    department: str,
    output_path: Path,
) -> None:
    img = Image.new("RGB", (900, 540), "#FFFFFF")
    draw = ImageDraw.Draw(img)

    # Top accent banner
    draw.rectangle([0, 0, 900, 110], fill="#D04A26")
    draw.rectangle([0, 110, 900, 118], fill="#1C1D1F")
    draw.rectangle([16, 16, 884, 524], outline="#D5D5DA", width=3)

    f_header = _load_font(34, bold=True)
    f_sub = _load_font(22, bold=False)
    f_name = _load_font(44, bold=True)
    f_mat = _load_font(36, bold=True)
    f_label = _load_font(20, bold=True)

    draw.text((42, 34), f"{entreprise.upper()} — BADGE ACCÈS", fill="#FFFFFF", font=f_header)
    draw.text((42, 155), "TITULAIRE / NOM COMPLET", fill="#6E6E73", font=f_label)
    draw.text((42, 185), nom_complet, fill="#1C1D1F", font=f_name)

    draw.text((42, 275), "MATRICULE", fill="#6E6E73", font=f_label)
    draw.rounded_rectangle([40, 305, 410, 385], radius=12, fill="#FFF4F0", outline="#D04A26", width=3)
    draw.text((62, 324), matricule, fill="#D04A26", font=f_mat)

    draw.text((42, 415), "ENTITÉ / DIRECTION", fill="#6E6E73", font=f_label)
    draw.text((42, 445), department, fill="#1C1D1F", font=f_sub)

    # Decorative avatar box on right
    initials = "".join(part[0] for part in nom_complet.split()[:2]).upper()
    draw.rounded_rectangle([650, 165, 840, 375], radius=18, fill="#F1F1F4", outline="#C7C7CC", width=2)
    draw.text((705, 240), initials, fill="#1C1D1F", font=_load_font(56, bold=True))

    img.save(output_path)


def _generate_attendance_sheet_png(output_path: Path) -> None:
    """Create a realistic attendance sheet table PNG with names, matricules, and signature marks."""
    w, h = 1200, 1400
    img = Image.new("RGB", (w, h), "#FFFFFF")
    draw = ImageDraw.Draw(img)

    f_title = _load_font(34, bold=True)
    f_sub = _load_font(22, bold=False)
    f_head = _load_font(22, bold=True)
    f_row = _load_font(26, bold=False)

    draw.rectangle([40, 40, w - 40, 165], fill="#1C1D1F")
    draw.text((70, 62), "EMINES / UM6P — FEUILLE D'ÉMARGEMENT", fill="#FFFFFF", font=f_title)
    draw.text((70, 114), "Formation : Sécurité Industrielle & HSE  |  Salle : Amphi EMINES A", fill="#E5E5E7", font=f_sub)

    # Table headers
    top = 200
    row_h = 150
    col_x = [50, 480, 740, w - 50]
    draw.rectangle([col_x[0], top, col_x[3], top + 65], fill="#F1F1F3", outline="#333333", width=2)
    draw.text((col_x[0] + 20, top + 18), "Nom Complet", fill="#1C1D1F", font=f_head)
    draw.text((col_x[1] + 20, top + 18), "Matricule", fill="#1C1D1F", font=f_head)
    draw.text((col_x[2] + 20, top + 18), "Signature", fill="#1C1D1F", font=f_head)

    rows = [
        ("Nadia El Mansouri", "OCP-7241", True),
        ("Youssef Alaoui", "OCP-6392", True),
        ("Kenza Berrada", "UM6P-8821", True),
        ("Amine El Amrani", "OCP-9482", True),
        ("Mehdi El Fassi", "JESA-1092", False),
    ]

    y = top + 65
    for idx, (name, mat, signed) in enumerate(rows):
        draw.rectangle([col_x[0], y, col_x[3], y + row_h], outline="#555555", width=2)
        draw.line([col_x[1], y, col_x[1], y + row_h], fill="#555555", width=2)
        draw.line([col_x[2], y, col_x[2], y + row_h], fill="#555555", width=2)

        draw.text((col_x[0] + 22, y + 55), name, fill="#111111", font=f_row)
        draw.text((col_x[1] + 22, y + 55), mat, fill="#222222", font=f_row)

        if signed:
            # Draw realistic blue-ink handwritten-style signature squiggle + check mark
            sx = col_x[2] + 45
            sy = y + 95
            pts = [
                (sx, sy),
                (sx + 25, sy - 42),
                (sx + 48, sy - 10),
                (sx + 75, sy - 48),
                (sx + 108, sy - 12),
                (sx + 150, sy - 30),
                (sx + 210, sy - 18),
            ]
            draw.line(pts, fill="#1E40AF", width=5, joint="curve")
            # Initials flourish
            draw.arc([sx + 15, y + 32, sx + 125, y + 105], start=20, end=290, fill="#1E40AF", width=4)

        y += row_h

    img.save(output_path)


def generate_test_assets() -> list[str]:
    """Generate QR, known/unknown badge, and handwritten sheet PNGs in backend/test_assets/."""
    TEST_ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    generated: list[str] = []

    p1 = TEST_ASSETS_DIR / "qr_invite_amine.png"
    _generate_qr_png("QR-UM6P-OCP9482-F1", "Amine El Amrani (Sécurité HSE)", p1)
    generated.append(str(p1))

    p2 = TEST_ASSETS_DIR / "qr_invite_mehdi.png"
    _generate_qr_png("QR-UM6P-JESA1092-F1", "Mehdi El Fassi (Sécurité HSE)", p2)
    generated.append(str(p2))

    p3 = TEST_ASSETS_DIR / "badge_known_OCP4821.png"
    _generate_badge_png(
        nom_complet="Sarah Bennani",
        matricule="OCP-4821",
        entreprise="OCP Group",
        department="OCP Production Jorf Lasfar",
        output_path=p3,
    )
    generated.append(str(p3))

    p4 = TEST_ASSETS_DIR / "badge_new_NEW9901.png"
    _generate_badge_png(
        nom_complet="Ayoub Benmoussa",
        matricule="NEW-9901",
        entreprise="OCP Group",
        department="OCP Maintenance Industrielle",
        output_path=p4,
    )
    generated.append(str(p4))

    p5 = TEST_ASSETS_DIR / "attendance_sheet_sample.png"
    _generate_attendance_sheet_png(p5)
    generated.append(str(p5))

    return generated


if __name__ == "__main__":
    counts = seed_database()
    assets = generate_test_assets()
    print("Seeded um6p_attendance_v2:", counts)
    print("Generated test assets:")
    for asset in assets:
        print(" -", asset)
