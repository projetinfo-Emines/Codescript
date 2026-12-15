"""Tests de securite pour le recuperateur de decisions serveur a serveur."""
from unittest.mock import patch, Mock
from django.test import SimpleTestCase, override_settings
from rest_framework.test import APIRequestFactory
from . import views


class VisionDecisionAPITests(SimpleTestCase):
    @override_settings(AGENT_INBOX_API_KEY='secret-test')
    def test_pas_de_cle_refuse(self):
        request = APIRequestFactory().post('/api/agent-inbox/vision/decisions/', {
            'scan_id': 'scan_12345678', 'id_formation': 1, 'target_field': 'session'}, format='json')
        res = views.vision_decisions(request)
        self.assertEqual(res.status_code, 403)

    @override_settings(AGENT_INBOX_API_KEY='secret-test')
    def test_decision_validee_et_decision_en_attente(self):
        approved = Mock(pk=5, status='en_attente_execution', decision='approuver', selected_identity_id=17,
                        context={'source_type': 'recognized', 'row_index': 0, 'detected_name': 'Amina', 'is_signed': True})
        pending = Mock(pk=6, status='nouveau', decision='', selected_identity_id=None,
                       context={'source_type': 'unmatched', 'row_index': 0, 'detected_name': 'Inconnu', 'is_signed': True})
        with patch.object(views, '_vision_messages', return_value=[approved, pending]):
            request = APIRequestFactory().post('/api/agent-inbox/vision/decisions/', {
                'scan_id': 'scan_12345678', 'id_formation': 1, 'target_field': 'session'},
                format='json', HTTP_X_UM6P_AGENT_KEY='secret-test')
            res = views.vision_decisions(request)
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.data['waiting'], 1)
        self.assertEqual(res.data['decisions'][0]['selected_identity_id'], 17)
        self.assertIsNone(res.data['decisions'][1]['selected_identity_id'])

    @override_settings(AGENT_INBOX_API_KEY='secret-test')
    def test_scan_invalide_refuse(self):
        request = APIRequestFactory().post('/api/agent-inbox/vision/decisions/', {
            'scan_id': '../invalid', 'id_formation': 1, 'target_field': 'session'},
            format='json', HTTP_X_UM6P_AGENT_KEY='secret-test')
        self.assertEqual(views.vision_decisions(request).status_code, 400)
