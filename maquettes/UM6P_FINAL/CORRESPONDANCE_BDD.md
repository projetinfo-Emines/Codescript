# Correspondance avec le MCD du 16 novembre 2026

La maquette utilise un état local commun dans `js/app.js`. Pour React/Django, remplacer cet état par les réponses d'une API qui accède aux neuf tables PostgreSQL déjà créées. Les clés textuelles de démonstration sont à remplacer par les clés `INTEGER IDENTITY` de PostgreSQL. Une chaîne vide dans un champ SQL nullable doit être convertie en `null`. Les noms en colonnes ci-dessous sont les noms PostgreSQL, non les libellés d'écran.

| Table SQL | Données de démonstration | Correspondance |
|---|---|---|
| entreprises | DB.entreprises | id → id_entreprise, nom, type_organisme |
| participants | DB.participants | id → id_participant, nom → nom_complet, email, matricule, entrepriseId → id_entreprise. org est un libellé d'affichage. |
| formations | DB.modules | id → id_formation, nom → nom_formation, desc → description |
| formateurs | DB.formateurs | id → id_formateur, nom → nom_complet, email, specialite |
| salles | DB.salles | id → id_salle, nom_salle, capacite |
| sessions | DB.sessions | id → id_session, module → id_formation, teacherId → id_formateur, roomId → id_salle, date → date_session, debut → heure_debut, fin → heure_fin. Les noms sont dérivés des références. |
| inscriptions | DB.inscriptions | id → id_inscription, pid → id_participant, mid → id_formation, date → date_inscription, type → type_inscription, token_qr. Le statut Inscrite est dérivé de l'existence de la ligne. |
| invitations | DB.invitations | id → id_invitation, id_inscription, date_envoi, statut_envoi, tentatives, erreur_envoi |
| pointages | DB.pointages | id → id_pointage, pid → id_participant, mid → id_formation, resto, session, entree_cci, nb_passages_resto, nb_presences_salle |

## Règles à reprendre côté serveur

- Unicité de l'inscription et du pointage par couple participant/formation.
- Unicité des adresses e-mail non nulles, matricules non nuls, noms d'entreprise et de salle. La maquette utilise une comparaison insensible à la casse ; la base actuelle utilise UNIQUE standard, donc la normalisation doit être reprise par Django si souhaitée.
- La capacité est une propriété de la salle. La maquette ne bloque pas les inscriptions sur la seule base d'un taux de remplissage.
- Les intervalles horaires sont semi-ouverts `[début, fin[` : pas de chevauchement pour une même salle ou un même formateur. Début strictement inférieur à fin. PostgreSQL reste l'autorité finale.
- Les indicateurs resto/session doivent être cohérents avec leurs compteurs. CCI est un booléen sans compteur. Aucun historique de scan ni de session individuelle dans pointages.
- Les invitations ont leur propre statut, indépendant de l'existence de l'inscription. La maquette représente un suivi d'invitation par inscription ; la base permet plusieurs lignes.
- Les données de boîte IA, comptes, permissions et activité sont hors des neuf tables : uniquement locales et fictives. La future implémentation devra définir leur stockage et leur authentification séparément, sans connecter les agents dans le périmètre actuel.
- Les tokens d'invitations de la maquette ne sont pas utilisables pour un accès réel ; le backend devra gérer leur génération et leur vérification.

La maquette ne constitue pas une migration SQL ni une API. Les contraintes de PostgreSQL, notamment les clés étrangères et exclusions GiST, sont à conserver lors de l'intégration.
