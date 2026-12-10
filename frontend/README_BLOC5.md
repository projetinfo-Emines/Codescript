# Bloc 5 — Agents IA et paramètres
Extraire dans frontend, remplacer src/App.jsx. Aucun paquet supplémentaire.
Les deux pages sont des simulations clairement identifiées. Les données fictives sont stockées dans sessionStorage (onglet courant), aucune API métier, aucun e-mail, aucun agent, aucun changement de permissions Django. Le compte connecté est lu depuis l'état d'authentification existant. Ne pas saisir de données personnelles réelles ni de mots de passe.
Tests : npm.cmd run lint ; npm.cmd run build ; npm.cmd run dev -- --host 127.0.0.1
Tester création de réclamation, instruction simulée, validation/résolution, archivage/restauration, création/modification/suppression d'un utilisateur fictif, permissions illustratives et rechargement. Vérifier les pages existantes.
