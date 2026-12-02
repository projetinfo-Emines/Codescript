# Correctif 6.1
À extraire dans frontend, après le bloc 6. Aucun changement de Django, SQL ou dépendances.
- Menu : bouton dans la barre supérieure, masque/rétablit le menu ; bouton Fermer sur petit écran.
- Modules : création avec zéro, une ou plusieurs sessions. Durée planifiée calculée. Les salles et formateurs doivent exister. Les POST sont successifs : en cas de refus, les écritures réussies restent enregistrées, les sessions réussies sont verrouillées, corriger puis réessayer les restantes. Si la réponse réseau est incertaine, vérifier le planning avant de recommencer.
- Excel statistiques : périmètre et horodatage sur chaque feuille, synthèse, libellés français, compteurs globaux et par formation. Les compteurs par formation sont calculés depuis les pointages ; les totaux globaux viennent de l'API statistiques. Les données ne constituent pas un instantané transactionnel commun si un autre utilisateur les modifie pendant le chargement.
- Aucun champ de durée prévue ajouté, aucune connexion aux agents.
Tests locaux : npm.cmd run lint ; npm.cmd run build ; npm.cmd run dev -- --host 127.0.0.1. Vérifier le menu, créer une formation de test avec deux sessions, vérifier durée et planning, tester un conflit et une reprise, exporter statistiques globales et filtrées. Syntaxe JSX contrôlée avec TypeScript ; compilation Vite et tests réels non exécutés ici.
