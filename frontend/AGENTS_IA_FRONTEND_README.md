# Page Agents IA — livraison frontend uniquement

Cette livraison remplace la page `src/pages/Agents.jsx` de **Codescript**, branche `frontend`, par la nouvelle maquette de supervision. Elle ne modifie **pas** les neuf tables métier PostgreSQL et ne crée **aucune table** supplémentaire.

## Fonctionnement demandé

1. L'agent **dépose** un message dans la table de messagerie à créer ultérieurement : expéditeur, objet, contenu, analyse, action proposée et métadonnées.
2. Django **lit** ces messages et les retourne à React. La page affiche les cartes « Agent IA de lecture » et « Agent IA Vision », la confirmation d'identité et la boîte de réception.
3. L'administrateur **approuve**, **modifie**, **refuse** ou **reporte** l'action proposée. Django enregistre sa décision dans la même messagerie.
4. L'agent **récupère** dans la table les instructions validées, exécute uniquement les actions autorisées et **écrit** le résultat dans la table.
5. La page affiche « Résolu » seulement après confirmation de l'exécution réelle. Une approbation seule signifie « À exécuter ».

**React ne doit jamais accéder directement à PostgreSQL ni posséder les secrets utilisés par les agents.** Les accès à la table seront contrôlés par les API Django, avec authentification adaptée aux administrateurs et aux processus agents.

## À ce stade : interface prête, table à faire plus tard

Pour respecter la décision de ne pas encore créer la table, la page utilise un adaptateur : `src/api/agentInbox.js`.

Le paramètre `VITE_AGENT_INBOX_SOURCE` définit son mode :

- `local` (défaut) : scénarios fictifs stockés dans le navigateur ; permettent de tester la décision, l'archivage, le filtre, le détail et la confirmation d'identité. **Aucun agent n'en est informé et aucun e-mail n'est envoyé.**
- `api` (à activer **uniquement quand le backend existera**) : interroge les endpoints Django `api/agent-inbox/`. À ce stade, ces endpoints **ne sont pas ajoutés** par cette livraison.

Une discrète indication dans l'écran signale que la prévisualisation est locale. Les cartes ne prétendent pas que les agents sont connectés.

### Mise en route de l'application existante

La page se trouve dans le frontend React **existant**. Il faut conserver le backend Django actuel pour l'authentification des administrateurs et les autres rubriques.

Dans `backend` : démarrez normalement votre Django et votre base existante. Dans `frontend` :

```powershell
npm install
npm run dev
```

Puis ouvrez `http://localhost:5173/agents` après connexion. L'exécution nécessite Node et npm. Si Vite propose un autre port, utilisez l'URL affichée dans le terminal.

### API envisagée pour plus tard (simple contrat, PAS une migration)

- `GET /api/agent-inbox/messages/` : liste des messages, analyses, propositions, historique et statut.
- `GET /api/agent-inbox/health/` : disponibilité constatée des agents et nombre de messages en attente.
- `POST /api/agent-inbox/messages/{id}/decision/` : enregistre `decision`, `instruction`, et si nécessaire `selected_identity_id`.
- `POST /api/agent-inbox/messages/{id}/start/` : prise en charge administrative.
- `POST /api/agent-inbox/messages/{id}/archive/` et `restore/` : archivage et restauration.
- Une interface sécurisée **côté agent** permettra de déposer les messages, récupérer les actions validées et publier leur résultat. Le protocole précis sera défini au moment de la conception de la table.

Les champs de message attendus dans React sont : `id`, `agent`, `agent_label`, `sender`, `subject`, `body`, `category`, `status`, `analysis`, `proposed_action`, `action_code`, `context` (dont `candidates` en cas d'identité ambiguë), `admin_instruction`, `selected_identity_id`, `result_summary`, `created_at` et `events`.

## Fichiers modifiés ou ajoutés

- `src/pages/Agents.jsx` — nouvelle page + fenêtre de décision en 4 parties.
- `src/pages/agents.css` — style de la nouvelle interface.
- `src/api/agentInbox.js` — adaptateur « local maintenant, base/API plus tard ».
- `src/App.jsx` — route `/agents` reliée à la nouvelle page.
- `src/layouts/AdminLayout.jsx` — nombre de messages en attente dans le menu.
- `src/pages/Administration.jsx` — retire uniquement l'ancienne messagerie fictive en doublon, garde la page Paramètres.

## Limites

Ce lot est une modification du **frontend**, pas une intégration opérationnelle des agents IA Qwen/OCR. Le code backend d'agent-inbox et les migrations ne font volontairement **pas** partie de ce dossier. Le reste du backend Django, les API de formations et le schéma de la base existante sont inchangés.
