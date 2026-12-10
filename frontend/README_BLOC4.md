# Bloc 4 — Présences et statistiques
Extraire dans frontend/ (remplacer src/App.jsx). Aucun changement backend ni dépendance supplémentaire. Les blocs 1 à 3 doivent être installés. Lancer npm.cmd run lint puis npm.cmd run build puis npm.cmd run dev -- --host 127.0.0.1.

Présences : jointure inscriptions/pointages par participant et formation, inclut les inscrits sans pointage et les non-inscrits déjà pointés. La correction manuelle envoie les compteurs et le booléen CCI à Django, qui recalcule les deux autres booléens. POST si absent, PATCH sinon. Export des lignes filtrées. Pas de pointages journaliers. Les compteurs sont cumulatifs, ne pas corriger simultanément depuis plusieurs clients.

Statistiques : taux et compteurs retournés par statistiques/ ; filtre id_formation. Remplissage calculé à partir des capacités minimales des salles planifiées ; formations sans salle exclues de ce ratio. Invitations en lecture seule : envoyée prioritaire, puis échec, puis à envoyer ou sans invitation, une catégorie par inscription. Aucun agent connecté. Export CSV des taux par formation. Les indicateurs IA restent indisponibles. Les données ne sont pas des instantanés transactionnels entre les différentes requêtes.

Tester avec des inscriptions de test : modifier les compteurs, vérifier la persistance, décocher puis vérifier zéro, inscrire un participant sans pointage puis enregistrer sa première présence. Vérifier les statistiques et le filtre formation. Ne pas modifier les données originales sans noter les valeurs à rétablir.
