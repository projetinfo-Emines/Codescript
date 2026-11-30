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

## Reconstruction de la base de données

Le dossier `database/` contient deux fichiers SQL :

- `extensions.sql` : installation des extensions PostgreSQL.
- `schema.sql` : création des neuf tables métier,
  des contraintes, des relations et des index.

### 1. Créer une base PostgreSQL vide

Créer une base nommée `um6p_formations`.

### 2. Installer les extensions

Depuis le dossier backend :

```bash
psql -h localhost -p 5433 -U postgres -d um6p_formations -v ON_ERROR_STOP=1 -f database/extensions.sql
```

### 3. Créer les tables métier

```bash
psql -h localhost -p 5433 -U postgres -d um6p_formations -v ON_ERROR_STOP=1 --single-transaction -f database/schema.sql
```

### 4. Configurer le fichier .env

Adapter les paramètres à son installation PostgreSQL.

DB_NAME=um6p_formations
DB_USER=postgres
DB_PASSWORD=your_password
DB_HOST=localhost
DB_PORT=5433
DJANGO_SECRET_KEY=your_secret_key

Générer une clé secrète Django personnelle :

```bash
python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
```

Ne jamais publier le fichier .env sur GitHub.

### 5. Créer les tables internes Django

```bash
python manage.py migrate
```

### 6. Créer un compte administrateur

```bash
python manage.py createsuperuser
```

### 7. Démarrer le serveur

```bash
python manage.py runserver
```

Les scripts SQL ne contiennent aucune donnée personnelle
ni aucun compte utilisateur.

La reconstruction a été vérifiée avec PostgreSQL 18.6.
Les commandes SQL supposent que psql est accessible
depuis le terminal. Sinon, utiliser son chemin complet.

Adapter le port PostgreSQL à son installation.
Exécuter les scripts uniquement sur une base vide.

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
## Tests automatisés

Le backend dispose de 67 tests automatisés utilisant Django Test Framework et Django REST Framework.

### Exécution

Depuis le dossier `backend`, avec l'environnement virtuel activé :

```powershell
python manage.py test formations --settings=config.test_settings --verbosity=2
```

Le serveur PostgreSQL doit être démarré. Il n'est pas nécessaire de lancer le serveur Django.

### Isolation des données

Les tests utilisent une base temporaire nommée `test_um6p_formations`.

Le Test Runner personnalisé :

1. Crée la base temporaire.
2. Applique les migrations internes de Django.
3. Vérifie le nom de la base utilisée.
4. Installe les extensions PostgreSQL et les neuf tables métier.
5. Exécute les tests.
6. Supprime la base temporaire.

La base principale `um6p_formations` n'est pas utilisée pour les opérations métier des tests.

### Couverture fonctionnelle

| Catégorie | Nombre de tests |
|---|---:|
| Base de données | 3 |
| Authentification et permissions | 6 |
| CRUD des participants | 9 |
| Inscriptions | 9 |
| Planification | 9 |
| Pointages et compteurs | 14 |
| Dashboard | 5 |
| Statistiques | 12 |
| **Total** | **67** |

### Fichiers associés

- `config/test_settings.py` : configuration dédiée aux tests.
- `config/test_runner.py` : installation du schéma métier dans la base temporaire.
- `formations/tests.py` : scénarios de tests automatisés.
- `database/extensions.sql` : extensions PostgreSQL.
- `database/schema.sql` : structure des tables métier.

### Limites actuelles

- Le chemin de l'exécutable `psql` correspond actuellement à PostgreSQL 18 sous Windows.
- L'option `--keepdb` n'est pas prise en charge.
- Les tests doivent être exécutés sans parallélisation.
- Les tests ne couvrent pas exhaustivement tous les endpoints CRUD, les accès concurrents, la cybersécurité et l'intégration avec React.
- Les agents IA et les applications externes sont hors périmètre.