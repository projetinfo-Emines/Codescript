"""Tests isolés des règles métier, sans modifier la base de travail."""
from django.test import SimpleTestCase
from django.core.management.base import CommandError
from unittest.mock import patch, MagicMock
from io import StringIO
from django.core.management import call_command

from .anomaly_detection import construire_anomalies


class DetectionAnomaliesTests(SimpleTestCase):
    def setUp(self):
        self.kwargs = dict(
            id_pointage=42, id_participant=6, nom_participant='Salma Exemple',
            id_formation=2, nom_formation='Analyse Python', entree_cci=False,
            resto=True, salle=False, inscription_existe=True,
        )

    def test_presence_resto_sans_entree(self):
        cases = construire_anomalies(**self.kwargs)
        self.assertEqual(len(cases), 1)
        self.assertEqual(cases[0].context['anomaly_code'], 'cci_absent')
        self.assertEqual(cases[0].external_id, 'controle-pointage:v1:cci_absent:42')
        self.assertTrue(cases[0].context['validation_humaine_requise'])

    def test_entree_present_pas_d_anomalie(self):
        self.kwargs['entree_cci'] = True
        self.assertEqual(construire_anomalies(**self.kwargs), [])

    def test_pointage_sans_inscription_et_sans_entree(self):
        self.kwargs['inscription_existe'] = False
        cases = construire_anomalies(**self.kwargs)
        self.assertEqual({x.context['anomaly_code'] for x in cases},
                         {'sans_inscription', 'cci_absent'})

    def test_entree_sans_inscription_ne_declenche_pas_faux_cci_absent(self):
        self.kwargs.update(entree_cci=True, resto=False, inscription_existe=False)
        cases = construire_anomalies(**self.kwargs)
        self.assertEqual(len(cases), 1)
        self.assertEqual(cases[0].context['anomaly_code'], 'sans_inscription')

    def test_aucun_pointage_aucune_alerte(self):
        self.kwargs.update(resto=False, salle=False, entree_cci=False, inscription_existe=False)
        self.assertEqual(construire_anomalies(**self.kwargs), [])

    @patch('agent_inbox.management.commands.agent_detecter_anomalies.iterer_anomalies')
    def test_simulation_sans_ecriture(self, fake_iter):
        fake_iter.return_value = construire_anomalies(**self.kwargs)
        out = StringIO()
        call_command('agent_detecter_anomalies', stdout=out)
        self.assertIn('SIMULATION', out.getvalue())
        self.assertIn('aucune écriture', out.getvalue())

    @patch('agent_inbox.management.commands.agent_detecter_anomalies.transaction.atomic')
    @patch('agent_inbox.management.commands.agent_detecter_anomalies.AgentMessage.objects.get_or_create')
    @patch('agent_inbox.management.commands.agent_detecter_anomalies.iterer_anomalies')
    def test_double_execution_ne_cree_pas_de_doublon(self, fake_iter, fake_create, fake_atomic):
        fake_iter.return_value = construire_anomalies(**self.kwargs)
        fake_atomic.return_value = MagicMock()
        fake_message = type('MessageTest', (), {'id': 17, 'subject': 'Test'})()
        fake_create.side_effect = [(fake_message, True), (fake_message, False)]
        first = StringIO()
        second = StringIO()
        call_command('agent_detecter_anomalies', apply=True, stdout=first)
        call_command('agent_detecter_anomalies', apply=True, stdout=second)
        self.assertIn('1 nouveau', first.getvalue())
        self.assertIn('1 déjà présent', second.getvalue())
        self.assertEqual(fake_create.call_count, 2)
        first_id = fake_create.call_args_list[0].kwargs['external_id']
        second_id = fake_create.call_args_list[1].kwargs['external_id']
        self.assertEqual(first_id, second_id)

    def test_limite_invalide(self):
        with self.assertRaises(CommandError):
            call_command('agent_detecter_anomalies', limit=0)
