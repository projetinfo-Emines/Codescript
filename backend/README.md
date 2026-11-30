# UM6P — Plateforme de gestion des formations

## 1. Présentation du projet

Ce backend constitue la partie serveur de la plateforme administrative de gestion des formations UM6P.

Il permet de gérer :

- Les entreprises et les participants.
- Les formations et les formateurs.
- Les salles et la planification des sessions.
- Les inscriptions préalables et sur place.
- Les invitations.
- Les pointages et les présences.
- Le tableau de bord et les statistiques.
- L'authentification des administrateurs.

Le backend communique avec PostgreSQL et expose des API REST destinées au frontend React.

L'intégration des agents intelligents et des applications mobiles ne fait pas partie du périmètre actuel.

## 2. Technologies utilisées

| Technologie | Rôle |
|---|---|
| Python 3.14 | Langage du backend |
| Django 5.2 | Framework backend |
| Django REST Framework | Création des API REST |
| PostgreSQL 18 | Base de données relationnelle |
| Psycopg | Connexion Python–PostgreSQL |
| Simple JWT | Authentification par jetons |
| Django Filter | Recherche, filtrage et tri |
| Django CORS Headers | Autorisation des échanges avec React |
| Python Dotenv | Gestion des variables d'environnement |
| Drf-spectacular | Documentation OpenAPI |
| Swagger UI | Documentation interactive des API |
| Git | Gestion des versions |

## 3. Architecture

```text
Frontend React
      |
      | HTTP / JSON / JWT
      |
Backend Django REST Framework
      |
      | ORM Django / Psycopg
      |
PostgreSQL
```

Le frontend ne communique jamais directement avec PostgreSQL.

## 4. Structure du backend

```text
backend/
├── config/
│   ├── settings.py
│   ├── urls.py
│   ├── asgi.py
│   └── wsgi.py
├── formations/
│   ├── migrations/
│   ├── models.py
│   ├── serializers.py
│   ├── views.py
│   ├── urls.py
│   ├── admin.py
│   ├── apps.py
│   └── tests.py
├── venv/
├── .env
├── .env.example
├── .gitignore
├── manage.py
├── requirements.txt
├── schema.yaml
└── README.md
```

## 5. Installation

### Prérequis

- Python 3.14
- PostgreSQL
- Git
- Une base de données contenant le schéma métier UM6P

### Création de l'environnement virtuel

```powershell
cd backend
python -m venv venv
```

