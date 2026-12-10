# UM6P — Frontend administrateur, bloc 1
Extraire le contenu de ce ZIP dans le dossier frontend Vite existant (accepter le remplacement de index.html, src/App.jsx et src/main.jsx). Conserver package.json, package-lock.json, eslint.config.js, vite.config.js, node_modules et .gitignore existants. Aucun fichier backend à modifier.

## Lancement local
- PostgreSQL : instance existante sur 5433.
- Backend : dans backend, activer venv puis `python manage.py runserver 127.0.0.1:8000`.
- Frontend : `npm.cmd run lint`, `npm.cmd run build`, `npm.cmd run dev -- --host 127.0.0.1`.
- Ouvrir http://127.0.0.1:5173 puis utiliser le compte administrateur Django existant.
- L'URL API par défaut convient. Si nécessaire, copier .env.example en .env.local (aucun secret dans les variables VITE).

## Périmètre
Connexion JWT, renouvellement sérialisé des tokens rotatifs, stockage sessionStorage (effacé à la fermeture de l'onglet, pas une protection contre XSS), déconnexion avec tentative de révocation, routes protégées côté interface, layout et dashboard. Django contrôle réellement les autorisations. Les autres pages sont explicitement en attente. Pas d'agent, de système d'invitations ou d'application mobile. Les données du dashboard proviennent de dashboard/ et statistiques/; les taux excluent les non-inscrits, les compteurs de passages incluent tous les pointages. Répartition des sessions selon les dates, pas un statut métier inventé. Les liens vers pages futures ne déclenchent pas encore leurs actions.

## Vérifications locales à réaliser
Connexion incorrecte, connexion administrateur, chargement réel dashboard, actualisation navigateur, expiration access token et rotation refresh, déconnexion, accès direct /dashboard après logout, Django arrêté, build et lint. Ne pas utiliser de compte de production. Le prototype visuel est repris mais la fidélité visuelle et le comportement JWT réel restent à vérifier sur Windows.
