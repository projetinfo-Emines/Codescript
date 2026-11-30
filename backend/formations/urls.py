
from rest_framework.routers import DefaultRouter
from django.urls import path
from .views import dashboard, statistiques

from .views import (
    EntreprisesViewSet,
    ParticipantsViewSet,
    FormationsViewSet,
    FormateursViewSet,
    SallesViewSet,
    SessionsViewSet,
    InscriptionsViewSet,
    InvitationsViewSet,
    PointagesViewSet,
)

router = DefaultRouter()

router.register('entreprises', EntreprisesViewSet)
router.register('participants', ParticipantsViewSet)
router.register('formations', FormationsViewSet)
router.register('formateurs', FormateursViewSet)
router.register('salles', SallesViewSet)
router.register('sessions', SessionsViewSet)
router.register('inscriptions', InscriptionsViewSet)
router.register('invitations', InvitationsViewSet)
router.register('pointages', PointagesViewSet)

urlpatterns = [
    path('dashboard/', dashboard, name='dashboard'),
    path('statistiques/', statistiques, name='statistiques'),
] + router.urls
