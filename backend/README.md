# UM6P — Plateforme de gestion des formations

Version 1.0.0 — Backend administratif, développement local.

## 1. Périmètre et architecture

Le backend gère les entreprises, participants, formations, formateurs, salles, sessions, inscriptions, invitations et pointages. Il fournit également le dashboard, les statistiques et l'authentification administrateur.

```text
React / Vite → HTTP / JSON / JWT → Django REST Framework → ORM / Psycopg → PostgreSQL
```

React ne se connecte jamais directement à PostgreSQL. Les agents IA et les applications mobiles ne sont pas intégrés.

| Technologie | Rôle |
|---|---|
| Python 3.14 | Langage serveur |
| Django 5.2 | Framework, ORM, administration et authentification |
| Django REST Framework | API REST et validation |
| PostgreSQL 18 | Stockage relationnel et contraintes métier |
| Psycopg | Pilote PostgreSQL |
| Simple JWT | Jetons d'accès et de renouvellement |
| django-filter | Filtrage des API |
| django-cors-headers | Autorisation des origines React |
| python-dotenv | Variables d'environnement |
| drf-spectacular | Schéma OpenAPI et Swagger |
| Git | Gestion des versions |

## 2. Structure

```text
backend/
  config/
    settings.py
    urls.py
    auth_views.py
    throttles.py
    migration_settings.py
    production_settings.py
    test_settings.py
    test_runner.py
  formations/
    models.py
    serializers.py
    views.py
    urls.py
    admin.py
    tests.py
    migrations/
  database/
    extensions.sql
    schema.sql
  .env.example
  requirements.txt
  schema.yaml
  manage.py
  README.md
```

Les modèles métier utilisent les tables SQL existantes (`managed=False`). Les migrations Django créent les tables internes, pas les neuf tables métier.

## 3. Installation sur un autre ordinateur

Prérequis : Python 3.14, PostgreSQL 18, Git. Les commandes suivantes ciblent Windows PowerShell. Démarrer PostgreSQL avant de continuer. Adapter le port à l'installation (5433 dans le projet initial).

Depuis le dossier du projet :

```powershell
cd backend
python -m venv venv
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

### 3.1 Reconstruction PostgreSQL

Sur une nouvelle installation uniquement, créer une base vide. Ne pas rejouer le schéma sur une base existante contenant des données.

```powershell
$psql = 'C:\Program Files\PostgreSQL\18\bin\psql.exe'
& $psql -h localhost -p 5433 -U postgres -d postgres -c 'CREATE DATABASE um6p_formations;'
& $psql -h localhost -p 5433 -U postgres -d um6p_formations -v ON_ERROR_STOP=1 -f database/extensions.sql
& $psql -h localhost -p 5433 -U postgres -d um6p_formations -v ON_ERROR_STOP=1 --single-transaction -f database/schema.sql
```

Les scripts reconstruisent le schéma, les relations, index et contraintes, sans données personnelles. L'extension `btree_gist` permet notamment les contraintes de chevauchement des sessions.

### 3.2 Compte PostgreSQL de l'application

Ouvrir psql :

```powershell
& $psql -h localhost -p 5433 -U postgres -d um6p_formations
```

Dans psql, créer le rôle s'il n'existe pas déjà :

```sql
CREATE ROLE um6p_app LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS;
\password um6p_app
GRANT CONNECT ON DATABASE um6p_formations TO um6p_app;
GRANT USAGE ON SCHEMA public TO um6p_app;
\q
```

Choisir un mot de passe personnel. Ne pas le partager ni le placer dans Git.

### 3.3 Variables d'environnement

```powershell
Copy-Item .env.example .env
python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
```

Modifier `.env` localement :

```dotenv
DB_NAME=um6p_formations
DB_USER=um6p_app
DB_PASSWORD=your_app_password
DB_HOST=localhost
DB_PORT=5433
DJANGO_SECRET_KEY=your_secret_key
```

Remplacer les valeurs fictives par le mot de passe du rôle applicatif et la clé générée. Ne jamais publier `.env`. Chaque installation doit avoir ses propres secrets.

### 3.4 Migrations internes et permissions

```powershell
python manage.py migrate --settings=config.migration_settings
```

Saisir le mot de passe PostgreSQL du rôle `postgres` à l'invite. Ensuite, dans psql connecté en tant que `postgres` à `um6p_formations` :

```sql
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO um6p_app;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO um6p_app;
\q
```

Répéter ces GRANT après les migrations qui créent de nouvelles tables ou séquences. Le compte applicatif ne doit pas être propriétaire du schéma ni disposer de privilèges administrateur. Vérifier les privilèges effectifs si le serveur PostgreSQL a une configuration personnalisée.

### 3.5 Administrateur Django et démarrage

```powershell
python manage.py check
python manage.py createsuperuser
python manage.py runserver 127.0.0.1:8000
```

Créer un compte administrateur personnel. Le serveur reste accessible localement uniquement.

## 4. API REST

Base : `http://127.0.0.1:8000/api/`.

