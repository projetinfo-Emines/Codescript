from django.test import TestCase
from django.db import connection

from .models import Entreprises


class DatabaseSetupTests(TestCase):

    def test_database_is_isolated(self):
        """Verifier que les tests utilisent la base temporaire."""

        with connection.cursor() as cursor:
            cursor.execute("SELECT current_database()")
            database_name = cursor.fetchone()[0]

        self.assertEqual(
            database_name,
            "test_um6p_formations"
        )

    def test_business_tables_exist(self):
        """Verifier la presence des neuf tables metier."""

        expected_tables = {
            "entreprises",
            "participants",
            "formations",
            "formateurs",
            "salles",
            "sessions",
            "inscriptions",
            "invitations",
            "pointages",
        }

        existing_tables = set(
            connection.introspection.table_names()
        )

        self.assertTrue(
            expected_tables.issubset(existing_tables)
        )

    def test_create_entreprise(self):
        """Verifier que Django peut ecrire dans PostgreSQL."""

        entreprise = Entreprises.objects.create(
            nom="Entreprise Test",
            type_organisme="Entreprise"
        )

        self.assertIsNotNone(entreprise.pk)

        self.assertTrue(
            Entreprises.objects.filter(
                nom="Entreprise Test"
            ).exists()
        )
from django.contrib.auth import get_user_model
from rest_framework.test import APITestCase
from rest_framework import status


class AuthenticationTests(APITestCase):

    @classmethod
    def setUpTestData(cls):

        User = get_user_model()

        cls.admin = User.objects.create_user(
            username="admin_test",
            password="AdminTest123!",
            is_staff=True,
            is_superuser=True
        )

        cls.user = User.objects.create_user(
            username="user_test",
            password="UserTest123!",
            is_staff=False
        )

    def test_access_without_token(self):

        response = self.client.get("/api/participants/")

        self.assertEqual(
            response.status_code,
            status.HTTP_401_UNAUTHORIZED
        )

    def test_admin_login(self):

        response = self.client.post(
            "/api/token/",
            {
                "username": "admin_test",
                "password": "AdminTest123!"
            },
            format="json"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK
        )

        self.assertIn("access", response.data)
        self.assertIn("refresh", response.data)

    def test_invalid_password(self):

        response = self.client.post(
            "/api/token/",
            {
                "username": "admin_test",
                "password": "wrong_password"
            },
            format="json"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_401_UNAUTHORIZED
        )

    def test_admin_access(self):

        login = self.client.post(
            "/api/token/",
            {
                "username": "admin_test",
                "password": "AdminTest123!"
            },
            format="json"
        )

        self.client.credentials(
            HTTP_AUTHORIZATION=f"Bearer {login.data['access']}"
        )

        response = self.client.get("/api/participants/")

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK
        )

    def test_non_admin_access(self):

        login = self.client.post(
            "/api/token/",
            {
                "username": "user_test",
                "password": "UserTest123!"
            },
            format="json"
        )

        self.client.credentials(
            HTTP_AUTHORIZATION=f"Bearer {login.data['access']}"
        )

        response = self.client.get("/api/participants/")

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN
        )

    def test_refresh_token(self):

        login = self.client.post(
            "/api/token/",
            {
                "username": "admin_test",
                "password": "AdminTest123!"
            },
            format="json"
        )

        response = self.client.post(
            "/api/token/refresh/",
            {"refresh": login.data["refresh"]},
            format="json"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK
        )

        self.assertIn("access", response.data)
from .models import Participants


