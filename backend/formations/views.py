
from rest_framework import viewsets
from rest_framework.exceptions import ValidationError
from django.db import IntegrityError, transaction
from rest_framework.decorators import action
from rest_framework.response import Response
from django.db.models import Q
from rest_framework.decorators import api_view
from django.db.models import Count, Sum
from django.utils import timezone
from django.db import models
from drf_spectacular.utils import extend_schema, OpenApiParameter
from drf_spectacular.types import OpenApiTypes

from .models import (
    Entreprises,
    Participants,
    Formations,
    Formateurs,
    Salles,
    Sessions,
    Inscriptions,
    Invitations,
    Pointages,
)

from .serializers import (
    EntreprisesSerializer,
    ParticipantsSerializer,
    FormationsSerializer,
    FormateursSerializer,
    SallesSerializer,
    SessionsSerializer,
    InscriptionsSerializer,
    InvitationsSerializer,
    PointagesSerializer,
)


# ==========================================
# VIEWSET COMMUN
# ==========================================

class BaseViewSet(viewsets.ModelViewSet):



    def perform_create(self, serializer):
        try:
            with transaction.atomic():
                serializer.save()
        except IntegrityError:
            raise ValidationError({
                'detail':
                "Création impossible : une contrainte "
                "de la base de données n'est pas respectée."
            })

    def perform_update(self, serializer):
        try:
            with transaction.atomic():
                serializer.save()
        except IntegrityError:
            raise ValidationError({
                'detail':
                "Modification impossible : une contrainte "
                "de la base de données n'est pas respectée."
            })

    def perform_destroy(self, instance):
        try:
            with transaction.atomic():
                instance.delete()
        except IntegrityError:
            raise ValidationError({
                'detail':
                "Suppression impossible : cet élément "
                "est lié à d'autres données ou une "
                "contrainte n'est pas respectée."
            })


# ==========================================
# 1. ENTREPRISES
# ==========================================

class EntreprisesViewSet(BaseViewSet):

    queryset = Entreprises.objects.all().order_by('nom')
    serializer_class = EntreprisesSerializer

    search_fields = [
        'nom',
        'type_organisme',
    ]

    filterset_fields = [
        'type_organisme',
    ]

    ordering_fields = [
        'nom',
    ]


# ==========================================
# 2. PARTICIPANTS
# ==========================================

class ParticipantsViewSet(BaseViewSet):

    queryset = Participants.objects.select_related(
        'id_entreprise'
    ).order_by('nom_complet')

    serializer_class = ParticipantsSerializer

    search_fields = [
        'nom_complet',
        'email',
        'matricule',
        'id_entreprise__nom',
    ]

    filterset_fields = [
        'id_entreprise',
    ]

    ordering_fields = [
        'nom_complet',
        'matricule',
    ]


# ==========================================
# 3. FORMATIONS
# ==========================================


class FormationsViewSet(BaseViewSet):

    queryset = Formations.objects.all().order_by(
        'nom_formation'
    )

    serializer_class = FormationsSerializer

    search_fields = [
        'nom_formation',
        'description',
    ]

    ordering_fields = [
        'nom_formation',
    ]

    @action(detail=True, methods=['get'], filter_backends=[])
    def participants(self, request, pk=None):

        formation = self.get_object()

        # Récupérer tous les participants
        participants = Participants.objects.select_related(
            'id_entreprise'
        ).order_by('nom_complet')

        # Récupérer les inscriptions à cette formation
        inscriptions = Inscriptions.objects.filter(
            id_formation=formation
        )

        # Associer chaque participant à son inscription
        inscriptions_dict = {
            inscription.id_participant_id: inscription
            for inscription in inscriptions
        }

        # Recherche facultative
        recherche = request.query_params.get('search', '')

        if recherche:
            participants = participants.filter(
                Q(nom_complet__icontains=recherche)
                | Q(email__icontains=recherche)
                | Q(matricule__icontains=recherche)
                | Q(id_entreprise__nom__icontains=recherche)
            )

        # Filtre facultatif par statut
        statut = request.query_params.get('statut')

        if statut == 'inscrit':
            participants = participants.filter(
                pk__in=inscriptions_dict.keys()
            )

        elif statut == 'non_inscrit':
            participants = participants.exclude(
                pk__in=inscriptions_dict.keys()
            )

        elif statut not in (None, ''):
            raise ValidationError({
                'statut': 'Utilisez inscrit ou non_inscrit.'
            })

        resultat = []

        for participant in participants:

            inscription = inscriptions_dict.get(
                participant.pk
            )

            resultat.append({
                'id_participant': participant.pk,
                'nom_complet': participant.nom_complet,
                'email': participant.email,
                'matricule': participant.matricule,

                'id_entreprise': participant.id_entreprise_id,

                'nom_entreprise': (
                    participant.id_entreprise.nom
                    if participant.id_entreprise
                    else None
                ),

                'inscrit': inscription is not None,

                'statut': (
                    'inscrit'
                    if inscription
                    else 'non_inscrit'
                ),

                'id_inscription': (
                    inscription.pk
                    if inscription
                    else None
                ),

                'type_inscription': (
                    inscription.type_inscription
                    if inscription
                    else None
                ),

                'date_inscription': (
                    inscription.date_inscription
                    if inscription
                    else None
                ),
            })

        return Response(resultat)


