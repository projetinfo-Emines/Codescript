import sys
import os
from datetime import datetime, date, time, timedelta

# Add backend directory to path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from app.database import SessionLocal, engine
from app.models import (
    Base, Entreprise, Formation, Participant, Formateur, 
    Salle, SessionModel, Inscription, Pointage, Utilisateur
)
from app.auth import get_password_hash

def seed_database():
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        print("🌱 Seeding database um6p_attendance...")

        # 1. ENTREPRISES
        entreprises_data = [
            {"nom": "OCP Group", "type_organisme": "Industrie Chimique & Minière"},
            {"nom": "UM6P - Benguerir", "type_organisme": "Université & Recherche"},
            {"nom": "EMINES School of Industrial Management", "type_organisme": "Grande École d'Ingénieurs"},
            {"nom": "Capgemini Maroc", "type_organisme": "ESN & Conseil IT"},
            {"nom": "Bank of Africa", "type_organisme": "Banque & Finance"},
        ]
        ent_objs = {}
        for e in entreprises_data:
            existing = db.query(Entreprise).filter(Entreprise.nom == e["nom"]).first()
            if not existing:
                existing = Entreprise(**e)
                db.add(existing)
                db.flush()
            ent_objs[e["nom"]] = existing

        # 2. FORMATIONS
        formations_data = [
            {
                "nom_formation": "Intelligence Artificielle & Vision par Ordinateur pour l'Industrie 4.0",
                "description": "Formation d'excellence sur les modèles multimodaux, le deep learning et l'OCR de précision appliqués aux chaînes industrielles."
            },
            {
                "nom_formation": "Cybersécurité Avancée & Sécurité des Systèmes d'Information",
                "description": "Sécurisation des architectures cloud, cryptographie moderne et audits de résilience."
            },
            {
                "nom_formation": "Management Agile & Transformation Digitale",
                "description": "Pilotage des projets technologiques complexes avec les méthodes Lean et Scrum à grande échelle."
            }
        ]
        form_objs = []
        for f in formations_data:
            existing = db.query(Formation).filter(Formation.nom_formation == f["nom_formation"]).first()
            if not existing:
                existing = Formation(**f)
                db.add(existing)
                db.flush()
            form_objs.append(existing)

        f_ia = form_objs[0]

        # 3. SALLES
        salles_data = [
            {"nom_salle": "Salle Turing (Lab IA)", "capacite": 35},
            {"nom_salle": "Amphi Ibn Khaldoun", "capacite": 120},
            {"nom_salle": "Salle Al-Khwarizmi", "capacite": 40},
            {"nom_salle": "Salle Fatima Al-Fihriya", "capacite": 25},
        ]
        salle_objs = {}
        for s in salles_data:
            existing = db.query(Salle).filter(Salle.nom_salle == s["nom_salle"]).first()
            if not existing:
                existing = Salle(**s)
                db.add(existing)
                db.flush()
            salle_objs[s["nom_salle"]] = existing

        # 4. FORMATEURS
        formateurs_data = [
            {
                "nom_complet": "Dr. Mehdi Alami",
                "email": "mehdi.alami@emines.um6p.ma",
                "specialite": "Vision par Ordinateur & Deep Learning"
            },
            {
                "nom_complet": "Prof. Fatima Zahra Bennani",
                "email": "fz.bennani@emines.um6p.ma",
                "specialite": "Cybersécurité & Réseaux"
            }
        ]
        formateur_objs = []
        for fmt in formateurs_data:
            existing = db.query(Formateur).filter(Formateur.email == fmt["email"]).first()
            if not existing:
                existing = Formateur(**fmt)
                db.add(existing)
                db.flush()
            formateur_objs.append(existing)

        fmt_alami = formateur_objs[0]

        # 5. SESSIONS
        today = date.today()
        existing_session = db.query(SessionModel).filter(
            SessionModel.id_formation == f_ia.id_formation,
            SessionModel.date_session == today
        ).first()
        if not existing_session:
            new_session = SessionModel(
                id_formation=f_ia.id_formation,
                id_salle=salle_objs["Salle Turing (Lab IA)"].id_salle,
                id_formateur=fmt_alami.id_formateur,
                date_session=today,
                heure_debut=time(9, 0),
                heure_fin=time(17, 30)
            )
            db.add(new_session)
            db.flush()

        # 6. PARTICIPANTS
        participants_data = [
            {"nom_complet": "Karim Mansouri", "email": "k.mansouri@ocpgroup.ma", "matricule": "UM6P-2026-001", "ent": "OCP Group"},
            {"nom_complet": "Salma Berrada", "email": "salma.berrada@emines.um6p.ma", "matricule": "UM6P-2026-002", "ent": "EMINES School of Industrial Management"},
            {"nom_complet": "Youssef El Amrani", "email": "y.elamrani@capgemini.com", "matricule": "UM6P-2026-003", "ent": "Capgemini Maroc"},
            {"nom_complet": "Mehdi Chraibi", "email": "m.chraibi@bankofafrica.ma", "matricule": "UM6P-2026-004", "ent": "Bank of Africa"},
            {"nom_complet": "Leila Benjelloun", "email": "l.benjelloun@ocpgroup.ma", "matricule": "UM6P-2026-005", "ent": "OCP Group"},
            {"nom_complet": "Hicham Alaoui", "email": "h.alaoui@um6p.ma", "matricule": "UM6P-2026-006", "ent": "UM6P - Benguerir"},
            {"nom_complet": "Fatima Tahiri", "email": "f.tahiri@capgemini.com", "matricule": "UM6P-2026-007", "ent": "Capgemini Maroc"},
            {"nom_complet": "Omar Tazi", "email": "omar.tazi@ocpgroup.ma", "matricule": "UM6P-2026-008", "ent": "OCP Group"},
            {"nom_complet": "Zineb Kabbaj", "email": "z.kabbaj@emines.um6p.ma", "matricule": "UM6P-2026-009", "ent": "EMINES School of Industrial Management"},
            {"nom_complet": "Amine Idrissi", "email": "a.idrissi@bankofafrica.ma", "matricule": "UM6P-2026-010", "ent": "Bank of Africa"},
            {"nom_complet": "Houda Senhaji", "email": "h.senhaji@ocpgroup.ma", "matricule": "UM6P-2026-011", "ent": "OCP Group"},
            {"nom_complet": "Tariq Bouzid", "email": "t.bouzid@capgemini.com", "matricule": "UM6P-2026-012", "ent": "Capgemini Maroc"},
        ]

        part_objs = []
        for p in participants_data:
            existing = db.query(Participant).filter(Participant.matricule == p["matricule"]).first()
            if not existing:
                existing = Participant(
                    nom_complet=p["nom_complet"],
                    email=p["email"],
                    matricule=p["matricule"],
                    id_entreprise=ent_objs[p["ent"]].id_entreprise
                )
                db.add(existing)
                db.flush()
            part_objs.append(existing)

        # 7. INSCRIPTIONS & INITIAL POINTAGES
        for idx, p in enumerate(part_objs):
            # Inscription
            insc = db.query(Inscription).filter(
                Inscription.id_participant == p.id_participant,
                Inscription.id_formation == f_ia.id_formation
            ).first()
            if not insc:
                insc = Inscription(
                    id_participant=p.id_participant,
                    id_formation=f_ia.id_formation,
                    type_inscription="prealable" if idx < 10 else "sur_place",
                    token_qr=f"QR-UM6P-{p.matricule.replace('UM6P-2026-', '')}"
                )
                db.add(insc)
                db.flush()

            # Pointage with realistic variety
            ptg = db.query(Pointage).filter(
                Pointage.id_participant == p.id_participant,
                Pointage.id_formation == f_ia.id_formation
            ).first()
            if not ptg:
                has_cci = idx < 8       # First 8 entered campus
                has_session = idx < 6   # First 6 in room
                has_resto = idx < 3     # First 3 had lunch
                ptg = Pointage(
                    id_participant=p.id_participant,
                    id_formation=f_ia.id_formation,
                    entree_cci=has_cci,
                    session=has_session,
                    resto=has_resto,
                    nb_passages_resto=1 if has_resto else 0,
                    nb_presences_salle=1 if has_session else 0
                )
                db.add(ptg)

        # 8. UTILISATEURS (RBAC)
        users_data = [
            {
                "identifiant": "securite",
                "mot_de_passe": "um6p2026!",
                "type_utilisateur": "SECURITE",
                "id_formateur": None
            },
            {
                "identifiant": "formateur",
                "mot_de_passe": "um6p2026!",
                "type_utilisateur": "FORMATEUR",
                "id_formateur": fmt_alami.id_formateur
            },
            {
                "identifiant": "restau",
                "mot_de_passe": "um6p2026!",
                "type_utilisateur": "RESTAU",
                "id_formateur": None
            },
            {
                "identifiant": "admin",
                "mot_de_passe": "admin123",
                "type_utilisateur": "SECURITE",
                "id_formateur": None
            },
            {
                "identifiant": "abdelkhalek.azzouzi",
                "mot_de_passe": "um6p2026!",
                "type_utilisateur": "SECURITE",
                "id_formateur": None
            }
        ]

        for u in users_data:
            existing = db.query(Utilisateur).filter(Utilisateur.identifiant == u["identifiant"]).first()
            if not existing:
                pwd_hash = get_password_hash(u["mot_de_passe"])
                existing = Utilisateur(
                    identifiant=u["identifiant"],
                    mot_de_passe_hash=pwd_hash,
                    type_utilisateur=u["type_utilisateur"],
                    id_formateur=u["id_formateur"]
                )
                db.add(existing)

        db.commit()
        print("✅ Database seeding completed successfully!")
        print("   Users created:")
        for u in users_data:
            print(f"   - {u['identifiant']} ({u['type_utilisateur']}) | Password: {u['mot_de_passe']}")

    except Exception as ex:
        db.rollback()
        print(f"❌ Error seeding database: {ex}")
        raise ex
    finally:
        db.close()

if __name__ == "__main__":
    seed_database()
