# 🎓 Plateforme Intelligente de Gestion des Formations et des Présences (UM6P / EMINES)

> **Un système complet pour organiser des formations professionnelles, envoyer des invitations officielles avec QR code, suivre les présences sur le terrain depuis un smartphone et s'appuyer sur des assistants IA locaux toujours contrôlés par un humain.**

---

## 📑 Sommaire

- [1. Présentation du projet en termes simples](#1-présentation-du-projet-en-termes-simples)
- [2. Le parcours d'une formation de A à Z](#2-le-parcours-dune-formation-de-a-à-z)
- [3. Les profils utilisateurs et leurs écrans](#3-les-profils-utilisateurs-et-leurs-écrans)
- [4. Les assistants IA et la supervision humaine](#4-les-assistants-ia-et-la-supervision-humaine)
- [5. Visite guidée du dépôt](#5-visite-guidée-du-dépôt)
- [6. Organisation des données](#6-organisation-des-données)
- [7. Technologies utilisées](#7-technologies-utilisées)
- [8. Comment tester ou lancer le projet](#8-comment-tester-ou-lancer-le-projet)
- [9. Sécurité, confidentialité et garde-fous](#9-sécurité-confidentialité-et-garde-fous)
- [10. Petit glossaire pour les non-techniciens](#10-petit-glossaire-pour-les-non-techniciens)

---

## 1. Présentation du projet en termes simples

Organiser des formations au sein d'un centre comme le **Centre de Compétences Industrielles (CCI)** de l'**UM6P / EMINES** (par exemple pour des collaborateurs du Groupe OCP et d'entreprises partenaires) implique de nombreuses tâches répétitives et sources d'erreurs lorsqu'elles sont faites à la main :

- Créer les plannings en évitant de réserver deux fois la même salle ou le même formateur ;
- Inscrire les participants reçus par e-mail dans des fichiers Excel ;
- Générer et envoyer à chacun son invitation officielle avec son emploi du temps ;
- Contrôler qui est bien arrivé à l'entrée du centre, qui a assisté aux cours en salle et qui est passé au restaurant ;
- Recopier à la main les feuilles de présence papier et détecter les oublis ou incohérences ;
- Produire des statistiques fiables et des rapports Excel pour le suivi.

**Cette plateforme** rassemble toutes ces étapes dans un **écosystème numérique unifié** qui combine :
1. **Un portail web d'administration** pour tout piloter depuis un ordinateur ;
2. **Un générateur automatique d'invitations PDF avec QR code** aux couleurs de l'UM6P ;
3. **Une application mobile de terrain (Android & Web)** pour la sécurité, les formateurs et la restauration ;
4. **Des agents d'intelligence artificielle (IA) locaux**, capables de lire des e-mails, des fichiers Excel, des badges et des feuilles de présence manuscrites, tout en laissant **toujours la décision finale à l'administrateur**.

---

## 2. Le parcours d'une formation de A à Z

Le schéma ci-dessous résume comment toutes les pièces du projet travaillent ensemble :

```mermaid
flowchart LR
    A["1. Administration (Portail Web)<br/>Planifie formations, salles,<br/>formateurs et inscriptions"] --> B["2. Invitations PDF + QR<br/>Génération du pass officiel UM6P<br/>et envoi par e-mail"]
    E["E-mails & listes Excel<br/>reçus des entreprises"] --> IA1["Agent IA de Lecture<br/>Analyse et vérifie<br/>(sans agir seul)"]
    IA1 --> SUP["Boîte de supervision<br/>« Agents IA »<br/>Validation humaine"]
    SUP -->|Validation admin| B

    B --> C["3. Terrain (App Mobile)<br/>• Sécurité : scan QR ou badge<br/>• Formateur : photo feuille salle<br/>• Restau : photo feuille repas"]
    C --> IA2["Agent IA Vision (OCR)<br/>Lit les noms, matricules<br/>et signatures manuscrites"]
    IA2 -->|Lecture fiable| DB[("Base de données<br/>PostgreSQL commune")]
    IA2 -->|Lecture incertaine ou ambiguë| SUP

    DB --> CHK["Service des Pointages<br/>Détecte les anomalies<br/>(ex. repas sans entrée CCI)"]
    CHK --> SUP
    DB --> D["4. Tableau de bord & Rapports<br/>Statistiques en direct<br/>et exports Excel (.xlsx)"]
```

### Scénario concret

1. **Préparation** : L'administrateur crée une formation, associe des salles et des formateurs sur un calendrier (le système empêche automatiquement tout chevauchement d'horaire).
2. **Inscriptions & Invitations** : Les participants peuvent être inscrits manuellement ou via un fichier Excel envoyé par e-mail (pré-contrôlé par l'Agent IA de Lecture). Une fois validé, chaque inscrit reçoit par e-mail un **pass PDF UM6P** contenant son emploi du temps de la semaine et un **QR code unique**.
3. **Accueil au centre (Entrée CCI)** : L'agent de sécurité scanne le QR code du participant avec son smartphone. Si un participant arrive sans invitation (inscription sur place), l'agent photographie simplement son **badge professionnel** : l'IA lit automatiquement son nom, son matricule et son entreprise.
4. **Présence en salle & au restaurant** : Le formateur et l'équipe du restaurant photographient la **feuille d'émargement papier signée**. L'IA Vision repère automatiquement les noms et vérifie qui a signé. Si une écriture est difficile à lire ou correspond à deux personnes, la ligne n'est pas devinée au hasard : elle est envoyée à l'administrateur pour confirmation.
5. **Suivi & Pilotage** : Toutes les données convergent vers la même base de données. L'administrateur consulte en temps réel les taux de présence, corrige les anomalies signalées et télécharge des rapports Excel prêts à être partagés.

---

## 3. Les profils utilisateurs et leurs écrans

Le système est conçu autour de **4 profils d'utilisateurs**, chacun ne voyant que les outils dont il a réellement besoin :

| Profil | Outil utilisé | Ce qu'il peut faire |
| :--- | :--- | :--- |
| **Administrateur** | Portail Web (`frontend/`) | Gérer le catalogue de formations, les salles, les formateurs, les entreprises, les participants, la planification, les inscriptions, les présences, superviser les **Agents IA**, consulter les statistiques et exporter vers Excel. |
| **Agent de Sécurité** | App Mobile (`mobile app v2/`) — rôle `SECURITE` | Scanner les QR codes des invitations à l'entrée du CCI ou photographier le badge d'un participant non inscrit pour l'accueillir sur place (valide uniquement `entree_cci`). |
| **Formateur** | App Mobile (`mobile app v2/`) — rôle `FORMATEUR` | Photographier la feuille d'émargement de sa séance pour enregistrer automatiquement les présences en salle (valide uniquement `session`). |
| **Équipe Restauration** | App Mobile (`mobile app v2/`) — rôle `RESTAU` | Photographier la feuille de passage au restaurant pour comptabiliser les repas (valide uniquement `resto`). |

> **Cloisonnement des rôles** : Sur l'application mobile, chaque rôle est strictement limité à son propre périmètre. Un formateur ne peut pas modifier les passages au restaurant, et le restaurant ne peut pas modifier les entrées en salle.

---

## 4. Les assistants IA et la supervision humaine

Une particularité majeure de ce projet est son approche **prudente et transparente de l'IA** :

- **100 % locale (privée)** : Les modèles d'IA (famille *Qwen / Qwen-VL*) tournent localement sur l'ordinateur grâce à **Ollama**. Les données des participants, e-mails et photos de feuilles de présence ne sont envoyés vers aucun service cloud externe.
- **Supervision humaine obligatoire (*Human-in-the-Loop*)** : Aucun agent IA n'a le droit de prendre une décision critique tout seul (envoyer un e-mail, créer une inscription définitive ou deviner une identité ambiguë). Les agents **préparent le travail**, déposent une fiche claire dans la page **Agents IA** du portail web, et attendent la décision de l'administrateur (**Approuver**, **Modifier**, **Refuser**, **Reporter** ou **Ignorer**).

Le dépôt intègre trois assistants complémentaires :

1. **Agent IA de Lecture (`agent_inbox` / e-mails & Excel)** :
   - Lit les e-mails entrants (réclamations d'invitation non reçue, demandes de planification, listes de participants en `.xlsx`).
   - Vérifie les informations en **lecture seule** dans la base de données (est-ce que la personne existe ? est-elle inscrite ? une invitation a-t-elle déjà été envoyée ?).
   - Inspecte les fichiers Excel (colonnes obligatoires, doublons, lignes incomplètes) avant de demander à l'administrateur de choisir explicitement la formation cible et d'approuver l'import et l'envoi des invitations.
2. **Agent IA Vision (`mobile app v2` + pont Django `vision_bridge`)** :
   - Extrait les informations imprimées sur les **badges** et lit les **feuilles d'émargement manuscrites** (noms, matricules et présence d'une signature).
   - En cas de doute (écriture peu lisible, score de confiance insuffisant ou homonymes proches), envoie uniquement les lignes incertaines vers la boîte **Agents IA** du portail web pour que l'administrateur confirme la bonne personne (ou écarte une fausse détection).
3. **Service des Pointages (`anomaly_detection` & `regularisation`)** :
   - Contrôle la cohérence des présences enregistrées et signale les anomalies à vérifier, par exemple :
     - Un passage en salle ou au restaurant sans pointage préalable à l'**Entrée CCI** ;
     - Un pointage enregistré pour un participant qui n'avait pas encore d'inscription.
   - Permet de régulariser proprement les inscriptions « sur place » sans jamais effacer les pointages existants.

---

## 5. Visite guidée du dépôt

Voici l'organisation complète du dépôt afin de vous repérer facilement :

```text
./
├── backend/                     # Serveur principal d'administration (Django) + module Agents IA
├── frontend/                    # Portail web d'administration (React + Vite)
├── invitation_system/           # Générateur d'invitations PDF UM6P, QR codes et envoi d'e-mails
├── mobile app v2/               # Application mobile terrain (Android/Web) + serveur OCR (FastAPI)
├── maquettes/                   # Prototypes visuels initiaux (HTML/CSS/JS) lançables sans installation
├── LISEZ_MOI_AGENTS_IA.txt      # Note de livraison de la refonte de la page Agents IA (frontend)
├── LISEZ_MOI_PAGINATION.txt     # Note de livraison sur l'ajout de la pagination et le nettoyage UI
└── SUPPRIMER_SOUS_TITRES_UM6P.py# Petit script utilitaire historique pour alléger les en-têtes de pages
```

### Détail de chaque composant

| Dossier / Fichier | Rôle dans le projet | Documentation interne associée |
| :--- | :--- | :--- |
| **[`backend/`](backend/)** | **Cœur administratif (Django REST Framework)** : gère l'authentification sécurisée (JWT), les 9 ressources métier, le tableau de bord, les statistiques, la documentation interactive (Swagger/ReDoc), ainsi que le module `agent_inbox/` (boîte de supervision IA, lecture d'e-mails, import Excel contrôlé, pont Vision, détection d'anomalies et commandes d'exécution). | [`backend/README.md`](backend/README.md) |
| **[`frontend/`](frontend/)** | **Interface Web Administrateur (React)** : regroupe 10 écrans complets (*Tableau de bord, Modules, Planification, Participants, Formateurs, Inscriptions, Présences, Agents IA, Statistiques, Paramètres*), avec graphiques, tableaux paginés, filtres et exports Excel (`.xlsx`). | [`frontend/AGENTS_IA_FRONTEND_README.md`](frontend/AGENTS_IA_FRONTEND_README.md) |
| **[`invitation_system/`](invitation_system/)** | **Système d'invitations officielles** : génère des pass PDF A4 élégants aux couleurs et avec le logo de l'UM6P, intégrant le calendrier hebdomadaire (lundi–samedi) des séances et un QR code en mémoire, puis les expédie par e-mail (HTML + texte + PDF joint). Utilisé par le backend Django après approbation administrative. | Voir `pdf_generator.py`, `qr_generator.py`, `email_service.py` |
| **[`mobile app v2/`](mobile%20app%20v2/)** | **Application mobile de terrain & serveur OCR** : contient un serveur dédié **FastAPI** (`backend/`), l'agent **Vision OCR** (Ollama + OpenCV + RapidFuzz), des images de test (`test_assets/`), un script de lancement rapide Windows ([`start_app.ps1`](mobile%20app%20v2/start_app.ps1)), le blueprint technique PDF et l'interface mobile **React / TypeScript / Capacitor Android** (`frontend/`). | [`mobile app v2/technical bleuprint.pdf`](mobile%20app%20v2/technical%20bleuprint.pdf) |
| **[`maquettes/`](maquettes/UM6P_FINAL/)** | **Maquettes interactives de démonstration (`UM6P_FINAL`)** : version prototype autonome en HTML/CSS/JavaScript avec données fictives stockées dans le navigateur. Idéale pour visualiser les écrans en 10 secondes sans installer de base de données. | [`maquettes/UM6P_FINAL/LISEZ-MOI.txt`](maquettes/UM6P_FINAL/LISEZ-MOI.txt) & [`CORRESPONDANCE_BDD.md`](maquettes/UM6P_FINAL/CORRESPONDANCE_BDD.md) |
| **Fichiers à la racine** | Notes historiques de livraisons frontend ([`LISEZ_MOI_AGENTS_IA.txt`](LISEZ_MOI_AGENTS_IA.txt), [`LISEZ_MOI_PAGINATION.txt`](LISEZ_MOI_PAGINATION.txt)) et script utilitaire ponctuel ([`SUPPRIMER_SOUS_TITRES_UM6P.py`](SUPPRIMER_SOUS_TITRES_UM6P.py)) qui retirait les sous-titres descriptifs sous les titres de pages React. | — |

---

## 6. Organisation des données

Toute la plateforme s'appuie sur une base de données relationnelle **PostgreSQL** construite autour de **9 tables métier principales** (définies dans [`backend/database/schema.sql`](backend/database/schema.sql)) :

| Table | Ce qu'elle enregistre |
| :--- | :--- |
| **`entreprises`** | Les organismes et entreprises partenaires (ex. OCP, UM6P, JESA...). |
| **`participants`** | Les apprenants (nom complet, e-mail unique, matricule unique, entreprise). |
| **`formations`** | Le catalogue des modules/formations (intitulé, description). |
| **`formateurs`** | Les intervenants (nom, e-mail unique, spécialité). |
| **`salles`** | Les salles de formation et leur capacité d'accueil. |
| **`sessions`** | Le calendrier concret (formation, salle, formateur, date, heure de début et de fin). |
| **`inscriptions`** | Le lien entre un participant et une formation (`prealable` ou `sur_place`) + son jeton `token_qr` unique. |
| **`invitations`** | Le suivi d'envoi des e-mails d'invitation (`a_envoyer`, `envoyee`, `echec`, nombre de tentatives). |
| **`pointages`** | Le suivi de présence par participant et par formation : **Entrée CCI**, **Salle** (`session` + compteur), **Restaurant** (`resto` + compteur). |

À ce socle s'ajoutent **2 tables complémentaires** sans altérer les 9 tables métier :
- **`messages_agent`** (créée par Django `agent_inbox`) : la boîte de dialogue sécurisée entre les agents IA (Lecture, Vision, Service des pointages) et l'administrateur.
- **`utilisateurs`** (utilisée par l'application mobile) : les comptes de terrain (`SECURITE`, `FORMATEUR`, `RESTAU`).

### Des règles de qualité intégrées directement dans la base
- **Anti-conflits de planning** : PostgreSQL bloque automatiquement toute tentative de réserver la même salle ou le même formateur sur deux créneaux qui se chevauchent (via l'extension `btree_gist`).
- **Zéro doublon** : Un participant ne peut avoir qu'une seule inscription et qu'une seule fiche de pointage par formation.
- **Cohérence des présences** : Les compteurs (nombre de passages au restaurant / en salle) restent automatiquement cohérents avec les indicateurs Oui/Non.
- **Anti-double scan** : Sur mobile, un délai de sécurité de **5 minutes** (*cooldown*) empêche d'incrémenter deux fois la présence d'un participant par erreur.
- **Régularisation automatique contrôlée** : Un déclencheur SQL (migration `0002` d'`agent_inbox`) permet de créer automatiquement une inscription `sur_place` lorsqu'un pointage validé est enregistré pour un participant identifié.

---

## 7. Technologies utilisées

| Outil / Technologie | À quoi ça sert en termes simples | Où dans le projet |
| :--- | :--- | :--- |
| **PostgreSQL** | Le « classeur central » ultra-fiable qui stocke toutes les données et empêche les incohérences. | `backend/database/`, `mobile app v2/backend/database/` |
| **Python & Django (DRF)** | Le moteur côté serveur qui gère la logique d'administration, la sécurité et l'API du portail web. | `backend/` |
| **Python & FastAPI** | Un moteur serveur très rapide dédié à l'application mobile et à l'analyse d'images OCR. | `mobile app v2/backend/` |
| **React & Vite** | Les outils qui construisent les interfaces visuelles modernes et fluides (portail web et écran mobile). | `frontend/`, `mobile app v2/frontend/` |
| **Capacitor (Android) + MLKit** | Permet de transformer l'interface mobile en véritable application **Android** capable d'utiliser la caméra et de scanner des QR codes nativement. | `mobile app v2/frontend/android/` |
| **Ollama (Qwen / Qwen-VL)** | L'intelligence artificielle installée localement sur le PC pour analyser le texte (e-mails) et les images (badges et feuilles manuscrites). | `backend/agent_inbox/`, `mobile app v2/backend/` |
| **OpenCV, Pillow & RapidFuzz** | Outils de traitement d'image et de comparaison orthographique approximative (pour reconnaître un nom manuscrit même s'il comporte une petite faute). | `mobile app v2/backend/app/services/ocr_agent.py` |
| **ReportLab & qrcode** | Outils qui dessinent les invitations **PDF** officielles UM6P et génèrent les **QR codes**. | `invitation_system/` |
| **ExcelJS & OpenPyXL** | Permettent d'exporter des rapports Excel mis en forme depuis le portail web et de pré-analyser les fichiers `.xlsx` reçus par e-mail. | `frontend/`, `backend/agent_inbox/` |

---

## 8. Comment tester ou lancer le projet

Selon votre profil, vous pouvez soit **découvrir visuellement les écrans en quelques secondes**, soit **lancer l'environnement technique complet**.

### Option A — Découverte rapide sans installation complexe (Maquettes visuelles)

Si vous souhaitez simplement parcourir les écrans de l'interface d'administration avec des données de démonstration (sans installer PostgreSQL ni Node.js) :

1. Ouvrez le dossier [`maquettes/UM6P_FINAL/`](maquettes/UM6P_FINAL/).
2. Double-cliquez sur **`LANCER_SUR_WINDOWS.bat`** (nécessite uniquement Python 3).
3. Ouvrez votre navigateur sur **`http://localhost:8765/index.html`** (les identifiants fictifs sont préremplis).

---

### Option B — Installation technique complète (Développeurs / Évaluation)

> **Prérequis généraux** : Python 3.11+ (projet développé sur Python 3.14 pour Django), PostgreSQL 16/17/18, Node.js 18+ (et `npm` / `pnpm`), ainsi qu'[Ollama](https://ollama.com/) avec un modèle vision local (ex. `ollama pull qwen3-vl:4b`) si vous souhaitez activer les agents IA.

<details>
<summary><strong>1️⃣ Lancer le Backend Administrateur (Django + PostgreSQL)</strong></summary>

Consultez [`backend/README.md`](backend/README.md) pour le guide détaillé. Résumé sous Windows PowerShell :

```powershell
# 1. Préparer l'environnement Python
cd backend
python -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt

# 2. Créer la base PostgreSQL et charger le schéma (adapter le port si besoin : 5432 ou 5433)
psql -h localhost -p 5433 -U postgres -d postgres -c "CREATE DATABASE um6p_formations;"
psql -h localhost -p 5433 -U postgres -d um6p_formations -v ON_ERROR_STOP=1 -f database/extensions.sql
psql -h localhost -p 5433 -U postgres -d um6p_formations -v ON_ERROR_STOP=1 --single-transaction -f database/schema.sql

# 3. Configurer les variables locales (.env) à partir de .env.example
Copy-Item .env.example .env
# Renseigner DB_NAME, DB_USER, DB_PASSWORD, DB_HOST, DB_PORT, DJANGO_SECRET_KEY
# Optionnel pour les agents IA : AGENT_INBOX_API_KEY, OLLAMA_HOST, OLLAMA_MODEL, EMAIL_ACCOUNT, EMAIL_PASSWORD

# 4. Appliquer les migrations internes Django et créer un compte administrateur
python manage.py migrate --settings=config.migration_settings
python manage.py createsuperuser

# 5. Démarrer le serveur
python manage.py runserver 127.0.0.1:8000
```

- **API REST** : `http://127.0.0.1:8000/api/`
- **Administration Django** : `http://127.0.0.1:8000/admin/`
- **Documentation interactive Swagger / ReDoc** : `http://127.0.0.1:8000/api/docs/` et `http://127.0.0.1:8000/api/redoc/`

</details>

<details>
<summary><strong>2️⃣ Lancer le Portail Web Administrateur (React + Vite)</strong></summary>

```powershell
cd frontend
Copy-Item .env.example .env.local
# Par défaut dans .env.local : VITE_API_URL=http://127.0.0.1:8000/api/
# Pour relier la page « Agents IA » au vrai backend Django (au lieu du mode démo navigateur) :
# ajouter VITE_AGENT_INBOX_SOURCE=api dans .env.local

npm install
npm run dev
```

Ouvrez ensuite **`http://localhost:5173`** et connectez-vous avec le compte administrateur Django créé à l'étape précédente.

</details>

<details>
<summary><strong>3️⃣ Lancer l'Application Mobile & le Serveur OCR (FastAPI + React / Android)</strong></summary>

**Backend mobile (`mobile app v2/backend`)** :
```powershell
cd "mobile app v2\backend"
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

Copy-Item .env.example .env
# Adapter DATABASE_URL, SECRET_KEY, OLLAMA_HOST, OLLAMA_MODEL dans .env

# Initialiser les données de démonstration + table utilisateurs + images de test
python database/seed_examples.py
```

- **Lancement rapide (Windows)** : exécuter `.\start_app.ps1` dans `mobile app v2/` (démarre PostgreSQL, Ollama, affiche votre IP Wi-Fi locale pour le téléphone et lance FastAPI sur le port `8000`).
- **Note importante si Django et FastAPI tournent en même temps sur le même PC** : Django utilise le port `8000` par défaut (et le pont Vision de FastAPI appelle Django sur `http://127.0.0.1:8000`). Dans ce cas, démarrez FastAPI sur un autre port, par exemple :
  ```powershell
  uvicorn app.main:app --host 0.0.0.0 --port 8001
  ```
- **Comptes de démonstration** (créés par `seed_examples.py`) :
  - Sécurité : `securite` / `securite123`
  - Formateur : `formateur` / `formateur123`
  - Restauration : `restau` / `restau123`

**Interface mobile (`mobile app v2/frontend`)** :
```powershell
cd "mobile app v2\frontend"
pnpm install        # ou npm install
pnpm dev            # aperçu navigateur
```
Pour compiler et synchroniser l'application Android native (Capacitor), exécutez `pnpm build` puis `npx cap sync android` et ouvrez le dossier `android/` dans Android Studio.

</details>

<details>
<summary><strong>4️⃣ Commandes des Agents IA (Django management commands)</strong></summary>

Toutes les commandes sont conçues en **mode simulation / lecture seule par défaut** afin d'éviter toute écriture ou tout envoi accidentel. Depuis `backend/` :

```powershell
# Lire des e-mails (depuis un fichier test .eml ou la boîte IMAP)
python manage.py agent_lire_emails --eml-file exemple.eml
python manage.py agent_lire_emails --once

# Détecter les anomalies de pointage (simulation, puis --apply pour créer les alertes)
python manage.py agent_detecter_anomalies
python manage.py agent_detecter_anomalies --apply

# Régulariser les pointages valides sans inscription (simulation, puis --apply)
python manage.py agent_regulariser_inscriptions
python manage.py agent_regulariser_inscriptions --apply

# Générer un aperçu PDF d'invitation sans envoyer d'e-mail
python manage.py agent_apercu_invitation

# Exécuter les invitations Excel APPROUVÉES par l'admin (simulation par défaut)
python manage.py agent_executer_invitations --once --id 7
# Envoi réel uniquement si UM6P_AUTORISER_ENVOI=OUI dans backend/.env + drapeau --send

# Créer un cas de démonstration Vision sans photo
python manage.py agent_vision_demo --apply
```

*(Note : les fonctions Excel et PDF des commandes agents nécessitent également les bibliothèques `openpyxl`, `reportlab`, `qrcode`, `Pillow`, `pydantic`, `pydantic-settings` et `SQLAlchemy` dans l'environnement Python du backend.)*

</details>

<details>
<summary><strong>5️⃣ Lancer les tests automatisés</strong></summary>

- **Backend Django — Formations (74 tests)** :
  ```powershell
  cd backend
  python manage.py test formations --settings=config.test_settings --verbosity=2
  ```
- **Backend Django — Module Agents IA (`agent_inbox`)** :
  ```powershell
  cd backend
  python manage.py test agent_inbox --settings=config.test_settings --verbosity=2
  ```
- **Backend Mobile FastAPI (`pytest`)** :
  ```powershell
  cd "mobile app v2\backend"
  pytest
  ```
- **Maquettes (`UM6P_FINAL`)** :
  ```powershell
  cd maquettes\UM6P_FINAL
  node tests/validation.cjs
  ```

</details>

---

## 9. Sécurité, confidentialité et garde-fous

- **Authentification protégée** : L'accès au portail administrateur repose sur des jetons **JWT** à durée de vie courte (15 min), rotation automatique des jetons de renouvellement, révocation à la déconnexion et limitation du nombre de tentatives de connexion.
- **Séparation stricte entre l'interface web et les agents** : React ne communique jamais directement avec PostgreSQL ni avec les boîtes mail. Les échanges serveur-à-serveur des agents IA utilisent une clé dédiée (`X-UM6P-Agent-Key`) absente du code frontend.
- **Double verrou avant envoi d'e-mails** : Les invitations issues d'un fichier Excel ne sont jamais envoyées automatiquement par l'IA ; elles exigent une **approbation explicite de l'administrateur** dans l'interface, puis un verrou de configuration (`UM6P_AUTORISER_ENVOI=OUI`) côté serveur.
- **Protection des secrets** : Les fichiers `.env` contenant mots de passe et clés secrètes ne doivent jamais être partagés ni publiés dans un dépôt public ; utilisez toujours les modèles `.env.example` comme point de départ.
- **Cadre actuel** : Le projet est conçu et validé pour un **usage local / démonstration complète** (notamment sur réseau Wi-Fi local pour l'application Android). Une mise en production sur Internet nécessiterait l'activation de HTTPS, un serveur applicatif dédié et un durcissement réseau supplémentaire (une base préparatoire existe dans `backend/config/production_settings.py`).

---

## 10. Petit glossaire pour les non-techniciens

| Terme | Explication simple |
| :--- | :--- |
| **Frontend** | La partie visible d'une application : les pages, boutons, tableaux et formulaires sur lesquels vous cliquez. |
| **Backend** | Les « coulisses » : le programme sur le serveur qui vérifie vos droits, applique les règles métier et enregistre les données. |
| **Base de données (PostgreSQL)** | L'espace de stockage structuré où sont conservés durablement les participants, formations, plannings et présences. |
| **API (REST)** | Le « guichet » standardisé qui permet à l'interface web ou mobile de discuter de façon sécurisée avec le backend. |
| **QR Code** | Le carré en noir et blanc figurant sur l'invitation PDF : le scanner avec le téléphone identifie instantanément l'inscription du participant. |
| **OCR (Reconnaissance optique de caractères)** | Technologie permettant à l'ordinateur de « lire » du texte sur une photo (ici, un badge ou une feuille d'émargement signée à la main). |
| **LLM / Ollama** | Un modèle d'intelligence artificielle capable de comprendre du texte ou des images, exécuté directement sur votre propre ordinateur grâce au logiciel Ollama. |
| **JWT (Jeton d'accès)** | Un « badge numérique » temporaire remis après la connexion, qui prouve votre identité à chaque action sans avoir à retaper votre mot de passe. |
