# UM6P - EMINES : Gestion des Formations et des Présences

Système de gestion des présences et des formations pour **l'EMINES - Université Mohammed VI Polytechnique (UM6P)**.

Cette solution comprend un backend robuste FastAPI + PostgreSQL 16, un agent IA Vision OCR propulsé par Gemini 2.5 Flash, une application mobile Flutter (Android) alignée sur la maquette Figma officielle, ainsi qu'une interface web institutionnelle.

---

## 🏗️ Architecture du Projet

```
projet info/
├── backend/                  # Serveur API FastAPI & Services IA
│   ├── app/
│   │   ├── config.py         # Configuration centralisée (pydantic-settings)
│   │   ├── database.py       # Session SQLAlchemy 2.0 & connexion PostgreSQL
│   │   ├── models.py         # Schéma relationnel (MCD/MLD validé)
│   │   ├── schemas.py        # Schémas de validation Pydantic v2
│   │   ├── auth.py           # Authentification JWT & RBAC
│   │   ├── routers/          # Routes API (auth, formations, pointages, vision_ocr, participants)
│   │   └── services/
│   │       ├── ocr_agent.py  # Agent IA Vision (Gemini 2.5 Flash + Structured Outputs)
│   │       └── fuzzy_matcher.py # Rapprochement flou RapidFuzz & pg_trgm
│   ├── seed_data.py          # Script de peuplement initial
│   ├── test_api.py           # Suite de tests d'intégration API
│   └── requirements.txt      # Dépendances Python
│
├── frontend/                 # Interface Web Institutionnelle UM6P
│   ├── index.html            # Dashboard & formulaires d'accès
│   ├── app.css               # Charte graphique terracotta UM6P (#D04A26)
│   └── app.js                # Logique frontend & consommation API
│
├── mobile_flutter/           # Application Mobile Android (Flutter)
│   ├── lib/
│   │   ├── core/             # Thème Figma, client réseau Dio, stockage sécurisé
│   │   ├── features/
│   │   │   ├── auth/         # Écran de connexion (cartes empilées, logo tuiles UM6P)
│   │   │   ├── dashboard/    # Tableau de bord par rôle (Sécurité, Formateur, Restau)
│   │   │   ├── scanner/      # Scanner QR Code interactif (mobile_scanner)
│   │   │   ├── attendance/   # Liste et émargement des présences
│   │   │   └── ocr/          # Capture & OCR intelligent des feuilles d'émargement
│   │   └── main.dart         # Point d'entrée de l'application
│   └── pubspec.yaml          # Dépendances Flutter
│
├── schema.sql                # Script DDL PostgreSQL complet (avec pg_trgm)
├── unblock_firewall.bat      # Script utilitaire d'autorisation du port 8000
└── README.md
```

---

## 👥 Rôles & Contrôle d'Accès (RBAC)

| Rôle | Identifiant | Mot de passe | Périmètre & Droits |
| :--- | :--- | :--- | :--- |
| **🛡️ Sécurité** | `securite` | `um6p2026!` | Contrôle d'accès portail CCI, validation entrée des participants, inscriptions sur place |
| **👨‍🏫 Formateur** | `formateur` | `um6p2026!` | Émargement en salle de cours, scan QR Code, OCR des feuilles manuscrites, suivi d'assiduité |
| **🍽️ Restauration** | `restau` | `um6p2026!` | Pointage self/restaurant, décompte des repas et alertes passages multiples |

---

## 🚀 Démarrage Rapide

### 1. Base de données PostgreSQL
Assurez-vous que PostgreSQL 16 est installé avec l'extension `pg_trgm` :
```sql
CREATE DATABASE um6p_attendance;
\c um6p_attendance
\i schema.sql
```

### 2. Démarrage du Backend FastAPI
```bash
cd backend
python -m venv .venv
# Sur Windows :
.\.venv\Scripts\activate
# Sur Linux/macOS :
source .venv/bin/activate

pip install -r requirements.txt
python seed_data.py
python -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```
- **Documentation Swagger UI :** [http://localhost:8000/docs](http://localhost:8000/docs)
- **Interface Web :** [http://localhost:8000/](http://localhost:8000/)

### 3. Application Mobile Flutter
```bash
cd mobile_flutter
flutter pub get
flutter run
```
Pour compiler l'APK Android de production/debug :
```bash
flutter build apk --debug
```

---

## 🔍 Vision AI OCR (Gemini 2.5 Flash)
- Détection et extraction des badges physiques (numéro de matricule, nom, prénom).
- Numérisation automatique des feuilles d'émargement collectives manuscrites.
- Rapprochement déterministe avec `RapidFuzz` et similarité trigramme PostgreSQL (`pg_trgm`) pour corriger les fautes de frappe et variations d'écriture.

---

## 🎨 Design & Charte Graphique
- Couleurs institutionnelles UM6P : Terracotta `#D04A26`, Fond `#F8F8F9`, Anthracite `#1E293B`.
- Typographie soignée, cartes d'entrées biseautées et micro-interactions conformes au design Figma.
