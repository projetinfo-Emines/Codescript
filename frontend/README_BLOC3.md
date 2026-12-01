# Bloc 3 — Planification et inscriptions

Extraire le contenu de ce ZIP dans `UM6P_WEB/frontend`, après les blocs 1 et 2 et la correction de navigation.js. Remplacer src/App.jsx. Aucun changement de dépendance, de backend ou de configuration.

## Planification
Calendrier semaine/mois, navigation, filtres module/salle, export CSV de la période filtrée. Cliquer sur une session pour modifier ou supprimer. Gestion CRUD des salles, création d'une formation simple. Une session est rattachée à une formation existante. Django et PostgreSQL bloquent les conflits de salle/formateur et les horaires invalides. Le calendrier classe les sessions selon leur heure de début (matin/ après-midi), sans représentation proportionnelle de la durée.

## Inscriptions
Sélection d'une formation, liste complète via GET formations/{id}/participants/, recherche, filtres statut/type. Création via POST inscriptions/ avec type prealable ou sur_place ; date par défaut côté Django. Désinscription via DELETE inscriptions/{id}/. Aucun pointage ni invitation n'est supprimé automatiquement par le frontend. Une invitation liée peut empêcher la suppression selon les contraintes SQL. Statuts d'invitation lus depuis GET invitations/, aucun appel à un agent, aucun envoi ni génération QR. Pas de création simultanée de plusieurs sessions ou participants.

## Tests locaux
npm.cmd run lint
npm.cmd run build
npm.cmd run dev -- --host 127.0.0.1

Django et PostgreSQL actifs. Créer une session fictive à une date libre, la modifier, essayer un chevauchement dans la même salle ou avec le même formateur, vérifier que Django refuse. Supprimer uniquement la session de test. Sélectionner une formation, inscrire un participant non inscrit (créé pour le test si besoin), vérifier le statut et le type après F5, désinscrire cette inscription de test. Vérifier vues mois/semaine et filtres. Tester gestion des salles sur une nouvelle salle sans session associée.

Vérification effectuée : parsing JSX via TypeScript, correspondance avec serializers.py, views.py, models.py et maquettes du ZIP Codescript-main. Compilation Vite, ESLint et exécution réelle à vérifier localement.
