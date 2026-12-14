"""Tests unitaires de l'orchestrateur LLM ; aucune connexion PostgreSQL requise."""
from unittest.mock import patch

from django.test import SimpleTestCase

from .llm_tools import _intent, analyze_with_tools


class AgentOutilsTests(SimpleTestCase):
    @patch('agent_inbox.llm_tools._chat_json')
    def test_rejette_criteres_inventes_par_llm(self, fake_chat):
        fake_chat.return_value = {
            'participant_email': 'autre.personne@example.test',
            'participant_nom': 'Quelquun Dautre',
            'participant_matricule': 'FAUX-9999',
            'formation': 'Cybersécurité', 'category': 'reclamation',
        }
        criteria = _intent('Formation Python', 'Bonjour, formation Python',
                           'participant@example.test')
        self.assertEqual(criteria['email'], 'participant@example.test')
        self.assertEqual(criteria['nom'], '')
        self.assertEqual(criteria['matricule'], '')
        self.assertEqual(criteria['formation'], '')

    @patch('agent_inbox.llm_tools._chat_json')
    @patch('agent_inbox.llm_tools.rechercher_participant')
    @patch('agent_inbox.llm_tools.verifier_inscription')
    @patch('agent_inbox.llm_tools.verifier_invitation')
    def test_une_identite_declenche_les_trois_outils(self, invitations, inscriptions,
                                                     recherche, chat):
        chat.side_effect = [
            {'participant_email': '', 'participant_nom': '',
             'participant_matricule': '', 'formation': 'Python',
             'category': 'reclamation'},
            {'analysis': 'Un participant correspond.',
             'proposed_action': 'Vérifier l’identité avant tout renvoi.'},
        ]
        recherche.return_value = {'resultats': [
            {'id_participant': 7, 'nom_complet': 'Nassim',
             'email': 'nassim@example.test', 'matricule': 'DEMO-007'}],
            'ambigu': False, 'identite_verifiee': False}
        inscriptions.return_value = {'inscriptions': [
            {'id_inscription': 4, 'nom_formation': 'Analyse de données avec Python'}]}
        invitations.return_value = {'invitations': [
            {'statut_envoi': 'a_envoyer'}]}
        result = analyze_with_tools(sender='nassim@example.test',
                                    subject='Formation Python',
                                    body='Je ne retrouve pas mon invitation Python.')
        self.assertEqual(result[0], 'reclamation')
        inscriptions.assert_called_once_with(id_participant=7, formation='Python')
        invitations.assert_called_once_with(id_inscription=4)
        self.assertTrue(result[3]['outil_lecture_seule'])
        self.assertIn('Vérification PostgreSQL', result[1])

    @patch('agent_inbox.llm_tools._chat_json')
    @patch('agent_inbox.llm_tools.rechercher_participant')
    @patch('agent_inbox.llm_tools.verifier_inscription')
    @patch('agent_inbox.llm_tools.verifier_invitation')
    def test_absence_de_participant_ne_declenche_aucun_autre_outil(self, invitations,
                                                                    inscriptions, recherche, chat):
        chat.side_effect = [
            {'participant_email': '', 'participant_nom': '',
             'participant_matricule': '', 'formation': '',
             'category': 'autre'},
            {'analysis': 'Identité absente.',
             'proposed_action': 'Demander une identification.'},
        ]
        recherche.return_value = {'resultats': [], 'ambigu': True}
        result = analyze_with_tools(sender='inconnu@example.test',
                                    subject='Question', body='Bonjour')
        inscriptions.assert_not_called()
        invitations.assert_not_called()
        self.assertIn('aucun participant', result[1])