Les neuf ressources CRUD acceptent GET et POST sur la collection, GET, PUT, PATCH et DELETE sur `/api/ressource/{id}/`. PATCH permet de modifier uniquement les champs souhaités.

| Ressource | Filtres principaux |
|---|---|
| entreprises/ | type_organisme |
| participants/ | id_entreprise |
| formations/ | recherche et tri |
| formateurs/ | specialite |
| salles/ | capacite |
| sessions/ | id_formation, id_salle, id_formateur, date_session |
| inscriptions/ | id_participant, id_formation, type_inscription |
| invitations/ | id_inscription, statut_envoi |
| pointages/ | id_participant, id_formation, resto, session, entree_cci |

Exemples :

```text
GET /api/participants/?search=Ahmed
GET /api/participants/?id_entreprise=1&ordering=nom_complet
GET /api/sessions/?id_formation=1&date_session=2026-12-01
GET /api/inscriptions/?id_formation=1&type_inscription=prealable
GET /api/pointages/?id_formation=1&resto=true
```

Les champs de recherche et de tri autorisés dépendent du ViewSet. Un tri décroissant utilise le préfixe `-`. Les identifiants ci-dessus sont des exemples.

### Routes complémentaires

| Méthode et route | Fonction |
|---|---|
| GET /api/formations/{id}/participants/ | Tous les participants et leur statut d'inscription |
| GET /api/dashboard/ | Indicateurs, inscriptions, présences, prochaines sessions |
| GET /api/statistiques/ | Statistiques globales |
| GET /api/statistiques/?id_formation=1 | Statistiques d'une formation |
| POST /api/token/ | Connexion |
| POST /api/token/refresh/ | Renouvellement |
| POST /api/token/verify/ | Vérification d'un jeton |
| POST /api/token/logout/ | Révocation du refresh token |

La route participants d'une formation accepte `search` et `statut=inscrit` ou `statut=non_inscrit`. Elle renvoie notamment `id_participant`, `nom_complet`, `email`, `matricule`, `id_entreprise`, `nom_entreprise`, `inscrit`, `statut`, `id_inscription`, `type_inscription`, `date_inscription`.

### Règles métier

- Une inscription et un pointage au maximum par couple participant–formation.
- Types d'inscription : `prealable`, `sur_place`.
- Les sessions doivent avoir une heure de fin supérieure à l'heure de début. Les conflits de salle et de formateur sont bloqués.
- Les pointages contiennent `entree_cci`, `resto`, `session`, `nb_passages_resto`, `nb_presences_salle`.
- Modifier un compteur ajuste le booléen associé. Modifier uniquement le booléen ajuste le compteur (au moins 1 si vrai, 0 si faux). Une paire explicitement incohérente est refusée.
- Les contraintes SQL complètent les validations API.

## 5. Guide d'intégration React

Origines CORS locales autorisées : `http://localhost:5173` et `http://127.0.0.1:5173`.

Dans le frontend Vite, configurer `.env.local` :

```dotenv
VITE_API_URL=http://127.0.0.1:8000/api/
```

Cette URL est publique, contrairement aux secrets Django ou PostgreSQL, qui ne doivent jamais être placés dans React.

### 5.1 Authentification JWT

Envoyer `POST /api/token/` avec un JSON contenant `username` et `password`. Utiliser un compte Django `is_staff=True` pour les API métier. La réponse contient `access` et `refresh`.