### Activation sous Windows PowerShell

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\venv\Scripts\Activate.ps1
```

### Installation des dépendances

```powershell
python -m pip install -r requirements.txt
```

## 6. Configuration de PostgreSQL

Créer un fichier `.env` à partir de `.env.example`.

```ini
DB_NAME=um6p_formations
DB_USER=postgres
DB_PASSWORD=your_password
DB_HOST=localhost
DB_PORT=5433
```

Remplacer les valeurs par les paramètres réels de PostgreSQL.

Le fichier `.env` est confidentiel et ne doit jamais être partagé.

Les neuf tables métier sont :

- entreprises
- participants
- formations
- formateurs
- salles
- sessions
- inscriptions
- invitations
- pointages

Ces tables sont gérées directement dans PostgreSQL. Les modèles Django correspondants utilisent `managed = False`.

Le schéma métier doit donc être installé séparément avant d'utiliser le backend.

## 7. Initialisation de Django

Vérifier la configuration :

```powershell
python manage.py check
```

Vérifier les migrations prévues :

```powershell
python manage.py migrate --plan
```

Appliquer les migrations internes :

```powershell
python manage.py migrate
```

Créer un compte administrateur :

```powershell
python manage.py createsuperuser
```

## 8. Lancement du backend

Vérifier que PostgreSQL est démarré, puis exécuter :

```powershell
python manage.py runserver
```

Adresse du backend :

http://127.0.0.1:8000/

Le serveur fonctionne actuellement en local uniquement.

## 9. Liste des API

| Endpoint | Fonction |
|---|---|
| /api/entreprises/ | Gestion des entreprises |
| /api/participants/ | Gestion des participants |
| /api/formations/ | Gestion des formations |
| /api/formateurs/ | Gestion des formateurs |
| /api/salles/ | Gestion des salles |
| /api/sessions/ | Planification des sessions |
| /api/inscriptions/ | Gestion des inscriptions |
| /api/invitations/ | Gestion des invitations |
| /api/pointages/ | Gestion des présences |
| /api/formations/{id}/participants/ | Inscrits et non-inscrits |
| /api/dashboard/ | Tableau de bord |
| /api/statistiques/ | Statistiques globales ou par formation |
| /api/token/ | Obtention des jetons JWT |
| /api/token/refresh/ | Renouvellement du jeton |
| /api/token/verify/ | Vérification du jeton |

Les API CRUD utilisent les méthodes HTTP GET, POST, PUT, PATCH et DELETE.

## 10. Authentification

Les API métier sont réservées aux administrateurs authentifiés possédant le statut `is_staff=True`.

Pour obtenir les jetons JWT, envoyer une requête POST à `/api/token/` :

```json
{
    "username": "admin_um6p",
    "password": "your_password"
}
```

Pour accéder aux API protégées, ajouter l'en-tête HTTP :

```http
Authorization: Bearer ACCESS_TOKEN
```

Durée de validité :

- Access token : 30 minutes.
- Refresh token : 24 heures.

Codes HTTP principaux :

| Code | Signification |
|---|---|
| 200 | Requête réussie |
| 201 | Ressource créée |
| 204 | Ressource supprimée |
| 400 | Données invalides |
| 401 | Authentification absente ou invalide |
| 403 | Permissions insuffisantes |
| 404 | Ressource introuvable |

## 11. Documentation interactive

Administration Django :

http://127.0.0.1:8000/admin/

Swagger UI :

http://127.0.0.1:8000/api/docs/

ReDoc :

http://127.0.0.1:8000/api/redoc/

Schéma OpenAPI :

http://127.0.0.1:8000/api/schema/

La documentation nécessite une connexion administrateur à Django.

Pour régénérer et valider le schéma :

```powershell
python manage.py spectacular --file schema.yaml --validate
```

## 12. Règles métier

- Interdiction des conflits horaires pour une même salle.
- Interdiction des conflits horaires pour un même formateur.
- Une seule inscription par participant et par formation.
- Un seul pointage par participant et par formation.
- Cohérence automatique entre les présences et leurs compteurs lors des mises à jour prévues par l'API.
- Distinction entre les inscriptions préalables et sur place.
- Calcul dynamique des statistiques à partir de PostgreSQL.

## 13. Configuration du frontend

Origines actuellement autorisées par CORS :

```text
http://localhost:5173
http://127.0.0.1:5173
```

Adresse de base des API :

```text
http://127.0.0.1:8000/api/
```

## 14. Sécurité

La configuration actuelle est destinée au développement local.

Mesures déjà mises en place :

- Authentification JWT.
- Permissions administrateur.
- Hachage des mots de passe.
- Variables d'environnement pour les identifiants PostgreSQL.
- Restrictions CORS.
- Accès réseau limité à localhost.

Améliorations futures :

- HTTPS.
- Protection contre les tentatives répétées de connexion.
- Révocation des jetons JWT.
- Gestion détaillée des rôles et permissions.
- Compte PostgreSQL avec privilèges limités.
- Sécurisation de la clé secrète Django.
- Stockage sécurisé des jetons côté frontend.
- Audit de cybersécurité.
- Configuration d'un serveur de production.

## 15. Limites actuelles

- Le Dashboard retourne au maximum cinq prochaines sessions et cinq dernières inscriptions.
- Les statistiques de présence sont calculées par inscription à une formation et non par session.
- Les participants non inscrits sont exclus des taux de présence.
- Les compteurs globaux peuvent inclure les pointages de participants non inscrits.
- Un taux de présence vaut zéro en l'absence d'inscriptions.
- Les formations futures sont incluses dans les statistiques globales.
- La documentation des réponses JSON personnalisées reste à détailler.
- Le script de création du schéma métier PostgreSQL reste à préparer.
- Les tests automatisés restent à développer.
- Les agents intelligents ne sont pas connectés.
- La configuration réseau est reportée.

## 16. État du projet

Version : 1.0.0 — Développement local.

Backend fonctionnel, en cours de préparation pour l'intégration avec React.