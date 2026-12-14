"""Tests de validation des créneaux et blocage des fichiers anciens ou incomplets."""
from types import SimpleNamespace
from unittest.mock import patch
from django.test import SimpleTestCase
from .workflow_import import normalized_date, normalized_hours, get_approved_rows, PlanInvalide


class InvitationsTests(SimpleTestCase):
    def test_dates_et_creneaux(self):
        self.assertEqual(normalized_date('20/12/2026').isoformat(), '2026-12-20')
        self.assertEqual(normalized_date('2026-12-20T00:00:00').isoformat(), '2026-12-20')
        self.assertEqual(normalized_hours('09:00–12:00'), ('09:00','12:00'))
        with self.assertRaises(PlanInvalide):
            normalized_hours('13:00-09:00')

    def test_ancien_excel_n_est_pas_importable(self):
        m = SimpleNamespace(agent='lecture', action_code='preparer_invitations_excel',
            context={'documents_excel':[{'statut':'pret_pour_verification',
                'erreurs': [], 'lignes_examinees':3, 'apercu':[{'nom':'Exemple'}]}]})
        with self.assertRaisesRegex(PlanInvalide, 'incomplet'):
            get_approved_rows(m, 1)

    def test_action_non_autorisee_refusee(self):
        m = SimpleNamespace(agent='lecture', action_code='verifier_document', context={})
        with self.assertRaises(PlanInvalide):
            get_approved_rows(m, 1)