class CRUDTests(APITestCase):

    @classmethod
    def setUpTestData(cls):

        User = get_user_model()

        cls.admin = User.objects.create_user(
            username="admin_crud",
            password="TestPassword123!",
            is_staff=True
        )

        cls.entreprise = Entreprises.objects.create(
            nom="OCP",
            type_organisme="Entreprise"
        )

        cls.participant = Participants.objects.create(
            nom_complet="Ahmed Alami",
            email="ahmed@example.com",
            matricule="OCP001",
            id_entreprise=cls.entreprise
        )

    def setUp(self):
        self.client.force_authenticate(user=self.admin)

    def test_create_participant(self):

        response = self.client.post(
            "/api/participants/",
            {
                "nom_complet": "Sara Amrani",
                "email": "sara@example.com",
                "matricule": "OCP002",
                "id_entreprise": self.entreprise.pk
            },
            format="json"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED
        )

        self.assertTrue(
            Participants.objects.filter(
                matricule="OCP002"
            ).exists()
        )

    def test_list_participants(self):

        response = self.client.get("/api/participants/")

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK
        )

        self.assertEqual(len(response.data), 1)

    def test_retrieve_participant(self):

        response = self.client.get(
            f"/api/participants/{self.participant.pk}/"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK
        )

        self.assertEqual(
            response.data["nom_complet"],
            "Ahmed Alami"
        )

    def test_update_participant(self):

        response = self.client.patch(
            f"/api/participants/{self.participant.pk}/",
            {"nom_complet": "Ahmed Alami Modifie"},
            format="json"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK
        )

        self.participant.refresh_from_db()

        self.assertEqual(
            self.participant.nom_complet,
            "Ahmed Alami Modifie"
        )

    def test_delete_participant(self):

        response = self.client.delete(
            f"/api/participants/{self.participant.pk}/"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_204_NO_CONTENT
        )

        self.assertFalse(
            Participants.objects.filter(
                pk=self.participant.pk
            ).exists()
        )

    def test_duplicate_matricule(self):

        response = self.client.post(
            "/api/participants/",
            {
                "nom_complet": "Autre Participant",
                "email": "autre@example.com",
                "matricule": "OCP001",
                "id_entreprise": self.entreprise.pk
            },
            format="json"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST
        )

    def test_duplicate_email(self):

        response = self.client.post(
            "/api/participants/",
            {
                "nom_complet": "Autre Participant",
                "email": "ahmed@example.com",
                "matricule": "OCP999",
                "id_entreprise": self.entreprise.pk
            },
            format="json"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST
        )

    def test_search_participant(self):

        response = self.client.get(
            "/api/participants/?search=Ahmed"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK
        )

        self.assertEqual(len(response.data), 1)

        self.assertEqual(
            response.data[0]["nom_complet"],
            "Ahmed Alami"
        )

        response = self.client.get(
            "/api/participants/?search=Inexistant"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK
        )

        self.assertEqual(len(response.data), 0)

    def test_filter_by_entreprise(self):

        autre_entreprise = Entreprises.objects.create(
            nom="UM6P"
        )

        Participants.objects.create(
            nom_complet="Omar Bennani",
            matricule="UM6P001",
            id_entreprise=autre_entreprise
        )

        response = self.client.get(
            f"/api/participants/?id_entreprise={self.entreprise.pk}"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK
        )

        self.assertEqual(len(response.data), 1)

        self.assertEqual(
            response.data[0]["matricule"],
            "OCP001"
        )
from .models import Formations, Inscriptions


class InscriptionTests(APITestCase):

    @classmethod
    def setUpTestData(cls):

        User = get_user_model()

        cls.admin = User.objects.create_user(
            username="admin_inscriptions",
            password="TestPassword123!",
            is_staff=True
        )

        cls.participant = Participants.objects.create(
            nom_complet="Ahmed Alami",
            matricule="OCP001"
        )

        cls.autre_participant = Participants.objects.create(
            nom_complet="Sara Amrani",
            matricule="OCP002"
        )

        cls.formation = Formations.objects.create(
            nom_formation="Intelligence artificielle"
        )

        cls.autre_formation = Formations.objects.create(
            nom_formation="Cybersecurite"
        )

    def setUp(self):
        self.client.force_authenticate(user=self.admin)

    def inscrire(
        self,
        participant=None,
        formation=None,
        type_inscription="prealable",
        **kwargs
    ):

        return self.client.post(
            "/api/inscriptions/",
            {
                "id_participant": (
                    participant or self.participant
                ).pk,
                "id_formation": (
                    formation or self.formation
                ).pk,
                "type_inscription": type_inscription,
                **kwargs
            },
            format="json"
        )

    def test_inscription_prealable(self):

        response = self.inscrire()

        self.assertEqual(response.status_code, 201)

        self.assertTrue(
            Inscriptions.objects.filter(
                id_participant=self.participant,
                id_formation=self.formation,
                type_inscription="prealable"
            ).exists()
        )

    def test_inscription_sur_place(self):

        response = self.inscrire(
            type_inscription="sur_place"
        )

        self.assertEqual(response.status_code, 201)

        self.assertEqual(
            response.data["type_inscription"],
            "sur_place"
        )

    def test_double_inscription(self):

        premiere = self.inscrire()
        deuxieme = self.inscrire()

        self.assertEqual(premiere.status_code, 201)
        self.assertEqual(deuxieme.status_code, 400)

        self.assertEqual(
            Inscriptions.objects.count(),
            1
        )

    def test_inscription_formations_differentes(self):

        premiere = self.inscrire()

        deuxieme = self.inscrire(
            formation=self.autre_formation
        )

        self.assertEqual(premiere.status_code, 201)
        self.assertEqual(deuxieme.status_code, 201)

        self.assertEqual(
            Inscriptions.objects.filter(
                id_participant=self.participant
            ).count(),
            2
        )

    def test_type_inscription_invalide(self):

        response = self.inscrire(
            type_inscription="invalide"
        )

        self.assertEqual(response.status_code, 400)

        self.assertEqual(
            Inscriptions.objects.count(),
            0
        )

    def test_plusieurs_inscriptions_sans_qr(self):

        premiere = self.inscrire(token_qr="")

        deuxieme = self.inscrire(
            participant=self.autre_participant,
            token_qr=""
        )

        self.assertEqual(premiere.status_code, 201)
        self.assertEqual(deuxieme.status_code, 201)

        self.assertEqual(
            Inscriptions.objects.filter(
                token_qr__isnull=True
            ).count(),
            2
        )

    def test_liste_participants_formation(self):

        self.assertEqual(
            self.inscrire().status_code,
            201
        )

        response = self.client.get(
            f"/api/formations/{self.formation.pk}/participants/"
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data), 2)

        participants = {
            p["id_participant"]: p
            for p in response.data
        }

        self.assertTrue(
            participants[self.participant.pk]["inscrit"]
        )

        self.assertFalse(
            participants[self.autre_participant.pk]["inscrit"]
        )

    def test_filtre_inscrits(self):

        self.assertEqual(
            self.inscrire().status_code,
            201
        )

        response = self.client.get(
            f"/api/formations/{self.formation.pk}/participants/"
            "?statut=inscrit"
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data), 1)

        self.assertEqual(
            response.data[0]["id_participant"],
            self.participant.pk
        )

    def test_filtre_non_inscrits(self):

        self.assertEqual(
            self.inscrire().status_code,
            201
        )

        response = self.client.get(
            f"/api/formations/{self.formation.pk}/participants/"
            "?statut=non_inscrit"
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data), 1)

        self.assertEqual(
            response.data[0]["id_participant"],
            self.autre_participant.pk
        )
