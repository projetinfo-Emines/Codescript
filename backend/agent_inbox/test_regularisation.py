"""Règles métier et CLI, sans toucher à la base réelle."""
from io import StringIO
from types import SimpleNamespace
from unittest.mock import patch

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import SimpleTestCase

from .regularisation import pointage_constate


def faux_pointage(**overrides):
    data = dict(entree_cci=False, resto=False, session=False,
                nb_passages_resto=0, nb_presences_salle=0)
    data.update(overrides)
    return SimpleNamespace(**data)


class AutoInscriptionTests(SimpleTestCase):
    def test_aucune_presence_pas_d_inscription(self):
        self.assertFalse(pointage_constate(faux_pointage()))

    def test_presence_validee_sur_chacun_des_trois_sites(self):
        for attr in ('entree_cci', 'resto', 'session'):
            self.assertTrue(pointage_constate(faux_pointage(**{attr: True})))

    def test_compteurs_pris_en_compte(self):
        self.assertTrue(pointage_constate(faux_pointage(nb_passages_resto=1)))
        self.assertTrue(pointage_constate(faux_pointage(nb_presences_salle=1)))

    @patch('agent_inbox.management.commands.agent_regulariser_inscriptions.pointages_sans_inscription')
    @patch('agent_inbox.management.commands.agent_regulariser_inscriptions.regulariser_un_pointage')
    def test_simulation_sans_ecriture(self, mutation, recherche):
        p = SimpleNamespace(pk=14, id_participant=SimpleNamespace(nom_complet='Salma'),
                            id_formation=SimpleNamespace(nom_formation='Python'))
        recherche.return_value = [p]
        sortie = StringIO()
        call_command('agent_regulariser_inscriptions', stdout=sortie)
        mutation.assert_not_called()
        self.assertIn('Aucune écriture', sortie.getvalue())

    @patch('agent_inbox.management.commands.agent_regulariser_inscriptions.pointages_sans_inscription')
    @patch('agent_inbox.management.commands.agent_regulariser_inscriptions.regulariser_un_pointage')
    def test_apply_n_ecrit_qu_une_inscription(self, mutation, recherche):
        p = SimpleNamespace(pk=14, id_participant=SimpleNamespace(nom_complet='Salma'),
                            id_formation=SimpleNamespace(nom_formation='Python'))
        recherche.return_value = [p]
        mutation.return_value = {'etat': 'cree', 'inscription_id': 99, 'alerte_soldee': True}
        sortie = StringIO()
        call_command('agent_regulariser_inscriptions', apply=True, stdout=sortie)
        mutation.assert_called_once_with(14)
        self.assertIn('ancienne alerte résolue', sortie.getvalue())

    def test_limit_protege(self):
        with self.assertRaises(CommandError):
            call_command('agent_regulariser_inscriptions', limit=501)

    @patch('agent_inbox.regularisation.transaction.atomic')
    @patch('agent_inbox.regularisation.solder_ancienne_alerte')
    @patch('agent_inbox.regularisation.Inscriptions.objects.get_or_create')
    @patch('agent_inbox.regularisation.Pointages.objects.select_for_update')
    def test_creation_inscription_sur_place_sans_recrire_pointage(self, lock, inscription, alerte, atomic):
        from .regularisation import regulariser_un_pointage
        p = faux_pointage(resto=True)
        p.pk, p.id_participant_id, p.id_formation_id = 14, 8, 2
        lock.return_value.get.return_value = p
        inscription.return_value = (SimpleNamespace(pk=99), True)
        alerte.return_value = True
        sortie = regulariser_un_pointage(14)
        self.assertEqual(sortie['etat'], 'cree')
        kwargs = inscription.call_args.kwargs
        self.assertEqual(kwargs['id_participant_id'], 8)
        self.assertEqual(kwargs['id_formation_id'], 2)
        self.assertEqual(kwargs['defaults']['type_inscription'], 'sur_place')
        self.assertIsNone(kwargs['defaults']['token_qr'])
        self.assertEqual(sortie['inscription_id'], 99)

    @patch('agent_inbox.regularisation.transaction.atomic')
    @patch('agent_inbox.regularisation.Inscriptions.objects.get_or_create')
    @patch('agent_inbox.regularisation.Pointages.objects.select_for_update')
    def test_pointage_vide_jamais_inscrit(self, lock, inscription, atomic):
        from .regularisation import regulariser_un_pointage
        p = faux_pointage()
        p.pk = 14
        lock.return_value.get.return_value = p
        sortie = regulariser_un_pointage(14)
        self.assertEqual(sortie['etat'], 'ignore')
        inscription.assert_not_called()

    def test_trigger_interdit_inscription_vide_et_evite_doublons(self):
        # Le trigger s'exécute dans PostgreSQL, y compris lors d'un pointage
        # FastAPI. Le test SQL réel sera fait sur une DB de test PG.
        import importlib
        m = importlib.import_module('agent_inbox.migrations.0002_inscriptions_sur_place_pointages')
        self.assertIn('ON CONFLICT ON CONSTRAINT uq_inscription_participant_formation DO NOTHING', m.INSTALLER)
        self.assertIn('COALESCE(NEW.entree_cci, FALSE)', m.INSTALLER)
        self.assertIn("'sur_place'", m.INSTALLER)
        self.assertIn('AFTER INSERT OR UPDATE', m.INSTALLER)