# ==========================================
# 4. FORMATEURS
# ==========================================

class FormateursViewSet(BaseViewSet):

    queryset = Formateurs.objects.all().order_by(
        'nom_complet'
    )

    serializer_class = FormateursSerializer

    search_fields = [
        'nom_complet',
        'email',
        'specialite',
    ]

    filterset_fields = [
        'specialite',
    ]

    ordering_fields = [
        'nom_complet',
    ]


# ==========================================
# 5. SALLES
# ==========================================

class SallesViewSet(BaseViewSet):

    queryset = Salles.objects.all().order_by(
        'nom_salle'
    )

    serializer_class = SallesSerializer

    search_fields = [
        'nom_salle',
    ]

    filterset_fields = [
        'capacite',
    ]

    ordering_fields = [
        'nom_salle',
        'capacite',
    ]


# ==========================================
# 6. SESSIONS
# ==========================================

class SessionsViewSet(BaseViewSet):

    queryset = Sessions.objects.select_related(
        'id_formation',
        'id_salle',
        'id_formateur',
    ).order_by('date_session', 'heure_debut')

    serializer_class = SessionsSerializer

    search_fields = [
        'id_formation__nom_formation',
        'id_salle__nom_salle',
        'id_formateur__nom_complet',
    ]

    filterset_fields = [
        'id_formation',
        'id_salle',
        'id_formateur',
        'date_session',
    ]

    ordering_fields = [
        'date_session',
        'heure_debut',
        'heure_fin',
    ]


# ==========================================
# 7. INSCRIPTIONS
# ==========================================

class InscriptionsViewSet(BaseViewSet):

    queryset = Inscriptions.objects.select_related(
        'id_participant',
        'id_formation',
    ).order_by('-date_inscription')

    serializer_class = InscriptionsSerializer

    search_fields = [
        'id_participant__nom_complet',
        'id_participant__matricule',
        'id_formation__nom_formation',
    ]

    filterset_fields = [
        'id_participant',
        'id_formation',
        'type_inscription',
    ]

    ordering_fields = [
        'date_inscription',
        'id_participant__nom_complet',
    ]


# ==========================================
# 8. INVITATIONS
# ==========================================

class InvitationsViewSet(BaseViewSet):

    queryset = Invitations.objects.select_related(
        'id_inscription__id_participant',
        'id_inscription__id_formation',
    ).order_by('-id_invitation')

    serializer_class = InvitationsSerializer

    search_fields = [
        'id_inscription__id_participant__nom_complet',
        'id_inscription__id_formation__nom_formation',
    ]

    filterset_fields = [
        'id_inscription',
        'statut_envoi',
    ]

    ordering_fields = [
        'date_envoi',
        'tentatives',
    ]


# ==========================================
# 9. POINTAGES
# ==========================================

class PointagesViewSet(BaseViewSet):

    queryset = Pointages.objects.select_related(
        'id_participant',
        'id_formation',
    ).order_by('id_participant__nom_complet')

    serializer_class = PointagesSerializer

    search_fields = [
        'id_participant__nom_complet',
        'id_participant__matricule',
        'id_formation__nom_formation',
    ]

    filterset_fields = [
        'id_participant',
        'id_formation',
        'resto',
        'session',
        'entree_cci',
    ]

    ordering_fields = [
        'nb_passages_resto',
        'nb_presences_salle',
        'id_participant__nom_complet',
    ]


# ==========================================
# 10. DASHBOARD
# ==========================================