from datetime import date, time

from .models import Sessions, Salles, Formateurs


class PlanificationTests(APITestCase):

    @classmethod
    def setUpTestData(cls):

        User = get_user_model()

        cls.admin = User.objects.create_user(
            username="admin_planification",
            password="TestPassword123!",
            is_staff=True
        )

        cls.formation = Formations.objects.create(
            nom_formation="Intelligence artificielle"
        )

        cls.autre_formation = Formations.objects.create(
            nom_formation="Cybersecurite"
        )

        cls.salle1 = Salles.objects.create(
            nom_salle="A101",
            capacite=30
        )

        cls.salle2 = Salles.objects.create(
            nom_salle="A102",
            capacite=50
        )

        cls.formateur1 = Formateurs.objects.create(
            nom_complet="Karim Mansouri"
        )

        cls.formateur2 = Formateurs.objects.create(
            nom_complet="Nadia Amrani"
        )

        cls.session = Sessions.objects.create(
            id_formation=cls.formation,
            id_salle=cls.salle1,
            id_formateur=cls.formateur1,
            date_session=date(2030, 12, 1),
            heure_debut=time(9, 0),
            heure_fin=time(11, 0)
        )

    def setUp(self):
        self.client.force_authenticate(user=self.admin)

    def creer_session(self, **kwargs):

        donnees = {
            "id_formation": self.autre_formation.pk,
            "id_salle": self.salle2.pk,
            "id_formateur": self.formateur2.pk,
            "date_session": "2030-12-01",
            "heure_debut": "10:00:00",
            "heure_fin": "12:00:00"
        }

        donnees.update(kwargs)

        return self.client.post(
            "/api/sessions/",
            donnees,
            format="json"
        )

    def test_session_valide(self):

        response = self.creer_session()

        self.assertEqual(response.status_code, 201)
        self.assertEqual(Sessions.objects.count(), 2)

    def test_conflit_salle(self):

        response = self.creer_session(
            id_salle=self.salle1.pk
        )

        self.assertEqual(response.status_code, 400)
        self.assertEqual(Sessions.objects.count(), 1)

    def test_conflit_formateur(self):

        response = self.creer_session(
            id_formateur=self.formateur1.pk
        )

        self.assertEqual(response.status_code, 400)
        self.assertEqual(Sessions.objects.count(), 1)

    def test_sessions_consecutives(self):

        response = self.creer_session(
            id_salle=self.salle1.pk,
            id_formateur=self.formateur1.pk,
            heure_debut="11:00:00",
            heure_fin="13:00:00"
        )

        self.assertEqual(response.status_code, 201)

    def test_sessions_dates_differentes(self):

        response = self.creer_session(
            id_salle=self.salle1.pk,
            id_formateur=self.formateur1.pk,
            date_session="2030-12-02",
            heure_debut="09:00:00",
            heure_fin="11:00:00"
        )

        self.assertEqual(response.status_code, 201)

    def test_heure_fin_avant_debut(self):

        response = self.creer_session(
            heure_debut="14:00:00",
            heure_fin="12:00:00"
        )

        self.assertEqual(response.status_code, 400)

    def test_heures_identiques(self):

        response = self.creer_session(
            heure_debut="14:00:00",
            heure_fin="14:00:00"
        )

        self.assertEqual(response.status_code, 400)

    def test_modification_sans_conflit(self):

        response = self.client.patch(
            f"/api/sessions/{self.session.pk}/",
            {"heure_fin": "11:30:00"},
            format="json"
        )

        self.assertEqual(response.status_code, 200)

        self.session.refresh_from_db()

        self.assertEqual(
            self.session.heure_fin,
            time(11, 30)
        )

    def test_modification_avec_conflit(self):

        response = self.creer_session()

        self.assertEqual(response.status_code, 201)

        id_session = response.data["id_session"]

        response = self.client.patch(
            f"/api/sessions/{id_session}/",
            {"id_salle": self.salle1.pk},
            format="json"
        )

        self.assertEqual(response.status_code, 400)

        session = Sessions.objects.get(pk=id_session)

        self.assertEqual(
            session.id_salle_id,
            self.salle2.pk
        )