Pour chaque requête protégée : `Authorization: Bearer ACCESS_TOKEN`.

- Access token : 15 minutes.
- Refresh token : 24 heures à l'émission.
- Rotation du refresh token activée : conserver le nouveau refresh retourné et abandonner l'ancien.
- Déconnexion : POST `/api/token/logout/` avec `{"refresh":"REFRESH_TOKEN"}` puis effacer les jetons côté client. L'access token déjà émis reste valable jusqu'à son expiration.
- Limites locales par IP : connexion 5/minute, renouvellement et déconnexion partageant 20/minute, vérification 30/minute.

### 5.2 Exemple minimal de client JavaScript

Cet exemple conserve les jetons en mémoire, perdus au rechargement de page. Il illustre une stratégie simple sans stockage persistant. Pour une production réelle, revoir la stratégie de session et de stockage. Le renouvellement est mutualisé pour éviter les rotations concurrentes.

```javascript
const BASE = import.meta.env.VITE_API_URL;
let tokens = null;
let refreshing = null;

async function post(path, body) {
  const r = await fetch(BASE + path, {
    method: 'POST',
    headers: {'Content-Type': 'application/json'},
    body: JSON.stringify(body)
  });
  if (!r.ok) throw new Error(`HTTP ${r.status}: ${await r.text()}`);
  return r.status === 204 ? null : r.json();
}

export async function login(username, password) {
  tokens = await post('token/', {username, password});
}

async function refresh() {
  if (!refreshing) {
    refreshing = post('token/refresh/', {refresh: tokens.refresh})
      .then(data => { tokens = data; })
      .catch(err => { tokens = null; throw err; })
      .finally(() => { refreshing = null; });
  }
  await refreshing;
}

export async function api(path, options = {}) {
  if (!tokens) throw new Error('Connexion requise');
  const oldAccess = tokens.access;
  const send = () => fetch(BASE + path, {
    ...options,
    headers: {
      'Content-Type': 'application/json',
      ...options.headers,
      Authorization: `Bearer ${tokens.access}`
    }
  });
  let r = await send();
  if (r.status === 401 && tokens) {
    if (tokens.access === oldAccess) await refresh();
    r = await send();
  }
  if (!r.ok) throw new Error(`HTTP ${r.status}: ${await r.text()}`);
  return r.status === 204 ? null : r.json();
}

export async function logout() {
  try {
    if (refreshing) await refreshing;
    if (tokens) await post('token/logout/', {refresh: tokens.refresh});
  } finally {
    tokens = null;
  }
}
```

Exemple d'utilisation : `await api('participants/?search=Ahmed')`. Pour une création, passer `{method: 'POST', body: JSON.stringify(donnees)}`. Ce client illustratif n'a pas été exécuté avec le frontend réel ; l'interface doit gérer les erreurs, les états de chargement et empêcher les connexions/déconnexions concurrentes.

### 5.3 Correspondance des pages

| Page | API |
|---|---|
| Connexion | token/ |
| Dashboard | dashboard/ |
| Modules | formations/ |
| Planification | sessions/, salles/, formateurs/, formations/ |
| Participants | participants/, entreprises/ |
| Formateurs | formateurs/ |
| Inscriptions | formations/{id}/participants/, inscriptions/, invitations/ |
| Présences | inscriptions/, pointages/ |
| Statistiques | statistiques/ |
| Paramètres | Administration Django ; interface React avancée non intégrée |
| Agents IA | Hors périmètre |

### 5.4 Inscriptions et présences

Pour inscrire manuellement un participant :

```json
{"id_participant": 1, "id_formation": 1, "type_inscription": "sur_place"}
```

Envoyer ce JSON à `POST /api/inscriptions/`. Les identifiants sont fictifs ; utiliser les valeurs de la base.

Pour afficher les présences d'une formation, récupérer ses inscriptions et ses pointages, puis les associer par `id_participant` et `id_formation`. Un inscrit sans pointage apparaît avec trois booléens faux et deux compteurs à zéro. Conserver également les pointages de non-inscrits si l'interface doit les présenter, en distinguant leur statut.