@extend_schema(
    tags=['Dashboard'],
    summary='Consulter le tableau de bord',
    description=(
        'Retourne les indicateurs globaux, les inscriptions, '
        'les présences, les prochaines sessions et '
        'les dernières inscriptions.'
    ),
    responses={200: OpenApiTypes.OBJECT},
)
@api_view(['GET'])
def dashboard(request):

    aujourd_hui = timezone.localdate()

    # ======================================
    # 1. INDICATEURS GENERAUX
    # ======================================

    indicateurs = {
        'total_participants': Participants.objects.count(),
        'total_formations': Formations.objects.count(),
        'total_formateurs': Formateurs.objects.count(),
        'total_entreprises': Entreprises.objects.count(),
        'total_salles': Salles.objects.count(),
        'total_sessions': Sessions.objects.count(),
        'total_inscriptions': Inscriptions.objects.count(),

        'sessions_aujourd_hui': Sessions.objects.filter(
            date_session=aujourd_hui
        ).count(),

        'sessions_a_venir': Sessions.objects.filter(
            date_session__gt=aujourd_hui
        ).count(),
    }

    # ======================================
    # 2. TYPES D'INSCRIPTION
    # ======================================

    types_inscription = {
        'prealable': Inscriptions.objects.filter(
            type_inscription='prealable'
        ).count(),

        'sur_place': Inscriptions.objects.filter(
            type_inscription='sur_place'
        ).count(),
    }

    # ======================================
    # 3. PRESENCES
    # ======================================

    compteurs = Pointages.objects.aggregate(
        total_passages_resto=Sum(
            'nb_passages_resto', default=0
        ),
        total_presences_salle=Sum(
            'nb_presences_salle', default=0
        ),
    )

    presences = {
        'entree_cci': Pointages.objects.filter(
            entree_cci=True
        ).count(),

        'restaurant': Pointages.objects.filter(
            resto=True
        ).count(),

        'salle': Pointages.objects.filter(
            session=True
        ).count(),

        'total_passages_resto':
            compteurs['total_passages_resto'],

        'total_presences_salle':
            compteurs['total_presences_salle'],
    }

    # ======================================
    # 4. INSCRIPTIONS PAR FORMATION
    # ======================================

    inscriptions_par_formation = list(
        Formations.objects.annotate(
            nombre_inscriptions=Count('inscriptions')
        ).values(
            'id_formation',
            'nom_formation',
            'nombre_inscriptions',
        ).order_by('-nombre_inscriptions', 'nom_formation')
    )

    # ======================================
    # 5. PROCHAINES SESSIONS
    # ======================================

    prochaines_sessions = Sessions.objects.filter(
        Q(date_session__gt=aujourd_hui)
        | Q(
            date_session=aujourd_hui,
            heure_debut__gte=timezone.localtime().time()
        )
    ).select_related(
        'id_formation',
        'id_salle',
        'id_formateur',
    ).order_by(
        'date_session',
        'heure_debut',
    )[:5]

    # ======================================
    # 6. DERNIERES INSCRIPTIONS
    # ======================================

    dernieres_inscriptions = (
        Inscriptions.objects.select_related(
            'id_participant',
            'id_formation',
        ).order_by('-date_inscription')[:5]
    )

    # ======================================
    # 7. REPONSE JSON
    # ======================================

    return Response({
        'indicateurs': indicateurs,
        'types_inscription': types_inscription,
        'presences': presences,

        'inscriptions_par_formation':
            inscriptions_par_formation,

        'prochaines_sessions':
            SessionsSerializer(
                prochaines_sessions,
                many=True
            ).data,

        'dernieres_inscriptions':
            InscriptionsSerializer(
                dernieres_inscriptions,
                many=True
            ).data,
    })

# ==========================================
# 11. STATISTIQUES
# ==========================================