from .models import Pointages


class PointageTests(APITestCase):

    @classmethod
    def setUpTestData(cls):

        User = get_user_model()

        cls.admin = User.objects.create_user(
            username="admin_pointages",
            password="TestPassword123!",
            is_staff=True
        )

        cls.participant = Participants.objects.create(
            nom_complet="Ahmed Alami",
            matricule="OCP001"
        )

        cls.formation = Formations.objects.create(
            nom_formation="Intelligence artificielle"
        )

        cls.autre_participant = Participants.objects.create(
            nom_complet="Sara Amrani",
            matricule="OCP002"
        )

        cls.pointage = Pointages.objects.create(
            id_participant=cls.participant,
            id_formation=cls.formation,
            entree_cci=True,
            resto=True,
            session=True,
            nb_passages_resto=2,
            nb_presences_salle=1
        )

    def setUp(self):
        self.client.force_authenticate(user=self.admin)

        self.url = (
            f"/api/pointages/{self.pointage.pk}/"
        )

    def modifier(self, **kwargs):

        return self.client.patch(
            self.url,
            kwargs,
            format="json"
        )

    def test_creation_pointage(self):

        response = self.client.post(
            "/api/pointages/",
            {
                "id_participant": self.autre_participant.pk,
                "id_formation": self.formation.pk,
                "entree_cci": False,
                "resto": False,
                "session": False,
                "nb_passages_resto": 0,
                "nb_presences_salle": 0
            },
            format="json"
        )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(Pointages.objects.count(), 2)

    def test_double_pointage(self):

        response = self.client.post(
            "/api/pointages/",
            {
                "id_participant": self.participant.pk,
                "id_formation": self.formation.pk,
                "entree_cci": False,
                "resto": False,
                "session": False,
                "nb_passages_resto": 0,
                "nb_presences_salle": 0
            },
            format="json"
        )

        self.assertEqual(response.status_code, 400)
        self.assertEqual(Pointages.objects.count(), 1)

    def test_desactiver_resto(self):

        response = self.modifier(resto=False)

        self.assertEqual(response.status_code, 200)

        self.pointage.refresh_from_db()

        self.assertFalse(self.pointage.resto)
        self.assertEqual(
            self.pointage.nb_passages_resto, 0
        )

    def test_activer_resto(self):

        response = self.modifier(resto=False)
        self.assertEqual(response.status_code, 200)

        response = self.modifier(resto=True)
        self.assertEqual(response.status_code, 200)

        self.pointage.refresh_from_db()

        self.assertTrue(self.pointage.resto)
        self.assertEqual(
            self.pointage.nb_passages_resto, 1
        )

    def test_compteur_resto_positif(self):

        response = self.modifier(resto=False)
        self.assertEqual(response.status_code, 200)

        response = self.modifier(nb_passages_resto=4)
        self.assertEqual(response.status_code, 200)

        self.pointage.refresh_from_db()

        self.assertTrue(self.pointage.resto)
        self.assertEqual(
            self.pointage.nb_passages_resto, 4
        )

    def test_compteur_resto_zero(self):

        response = self.modifier(nb_passages_resto=0)

        self.assertEqual(response.status_code, 200)

        self.pointage.refresh_from_db()

        self.assertFalse(self.pointage.resto)

    def test_desactiver_presence_salle(self):

        response = self.modifier(session=False)

        self.assertEqual(response.status_code, 200)

        self.pointage.refresh_from_db()

        self.assertFalse(self.pointage.session)
        self.assertEqual(
            self.pointage.nb_presences_salle, 0
        )

    def test_activer_presence_salle(self):

        response = self.modifier(session=False)
        self.assertEqual(response.status_code, 200)

        response = self.modifier(session=True)
        self.assertEqual(response.status_code, 200)

        self.pointage.refresh_from_db()

        self.assertTrue(self.pointage.session)
        self.assertEqual(
            self.pointage.nb_presences_salle, 1
        )

    def test_compteur_salle_positif(self):

        response = self.modifier(session=False)
        self.assertEqual(response.status_code, 200)

        response = self.modifier(nb_presences_salle=3)
        self.assertEqual(response.status_code, 200)

        self.pointage.refresh_from_db()

        self.assertTrue(self.pointage.session)
        self.assertEqual(
            self.pointage.nb_presences_salle, 3
        )

    def test_compteur_salle_zero(self):

        response = self.modifier(nb_presences_salle=0)

        self.assertEqual(response.status_code, 200)

        self.pointage.refresh_from_db()

        self.assertFalse(self.pointage.session)

    def test_compteur_negatif(self):

        response = self.modifier(
            nb_passages_resto=-1
        )

        self.assertEqual(response.status_code, 400)

        self.pointage.refresh_from_db()

        self.assertEqual(
            self.pointage.nb_passages_resto, 2
        )

    def test_incoherence_resto(self):

        response = self.modifier(
            resto=False,
            nb_passages_resto=3
        )

        self.assertEqual(response.status_code, 400)

        self.pointage.refresh_from_db()

        self.assertTrue(self.pointage.resto)
        self.assertEqual(
            self.pointage.nb_passages_resto, 2
        )

    def test_incoherence_salle(self):

        response = self.modifier(
            session=True,
            nb_presences_salle=0
        )

        self.assertEqual(response.status_code, 400)

        self.pointage.refresh_from_db()

        self.assertTrue(self.pointage.session)
        self.assertEqual(
            self.pointage.nb_presences_salle, 1
        )

    def test_modification_entree_cci(self):

        response = self.modifier(entree_cci=False)

        self.assertEqual(response.status_code, 200)

        self.pointage.refresh_from_db()

        self.assertFalse(self.pointage.entree_cci)
        self.assertTrue(self.pointage.resto)
        self.assertTrue(self.pointage.session)

        self.assertEqual(
            self.pointage.nb_passages_resto, 2
        )

        self.assertEqual(
            self.pointage.nb_presences_salle, 1
        )
