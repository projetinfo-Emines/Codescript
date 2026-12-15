"""Tests ciblés pour la relecture des faux positifs OCR côté Django."""
from unittest.mock import Mock, patch
from django.test import SimpleTestCase, override_settings
from rest_framework.test import APIRequestFactory
from . import views


class RelectureOcrTests(SimpleTestCase):
    @override_settings(AGENT_INBOX_API_KEY='secret-test')
    def test_decision_ignorer_ne_retourne_pas_une_identite(self):
        ignored = Mock(pk=18, status='resolu', decision='ignorer', selected_identity_id=None,
                       context={'source_type': 'unmatched', 'row_index': 2,
                                'detected_name': 'Benoui', 'is_signed': False})
        with patch.object(views, '_vision_messages', return_value=[ignored]):
            req = APIRequestFactory().post('/api/agent-inbox/vision/decisions/',
                {'scan_id': 'scan_12345678', 'id_formation': 1, 'target_field': 'session'},
                format='json', HTTP_X_UM6P_AGENT_KEY='secret-test')
            result = views.vision_decisions(req)
        self.assertEqual(result.status_code, 200)
        self.assertEqual(result.data['waiting'], 0)
        self.assertTrue(result.data['decisions'][0]['ignored'])
        self.assertIsNone(result.data['decisions'][0]['selected_identity_id'])

    def test_recherche_identite_refusee_sans_admin(self):
        req = APIRequestFactory().get('/api/agent-inbox/vision/participants/?q=Lina')
        result = views.vision_participants(req)
        self.assertIn(result.status_code, (401, 403))