@extend_schema(
    tags=['Statistiques'],
    summary='Consulter les statistiques',
    description=(
        'Retourne les statistiques globales ou les '
        'statistiques spécifiques à une formation.'
    ),
    parameters=[
        OpenApiParameter(
            name='id_formation',
            type=OpenApiTypes.INT,
            location=OpenApiParameter.QUERY,
            required=False,
            description='Identifiant de la formation',
        ),
    ],
    responses={
        200: OpenApiTypes.OBJECT,
        400: OpenApiTypes.OBJECT,
        404: OpenApiTypes.OBJECT,
    },
)
@api_view(['GET'])
def statistiques(request):

    formations = Formations.objects.all()
    inscriptions = Inscriptions.objects.all()
    pointages = Pointages.objects.all()
    sessions = Sessions.objects.all()

    # Filtre facultatif par formation
    id_formation = request.query_params.get('id_formation')

    if id_formation is not None:
        try:
            id_formation = int(id_formation)
        except (ValueError, TypeError):
            raise ValidationError({
                'id_formation': 'Identifiant invalide.'
            })

        formations = formations.filter(pk=id_formation)

        if not formations.exists():
            return Response({
                'detail': 'Formation introuvable.'
            }, status=404)

        inscriptions = inscriptions.filter(
            id_formation_id=id_formation
        )

        pointages = pointages.filter(
            id_formation_id=id_formation
        )

        sessions = sessions.filter(
            id_formation_id=id_formation
        )

    # Fonction de calcul des pourcentages
    def pourcentage(nombre, total):
        if total == 0:
            return 0
        return round(nombre / total * 100, 2)

    # Pointages correspondant à des inscriptions
    pointages_inscrits = pointages.filter(
        id_participant__inscriptions__id_formation_id=
        models.F('id_formation_id')
    ).distinct()

    # ======================================
    # 1. INDICATEURS GENERAUX
    # ======================================

    total_inscriptions = inscriptions.count()

    total_participants = inscriptions.values(
        'id_participant'
    ).distinct().count()

    entree_cci = pointages_inscrits.filter(
        entree_cci=True
    ).count()

    restaurant = pointages_inscrits.filter(
        resto=True
    ).count()

    salle = pointages_inscrits.filter(
        session=True
    ).count()

    indicateurs = {
        'total_formations': formations.count(),
        'total_sessions': sessions.count(),
        'total_participants_inscrits': total_participants,
        'total_inscriptions': total_inscriptions,

        'inscriptions_prealables': inscriptions.filter(
            type_inscription='prealable'
        ).count(),

        'inscriptions_sur_place': inscriptions.filter(
            type_inscription='sur_place'
        ).count(),

        'presences_cci': entree_cci,
        'presences_restaurant': restaurant,
        'presences_salle': salle,

        'taux_presence_cci': pourcentage(
            entree_cci, total_inscriptions
        ),

        'taux_presence_restaurant': pourcentage(
            restaurant, total_inscriptions
        ),

        'taux_presence_salle': pourcentage(
            salle, total_inscriptions
        ),
    }

    # ======================================
    # 2. COMPTEURS DE PASSAGES
    # ======================================

    compteurs = pointages.aggregate(
        total_passages_resto=Sum(
            'nb_passages_resto', default=0
        ),

        total_presences_salle=Sum(
            'nb_presences_salle', default=0
        ),
    )

    # ======================================
    # 3. STATISTIQUES PAR FORMATION
    # ======================================

    statistiques_formations = []

    for formation in formations.order_by('nom_formation'):

        nombre_inscrits = inscriptions.filter(
            id_formation=formation
        ).count()

        presences = pointages_inscrits.filter(
            id_formation=formation
        )

        nombre_cci = presences.filter(
            entree_cci=True
        ).count()

        nombre_resto = presences.filter(
            resto=True
        ).count()

        nombre_salle = presences.filter(
            session=True
        ).count()

        statistiques_formations.append({
            'id_formation': formation.pk,
            'nom_formation': formation.nom_formation,
            'nombre_inscrits': nombre_inscrits,

            'presences_cci': nombre_cci,
            'presences_restaurant': nombre_resto,
            'presences_salle': nombre_salle,

            'taux_presence_cci': pourcentage(
                nombre_cci, nombre_inscrits
            ),

            'taux_presence_restaurant': pourcentage(
                nombre_resto, nombre_inscrits
            ),

            'taux_presence_salle': pourcentage(
                nombre_salle, nombre_inscrits
            ),
        })

    # ======================================
    # 4. REPARTITION PAR ENTREPRISE
    # ======================================

    repartition_entreprises = list(
        inscriptions.values(
            'id_participant__id_entreprise_id',
            'id_participant__id_entreprise__nom',
        ).annotate(
            nombre_inscriptions=Count('id_inscription'),
            nombre_participants=Count(
                'id_participant', distinct=True
            ),
        ).order_by('-nombre_inscriptions')
    )

    entreprises = [
        {
            'id_entreprise':
                ligne['id_participant__id_entreprise_id'],

            'nom_entreprise':
                ligne['id_participant__id_entreprise__nom']
                or 'Non renseignée',

            'nombre_inscriptions':
                ligne['nombre_inscriptions'],

            'nombre_participants':
                ligne['nombre_participants'],
        }
        for ligne in repartition_entreprises
    ]

    # ======================================
    # 5. REPONSE JSON
    # ======================================

    return Response({
        'id_formation': id_formation,
        'indicateurs': indicateurs,
        'compteurs': compteurs,
        'statistiques_formations': statistiques_formations,
        'repartition_entreprises': entreprises,
    })