Si le pointage existe, utiliser `PATCH /api/pointages/{id_pointage}/`, par exemple `{"nb_passages_resto": 2}`. Sinon, créer le pointage par POST avec les identifiants et les valeurs nécessaires. Le champ `session` représente la présence en salle, pas l'identifiant d'une session.

### 5.5 Dashboard et statistiques

Dashboard : `indicateurs`, `types_inscription`, `presences`, `inscriptions_par_formation`, `prochaines_sessions`, `dernieres_inscriptions`.

Statistiques : `id_formation`, `indicateurs`, `compteurs`, `statistiques_formations`, `repartition_entreprises`.

Les taux sont calculés par inscription participant–formation, non par session. Les compteurs globaux peuvent inclure des non-inscrits. Les formations futures sont incluses. Le taux vaut zéro sans inscription. Le dashboard limite les listes de prochaines sessions et dernières inscriptions à cinq éléments chacune. Son indicateur `sessions_a_venir` compte les jours futurs, tandis que la liste des prochaines sessions inclut aussi les sessions restantes du jour.

### 5.6 Codes HTTP

| Code | Signification |
|---|---|
| 200 / 201 / 204 | Succès / création / succès sans contenu |
| 400 | Validation ou contrainte métier |
| 401 | Authentification invalide ou expirée |
| 403 | Permissions insuffisantes |
| 404 | Ressource absente |
| 429 | Limite de requêtes atteinte |

## 6. Documentation interactive

Se connecter à `http://127.0.0.1:8000/admin/` avec le compte administrateur, puis ouvrir :

- Swagger : `http://127.0.0.1:8000/api/docs/`
- ReDoc : `http://127.0.0.1:8000/api/redoc/`
- OpenAPI : `http://127.0.0.1:8000/api/schema/`

Utiliser un access token pour les appels API protégés. Régénérer le schéma :

```powershell
python manage.py spectacular --file schema.yaml --validate
```

Les réponses personnalisées ne sont pas encore exhaustivement décrites dans OpenAPI.

## 7. Tests automatisés

74 tests : 3 base de données, 6 authentification/permissions, 9 CRUD participants, 9 inscriptions, 9 planification, 14 pointages, 5 dashboard, 12 statistiques, 7 sécurité JWT.

```powershell
python manage.py test formations --settings=config.test_settings --verbosity=2
```

Saisir le mot de passe PostgreSQL administrateur. PostgreSQL doit fonctionner, mais Django runserver n'est pas nécessaire. Le runner crée `test_um6p_formations`, applique les migrations, vérifie le nom de la base, installe le schéma métier, exécute les tests et supprime la base temporaire. La base métier principale n'est pas utilisée pour les opérations de test.

Le chemin psql du runner est actuellement spécifique à PostgreSQL 18 sous Windows. Adapter ce chemin si nécessaire. Ne pas utiliser `--keepdb` ni la parallélisation. La saisie interactive du mot de passe nécessite un terminal.

## 8. Sécurité et limites de livraison

Mesures locales : JWT, permissions staff, hachage des mots de passe, rotation et liste noire des refresh tokens, limitation des requêtes d'authentification, rôle PostgreSQL applicatif limité, secrets hors Git, CORS et écoute locale.

`config/production_settings.py` constitue une préparation à une future mise en production, pas un déploiement validé. HTTPS, serveur de production, configuration des hôtes, stockage des jetons, protection du login Django admin, cache partagé pour les limites de débit et audit de sécurité restent à traiter avant exposition réseau.

Hors livraison : agents IA, applications mobiles, envoi effectif des invitations, génération automatique des QR, import Excel dédié, interface avancée de gestion des rôles. L'export peut être implémenté côté React. Les tests ne couvrent pas exhaustivement tous les CRUD, la concurrence ou l'intégration frontend. La conformité aux maquettes et les échanges réels React–Django restent à valider avec le collègue frontend.

## 9. Partage du projet

Partager les fichiers suivis par Git, notamment `requirements.txt`, `.env.example`, `database/`, `schema.yaml` et le code. Ne jamais partager `.env`, `venv`, les mots de passe ni une copie de la base contenant des données personnelles. Le destinataire reconstruit sa base locale et crée ses propres comptes.