from datetime import timedelta
from django.utils import timezone


class DashboardStatistiquesTests(APITestCase):

    @classmethod
    def setUpTestData(cls):

        User = get_user_model()

        cls.admin = User.objects.create_user(
            username="admin_statistiques",
            password="TestPassword123!",
            is_staff=True
        )

        # ENTREPRISES

        cls.ocp = Entreprises.objects.create(
            nom="OCP"
        )

        cls.um6p = Entreprises.objects.create(
            nom="UM6P"
        )

        # PARTICIPANTS

        cls.ahmed = Participants.objects.create(
            nom_complet="Ahmed Alami",
            matricule="OCP001",
            id_entreprise=cls.ocp
        )

        cls.sara = Participants.objects.create(
            nom_complet="Sara Amrani",
            matricule="OCP002",
            id_entreprise=cls.ocp
        )

        cls.omar = Participants.objects.create(
            nom_complet="Omar Bennani",
            matricule="UM6P001",
            id_entreprise=cls.um6p
        )

        # FORMATIONS

        cls.ia = Formations.objects.create(
            nom_formation="Intelligence artificielle"
        )

        cls.cyber = Formations.objects.create(
            nom_formation="Cybersecurite"
        )

        cls.management = Formations.objects.create(
            nom_formation="Management"
        )

        # FORMATEUR ET SALLE

        cls.formateur = Formateurs.objects.create(
            nom_complet="Karim Mansouri"
        )

        cls.salle = Salles.objects.create(
            nom_salle="A101",
            capacite=30
        )

        # SESSIONS

        aujourd_hui = timezone.localdate()

        cls.session_aujourdhui = Sessions.objects.create(
            id_formation=cls.ia,
            id_formateur=cls.formateur,
            id_salle=cls.salle,
            date_session=aujourd_hui,
            heure_debut=time(9, 0),
            heure_fin=time(11, 0)
        )

        cls.session_future = Sessions.objects.create(
            id_formation=cls.cyber,
            id_formateur=cls.formateur,
            id_salle=cls.salle,
            date_session=aujourd_hui + timedelta(days=1),
            heure_debut=time(9, 0),
            heure_fin=time(11, 0)
        )

        # INSCRIPTIONS

        Inscriptions.objects.create(
            id_participant=cls.ahmed,
            id_formation=cls.ia,
            type_inscription="prealable"
        )

        Inscriptions.objects.create(
            id_participant=cls.sara,
            id_formation=cls.ia,
            type_inscription="sur_place"
        )

        Inscriptions.objects.create(
            id_participant=cls.omar,
            id_formation=cls.cyber,
            type_inscription="prealable"
        )

        # POINTAGES

        Pointages.objects.create(
            id_participant=cls.ahmed,
            id_formation=cls.ia,
            entree_cci=True,
            resto=True,
            session=True,
            nb_passages_resto=2,
            nb_presences_salle=1
        )

        Pointages.objects.create(
            id_participant=cls.sara,
            id_formation=cls.ia,
            entree_cci=True,
            resto=False,
            session=True,
            nb_passages_resto=0,
            nb_presences_salle=1
        )

        Pointages.objects.create(
            id_participant=cls.omar,
            id_formation=cls.cyber,
            entree_cci=False,
            resto=False,
            session=False,
            nb_passages_resto=0,
            nb_presences_salle=0
        )

    def setUp(self):
        self.client.force_authenticate(user=self.admin)

    # ==========================================
    # TESTS DU DASHBOARD
    # ==========================================

    def test_dashboard_access(self):

        response = self.client.get("/api/dashboard/")

        self.assertEqual(response.status_code, 200)

        expected_keys = {
            "indicateurs",
            "types_inscription",
            "presences",
            "inscriptions_par_formation",
            "prochaines_sessions",
            "dernieres_inscriptions"
        }

        self.assertTrue(
            expected_keys.issubset(response.data.keys())
        )

    def test_dashboard_inscriptions_par_formation(self):

        response = self.client.get("/api/dashboard/")

        self.assertEqual(response.status_code, 200)

        formations = {
            f["id_formation"]: f["nombre_inscriptions"]
            for f in response.data["inscriptions_par_formation"]
        }

        self.assertEqual(formations[self.ia.pk], 2)
        self.assertEqual(formations[self.cyber.pk], 1)
        self.assertEqual(formations[self.management.pk], 0)

    def test_dashboard_prochaines_sessions(self):

        response = self.client.get("/api/dashboard/")

        self.assertEqual(response.status_code, 200)

        ids = [
            s["id_session"]
            for s in response.data["prochaines_sessions"]
        ]

        self.assertIn(self.session_future.pk, ids)
        self.assertLessEqual(len(ids), 5)

    def test_dashboard_dernieres_inscriptions(self):

        response = self.client.get("/api/dashboard/")

        self.assertEqual(response.status_code, 200)

        inscriptions = response.data[
            "dernieres_inscriptions"
        ]

        self.assertEqual(len(inscriptions), 3)

    def test_dashboard_actualisation(self):

        avant = self.client.get("/api/dashboard/")
        self.assertEqual(avant.status_code, 200)

        Inscriptions.objects.create(
            id_participant=self.ahmed,
            id_formation=self.management,
            type_inscription="prealable"
        )

        apres = self.client.get("/api/dashboard/")
        self.assertEqual(apres.status_code, 200)

        formations = {
            f["id_formation"]: f["nombre_inscriptions"]
            for f in apres.data["inscriptions_par_formation"]
        }

        self.assertEqual(
            formations[self.management.pk], 1
        )

        self.assertEqual(
            len(apres.data["dernieres_inscriptions"]),
            4
        )

    # ==========================================
    # TESTS DES STATISTIQUES
    # ==========================================

    def test_statistiques_globales(self):

        response = self.client.get("/api/statistiques/")

        self.assertEqual(response.status_code, 200)

        indicateurs = response.data["indicateurs"]

        self.assertEqual(
            indicateurs["total_formations"], 3
        )

        self.assertEqual(
            indicateurs["total_sessions"], 2
        )

        self.assertEqual(
            indicateurs["total_participants_inscrits"], 3
        )

        self.assertEqual(
            indicateurs["total_inscriptions"], 3
        )

        self.assertEqual(
            indicateurs["inscriptions_prealables"], 2
        )

        self.assertEqual(
            indicateurs["inscriptions_sur_place"], 1
        )

    def test_statistiques_presences(self):

        response = self.client.get("/api/statistiques/")

        self.assertEqual(response.status_code, 200)

        indicateurs = response.data["indicateurs"]

        self.assertEqual(
            indicateurs["presences_cci"], 2
        )

        self.assertEqual(
            indicateurs["presences_restaurant"], 1
        )

        self.assertEqual(
            indicateurs["presences_salle"], 2
        )

    def test_statistiques_taux_presence(self):

        response = self.client.get("/api/statistiques/")

        self.assertEqual(response.status_code, 200)

        indicateurs = response.data["indicateurs"]

        self.assertAlmostEqual(
            indicateurs["taux_presence_cci"], 66.67
        )

        self.assertAlmostEqual(
            indicateurs["taux_presence_restaurant"], 33.33
        )

        self.assertAlmostEqual(
            indicateurs["taux_presence_salle"], 66.67
        )

    def test_statistiques_compteurs(self):

        response = self.client.get("/api/statistiques/")

        self.assertEqual(response.status_code, 200)

        compteurs = response.data["compteurs"]

        self.assertEqual(
            compteurs["total_passages_resto"], 2
        )

        self.assertEqual(
            compteurs["total_presences_salle"], 2
        )

    def test_statistiques_filtre_formation(self):

        response = self.client.get(
            f"/api/statistiques/?id_formation={self.ia.pk}"
        )

        self.assertEqual(response.status_code, 200)

        indicateurs = response.data["indicateurs"]

        self.assertEqual(
            indicateurs["total_formations"], 1
        )

        self.assertEqual(
            indicateurs["total_inscriptions"], 2
        )

        self.assertEqual(
            indicateurs["taux_presence_cci"], 100
        )

        self.assertEqual(
            indicateurs["taux_presence_restaurant"], 50
        )

        self.assertEqual(
            indicateurs["taux_presence_salle"], 100
        )

    def test_statistiques_formation_sans_inscription(self):

        response = self.client.get(
            f"/api/statistiques/"
            f"?id_formation={self.management.pk}"
        )

        self.assertEqual(response.status_code, 200)

        indicateurs = response.data["indicateurs"]

        self.assertEqual(
            indicateurs["total_inscriptions"], 0
        )

        self.assertEqual(
            indicateurs["taux_presence_cci"], 0
        )

        self.assertEqual(
            indicateurs["taux_presence_restaurant"], 0
        )

        self.assertEqual(
            indicateurs["taux_presence_salle"], 0
        )

    def test_statistiques_formation_inexistante(self):

        id_inexistant = self.management.pk + 100000

        response = self.client.get(
            f"/api/statistiques/"
            f"?id_formation={id_inexistant}"
        )

        self.assertEqual(response.status_code, 404)

    def test_statistiques_identifiant_invalide(self):

        response = self.client.get(
            "/api/statistiques/?id_formation=abc"
        )

        self.assertEqual(response.status_code, 400)

    def test_statistiques_repartition_entreprises(self):

        response = self.client.get("/api/statistiques/")

        self.assertEqual(response.status_code, 200)

        entreprises = {
            e["nom_entreprise"]: e["nombre_inscriptions"]
            for e in response.data["repartition_entreprises"]
        }

        self.assertEqual(entreprises["OCP"], 2)
        self.assertEqual(entreprises["UM6P"], 1)

    def test_statistiques_actualisation(self):

        Pointages.objects.filter(
            id_participant=self.sara,
            id_formation=self.ia
        ).update(
            resto=True,
            nb_passages_resto=1
        )

        response = self.client.get("/api/statistiques/")

        self.assertEqual(response.status_code, 200)

        self.assertEqual(
            response.data["indicateurs"][
                "presences_restaurant"
            ],
            2
        )

        self.assertAlmostEqual(
            response.data["indicateurs"][
                "taux_presence_restaurant"
            ],
            66.67
        )

        self.assertEqual(
            response.data["compteurs"][
                "total_passages_resto"
            ],
            3
        )

    def test_statistiques_participants_distincts(self):

        Inscriptions.objects.create(
            id_participant=self.ahmed,
            id_formation=self.cyber,
            type_inscription="prealable"
        )

        response = self.client.get("/api/statistiques/")

        self.assertEqual(response.status_code, 200)

        indicateurs = response.data["indicateurs"]

        self.assertEqual(
            indicateurs["total_participants_inscrits"], 3
        )

        self.assertEqual(
            indicateurs["total_inscriptions"], 4
        )

    def test_statistiques_pointage_non_inscrit(self):

        Pointages.objects.create(
            id_participant=self.omar,
            id_formation=self.ia,
            entree_cci=True,
            resto=True,
            session=True,
            nb_passages_resto=1,
            nb_presences_salle=1
        )

        response = self.client.get(
            f"/api/statistiques/?id_formation={self.ia.pk}"
        )

        self.assertEqual(response.status_code, 200)

        indicateurs = response.data["indicateurs"]

        # Omar n'est pas inscrit a la formation IA.
        # Il ne doit donc pas augmenter les taux.

        self.assertEqual(
            indicateurs["total_inscriptions"], 2
        )

        self.assertEqual(
            indicateurs["presences_cci"], 2
        )

        self.assertEqual(
            indicateurs["presences_restaurant"], 1
        )

        self.assertEqual(
            indicateurs["taux_presence_cci"], 100
        )

        self.assertEqual(
            indicateurs["taux_presence_restaurant"], 50
        )
