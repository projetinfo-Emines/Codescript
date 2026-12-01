# Bloc 2 — Catalogues
Extraire le contenu dans frontend/ après le bloc 1 et sa correction navigation.js. Seul src/App.jsx est remplacé ; les autres fichiers sont nouveaux. Ne pas supprimer node_modules ni les fichiers de configuration. Aucune modification backend.

Pages : Modules (CRUD, durée et nombre de sessions), Participants (CRUD, filtre organisme, inscriptions, gestion organismes), Formateurs (CRUD, heures et détail sessions). Export CSV des lignes filtrées. Import CSV désactivé : pas d'API dédiée. Les modules sont créés seuls ; les sessions seront gérées dans le bloc Planification. Les listes sont chargées entièrement conformément aux API non paginées actuelles.

Tester npm.cmd run lint puis npm.cmd run build puis npm.cmd run dev -- --host 127.0.0.1. Garder Django et PostgreSQL actifs. Créer une fiche de test dans chaque catalogue, modifier, rechercher, supprimer uniquement ces fiches de test. Vérifier les erreurs de doublons et de contraintes. Ne pas supprimer les données réelles. Vérifier les exports et les sessions du formateur.

Les fichiers ont été comparés aux serializers et modèles du dépôt fourni ; compilation et tests navigateur à effectuer sur Windows.
