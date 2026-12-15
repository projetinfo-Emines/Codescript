"""Tests de la passerelle Vision. Aucun pointage ni inscription modifie."""
from django.test import SimpleTestCase, override_settings
from rest_framework.test import APIRequestFactory

from . import views
from .vision_bridge import VisionPayloadError, build_vision_cases


CANDIDATES = [
    {'id_participant': 7, 'nom_complet': 'Salma Benali', 'matricule': 'DEM-007'},
    {'id_participant': 8, 'nom_complet': 'Salma Benani', 'matricule': 'DEM-008'},
    {'id_participant': 9, 'nom_complet': 'Karim Salah', 'matricule': 'DEM-009'},
]
BASE = {
    'scan_id': 'scan_20261215_test', 'id_formation': 1,
    'target_field': 'session',
    'recognized': [{
        'id_participant': 7, 'extracted_text': 'Salma Benali',
        'uncertain': True, 'match_score': 84, 'is_signed': True,
    }],
    'unmatched': [],
}


class VisionBridgeTests(SimpleTestCase):
    def test_souleve_une_demande_identite(self):
        cases = build_vision_cases(BASE, CANDIDATES, 'Formation de test')
        self.assertEqual(len(cases), 1)
        case = cases[0]
        self.assertEqual(case['agent'], 'vision')
        self.assertEqual(case['action_code'], 'confirmer_identite')
        self.assertEqual(case['context']['candidates'][0]['id_participant'], 7)
        self.assertTrue(case['context']['validation_humaine_requise'])
        self.assertTrue(case['context']['pointage_non_effectue'])

    def test_ligne_fiable_ne_declenche_pas_alerte(self):
        payload = {**BASE, 'recognized': [{**BASE['recognized'][0], 'uncertain': False}]}
        self.assertEqual(build_vision_cases(payload, CANDIDATES, 'Formation'), [])

    def test_unmatched_propose_alternatives(self):
        payload = {**BASE, 'recognized': [], 'unmatched': [{
            'extracted_text': 'Salma Benani', 'is_signed': True,
            'best_candidate_id': 8, 'match_score': 72,
        }]}
        cases = build_vision_cases(payload, CANDIDATES, 'Formation')
        self.assertEqual(len(cases), 1)
        self.assertEqual(cases[0]['context']['candidates'][0]['id_participant'], 8)
        self.assertEqual(cases[0]['action_code'], 'confirmer_identite')

    def test_inconnu_ne_permet_pas_selection_fausse(self):
        payload = {**BASE, 'recognized': [], 'unmatched': [{
            'extracted_text': 'Zxyz Qqqq', 'match_score': 0,
        }]}
        case = build_vision_cases(payload, CANDIDATES, 'Formation')[0]
        self.assertEqual(case['action_code'], 'examiner_demande')
        self.assertEqual(case['context']['candidates'], [])

    def test_prevenir_doublons_par_scan_id(self):
        first = build_vision_cases(BASE, CANDIDATES, 'Formation')[0]['external_id']
        second = build_vision_cases(BASE, CANDIDATES, 'Formation')[0]['external_id']
        self.assertEqual(first, second)

    def test_rejet_champs_invalides(self):
        for invalid in (
            {**BASE, 'scan_id': '../path'},
            {**BASE, 'target_field': 'entree_cci'},
            {**BASE, 'recognized': 'not-a-list'},
            {**BASE, 'id_formation': 0},
        ):
            with self.subTest(invalid=invalid):
                with self.assertRaises(VisionPayloadError):
                    build_vision_cases(invalid, CANDIDATES, 'Formation')

    @override_settings(AGENT_INBOX_API_KEY='test-secret')
    def test_endpoint_rejette_cle_absente(self):
        request = APIRequestFactory().post('/api/agent-inbox/vision/scan/', BASE,
                                           format='json')
        result = views.ingest_vision_scan(request)
        self.assertEqual(result.status_code, 403)

    @override_settings(AGENT_INBOX_API_KEY='test-secret')
    def test_endpoint_rejette_id_formation_invalide_avant_acces_db(self):
        request = APIRequestFactory().post(
            '/api/agent-inbox/vision/scan/', {**BASE, 'id_formation': 'abc'},
            format='json', HTTP_X_UM6P_AGENT_KEY='test-secret')
        result = views.ingest_vision_scan(request)
        self.assertEqual(result.status_code, 400)