from django.contrib.auth import get_user_model
from django.core.cache import cache
from rest_framework.test import APITestCase
from unittest.mock import patch
from config.throttles import LoginThrottle


class JWTSecurityTests(APITestCase):

    def setUp(self):
        cache.clear()

        self.password = "TestSecurity2026!Example"

        self.user = get_user_model().objects.create_user(
            username="security_test_admin",
            password=self.password,
            is_staff=True,
        )

        self.credentials = {
            "username": self.user.username,
            "password": self.password,
        }

    def tearDown(self):
        cache.clear()
        super().tearDown()

    def login(self):
        response = self.client.post(
            "/api/token/",
            self.credentials,
            format="json",
        )

        self.assertEqual(response.status_code, 200)
        return response.data

    def test_token_rotation(self):
        tokens = self.login()

        response = self.client.post(
            "/api/token/refresh/",
            {"refresh": tokens["refresh"]},
            format="json",
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn("access", response.data)
        self.assertIn("refresh", response.data)

        self.assertNotEqual(
            tokens["refresh"],
            response.data["refresh"],
        )

    def test_old_refresh_token_rejected(self):
        tokens = self.login()

        response = self.client.post(
            "/api/token/refresh/",
            {"refresh": tokens["refresh"]},
            format="json",
        )

        self.assertEqual(response.status_code, 200)

        response = self.client.post(
            "/api/token/refresh/",
            {"refresh": tokens["refresh"]},
            format="json",
        )

        self.assertEqual(response.status_code, 401)

    def test_logout_blacklists_refresh_token(self):
        tokens = self.login()

        response = self.client.post(
            "/api/token/logout/",
            {"refresh": tokens["refresh"]},
            format="json",
        )

        self.assertEqual(response.status_code, 200)

        response = self.client.post(
            "/api/token/refresh/",
            {"refresh": tokens["refresh"]},
            format="json",
        )

        self.assertEqual(response.status_code, 401)

    def test_invalid_refresh_token(self):
        response = self.client.post(
            "/api/token/refresh/",
            {"refresh": "invalid-token"},
            format="json",
        )

        self.assertEqual(response.status_code, 401)

    def test_invalid_access_token(self):
        self.client.credentials(
            HTTP_AUTHORIZATION="Bearer invalid-token"
        )

        response = self.client.get("/api/dashboard/")

        self.assertEqual(response.status_code, 401)

    def test_access_token_after_logout(self):
        tokens = self.login()

        response = self.client.post(
            "/api/token/logout/",
            {"refresh": tokens["refresh"]},
            format="json",
        )

        self.assertEqual(response.status_code, 200)

        self.client.credentials(
            HTTP_AUTHORIZATION=f"Bearer {tokens['access']}"
        )

        response = self.client.get("/api/dashboard/")

        self.assertEqual(response.status_code, 200)

    def test_login_rate_limit(self):
        with patch.object(
            LoginThrottle,
            "get_rate",
            return_value="5/minute",
        ):
            for _ in range(5):
                response = self.client.post(
                    "/api/token/",
                    {
                        "username": self.user.username,
                        "password": "incorrect-password",
                    },
                    format="json",
                )

                self.assertEqual(response.status_code, 401)

            response = self.client.post(
                "/api/token/",
                self.credentials,
                format="json",
            )

            self.assertEqual(response.status_code, 429)