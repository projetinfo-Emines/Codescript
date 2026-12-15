from django.urls import path
from . import views

urlpatterns = [
    path('messages/', views.messages, name='agent-inbox-messages'),
    path('health/', views.health, name='agent-inbox-health'),
    path('formations/', views.formations_pour_import, name='agent-inbox-formations'),
    # API reservee aux processus agents, protegee par un secret distinct du JWT admin.
    path('ingest/', views.ingest, name='agent-inbox-ingest'),
    path('vision/scan/', views.ingest_vision_scan, name='agent-inbox-vision-scan'),
    path('vision/participants/', views.vision_participants, name='agent-inbox-vision-participants'),
    path('vision/decisions/', views.vision_decisions, name='agent-inbox-vision-decisions'),
    path('vision/complete/', views.vision_complete, name='agent-inbox-vision-complete'),
    path('claim/', views.claim_action, name='agent-inbox-claim'),
    path('messages/<int:message_id>/result/', views.publish_result, name='agent-inbox-result'),
    path('messages/<int:message_id>/<str:operation>/', views.message_action, name='agent-inbox-message-action'),
]
