"""API pour superviser des propositions d'agents, sans execution implicite.

Les administrateurs utilisent le JWT Django. Les processus agents utilisent
une cle distincte (en-tete X-UM6P-Agent-Key) jamais exposee au frontend.
"""
import hmac
import re
from django.conf import settings
from django.core.cache import cache
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny, IsAdminUser
from rest_framework.response import Response
from rest_framework import status
from .models import AgentMessage
from .workflow_import import get_approved_rows, PlanInvalide
from formations.models import Formations, Participants
from .vision_bridge import build_vision_cases, VisionPayloadError

ACTIVE = {'nouveau', 'en_cours', 'reporte', 'erreur'}
VALID_AGENTS = {'lecture': 'Agent IA de lecture', 'vision': 'Agent IA Vision', 'service': 'Service des pointages'}
CATEGORIES = {'reclamation': 'Réclamation', 'planification': 'Planification', 'identite': 'Identité', 'pointage': 'Pointage', 'autre': 'Autre'}
ALLOWED_ACTIONS = {'renvoyer_invitation', 'verifier_inscription', 'examiner_conflit', 'confirmer_identite', 'verifier_pointage', 'verifier_document', 'examiner_demande', 'preparer_invitations_excel'}


def as_json(m):
    return {
        'id': m.pk, 'external_id': m.external_id, 'agent': m.agent,
        'agent_label': m.agent_label, 'sender': m.sender, 'subject': m.subject,
        'category': m.category, 'category_label': m.category_label,
        'status': m.status, 'body': m.body, 'analysis': m.analysis,
        'proposed_action': m.proposed_action, 'action_code': m.action_code,
        'context': m.context, 'events': m.events, 'decision': m.decision,
        'admin_instruction': m.admin_instruction,
        'selected_identity_id': m.selected_identity_id,
        'previous_status': m.previous_status, 'result_summary': m.result_summary,
        'created_at': m.created_at, 'updated_at': m.updated_at,
        'decided_at': m.decided_at,
    }


def event(m, actor, action, detail):
    m.events = [*(m.events or []), {
        'id': len(m.events or []) + 1,
        'actor': actor, 'action': action,
        'detail': detail, 'created_at': timezone.now().isoformat(),
    }]


def agent_authorized(request):
    configured = getattr(settings, 'AGENT_INBOX_API_KEY', '')
    provided = request.headers.get('X-UM6P-Agent-Key', '')
    return bool(configured) and bool(provided) and hmac.compare_digest(configured, provided)


def agent_denied():
    return Response({'detail': 'Clé agent absente ou invalide.'}, status=status.HTTP_403_FORBIDDEN)


@api_view(['GET'])
@permission_classes([IsAdminUser])
def messages(request):
    return Response([as_json(m) for m in AgentMessage.objects.all()[:500]])


@api_view(['GET'])
@permission_classes([IsAdminUser])
def formations_pour_import(request):
    """Liste des formations : choix EXPLICITE de l'admin pour un import Excel."""
    return Response(list(Formations.objects.order_by('nom_formation').values(
        'id_formation', 'nom_formation')[:200]))


@api_view(['GET'])
@permission_classes([IsAdminUser])
def vision_participants(request):
    """Recherche manuelle d'un participant par l'admin ; pas d'accès côté mobile."""
    term = str(request.query_params.get('q') or '').strip()
    if len(term) < 2 or len(term) > 100:
        return Response([])
    rows = (Participants.objects.filter(
        Q(nom_complet__icontains=term) | Q(matricule__icontains=term)
    ).order_by('nom_complet').values('id_participant', 'nom_complet', 'matricule')[:20])
    return Response(list(rows))


@api_view(['GET'])
@permission_classes([IsAdminUser])
def health(request):
    pending = AgentMessage.objects.filter(status__in=ACTIVE).count()
    waiting = AgentMessage.objects.filter(status='en_attente_execution').count()
    # Ne pas annoncer une connexion sans heartbeats reels des agents.
    return Response({
        'lecture': {'connected': False},
        'vision': {'connected': bool(cache.get('um6p_vision_recent_connection'))},
        'pending_messages': pending,
        'pending_jobs': waiting,
    })


@api_view(['POST'])
@permission_classes([IsAdminUser])
@transaction.atomic
def message_action(request, message_id, operation):
    m = get_object_or_404(AgentMessage.objects.select_for_update(), pk=message_id)
    if operation == 'start':
        if m.status not in {'nouveau', 'reporte', 'erreur'}:
            return Response({'detail': 'Prise en charge impossible pour ce statut.'}, status=400)
        m.status = 'en_cours'
        event(m, 'admin', 'start', 'L’administrateur prend le message en charge.')
    elif operation == 'decision':
        if m.status not in ACTIVE:
            return Response({'detail': 'La décision est déjà prise ou ce message est clos.'}, status=400)
        decision = request.data.get('decision', '')
        instruction = str(request.data.get('instruction') or '').strip()
        if decision not in {'approuver', 'modifier', 'refuser', 'reporter', 'ignorer'}:
            return Response({'detail': 'Décision invalide.'}, status=400)
        if decision == 'ignorer' and not (m.agent == 'vision' and m.category == 'identite'):
            return Response({'detail': 'Ignorer une ligne est réservé aux résultats Vision.'}, status=400)
        if decision == 'modifier' and not instruction:
            return Response({'detail': 'Une instruction est requise pour modifier.'}, status=400)
        selected_identity_id = None
        if (m.agent == 'vision' and m.category == 'identite'
                and decision in {'approuver', 'modifier'}):
            # L'admin peut rechercher une identité en dehors des trois candidats fuzzy.
            # Son choix est vérifié en base (et jamais sur une simple valeur envoyée par le navigateur).
            try:
                selected_identity_id = int(request.data.get('selected_identity_id'))
            except (TypeError, ValueError):
                return Response({'detail': 'Sélectionnez une identité à confirmer.'}, status=400)
            if selected_identity_id <= 0 or not Participants.objects.filter(
                    id_participant=selected_identity_id).exists():
                return Response({'detail': 'Participant introuvable dans la base.'}, status=400)
            candidates = (m.context or {}).get('candidates') or []
            if not any(c.get('id_participant') == selected_identity_id
                       for c in candidates if isinstance(c, dict)):
                event(m, 'admin', 'identite_recherchee',
                      f'Identité #{selected_identity_id} sélectionnée hors suggestions OCR.')
        elif m.action_code == 'confirmer_identite' and decision in {'approuver', 'modifier'}:
            candidates = (m.context or {}).get('candidates', [])
            selection = str(request.data.get('selected_identity_id') or '')
            if not any(str(c.get('id_participant')) == selection for c in candidates if isinstance(c, dict)):
                return Response({'detail': 'Sélectionnez une identité proposée.'}, status=400)
            selected_identity_id = int(selection)
        if (m.action_code == 'verifier_document' and (m.context or {}).get('documents_excel')
                and decision in {'approuver','modifier'}):
            return Response({'detail': 'Fichier non importable : corriger les anomalies ou renvoyer le fichier Excel après la mise à jour du lecteur.'}, status=400)
        if m.action_code == 'preparer_invitations_excel' and decision == 'modifier':
            return Response({'detail': 'Pour un import, refusez ou reportez puis renvoyez un Excel corrigé. Les instructions libres ne sont pas exécutées.'}, status=400)
        if m.action_code == 'preparer_invitations_excel' and decision == 'approuver':
            # Le LLM ne peut pas choisir une formation ni contourner les erreurs Excel.
            formation_id = request.data.get('id_formation')
            try:
                formation, rows = get_approved_rows(m, formation_id)
            except PlanInvalide as exc:
                return Response({'detail': str(exc)}, status=400)
            m.context = {**(m.context or {}), 'validation_administrateur': {
                'id_formation': formation.pk, 'nom_formation': formation.nom_formation,
                'nombre_lignes': len(rows), 'autorise_envoi': True,
            }}
            event(m, 'admin', 'verification_avant_approbation',
                  f'{len(rows)} ligne(s) vérifiée(s) pour la formation n°{formation.pk}.')
        m.decision = decision
        m.admin_instruction = (m.proposed_action if decision == 'approuver' else
                               'Fausse détection OCR : ligne ignorée.' if decision == 'ignorer' else instruction)
        m.selected_identity_id = selected_identity_id
        m.decided_at = timezone.now()
        m.status = ('resolu' if decision == 'ignorer' else 'refuse' if decision == 'refuser'
                    else 'reporte' if decision == 'reporter' else 'en_attente_execution')
        if decision == 'ignorer':
            m.result_summary = 'Fausse ligne OCR écartée par l’administrateur. Aucun pointage créé.'
        event(m, 'admin', 'decision', f'Décision enregistrée : {decision}. Aucune action exécutée automatiquement.')
    elif operation == 'archive':
        if m.status == 'archive' or m.status in {'en_attente_execution', 'en_cours_execution'}:
            return Response({'detail': 'Archivage impossible pour ce statut.'}, status=400)
        m.previous_status, m.status = m.status, 'archive'
        event(m, 'admin', 'archive', 'Message archivé.')
    elif operation == 'restore':
        if m.status != 'archive':
            return Response({'detail': 'Message non archivé.'}, status=400)
        m.status, m.previous_status = m.previous_status or 'nouveau', ''
        event(m, 'admin', 'restore', 'Message restauré.')
    else:
        return Response({'detail': 'Opération inconnue.'}, status=404)
    m.save()
    return Response(as_json(m))


@api_view(['POST'])
@permission_classes([AllowAny])
def ingest(request):
    """Point d'entrée pour un agent réel ; aucune action métier n'est exécutée."""
    if not agent_authorized(request):
        return agent_denied()
    agent = request.data.get('agent')
    external_id = str(request.data.get('external_id') or '').strip()
    subject = str(request.data.get('subject') or '').strip()
    category = request.data.get('category') or 'autre'
    action_code = str(request.data.get('action_code') or '')
    context = request.data.get('context') or {}
    if agent not in VALID_AGENTS or not (0 < len(external_id) <= 255) or not (0 < len(subject) <= 255):
        return Response({'detail': 'Agent, external_id ou objet invalide.'}, status=400)
    if category not in CATEGORIES or action_code not in ALLOWED_ACTIONS or not isinstance(context, dict):
        return Response({'detail': 'Catégorie, action ou contexte invalide.'}, status=400)
    text_values = {k: str(request.data.get(k) or '') for k in ('body', 'analysis', 'proposed_action', 'sender')}
    if len(text_values['sender']) > 255 or any(len(text_values[k]) > 16000 for k in ('body', 'analysis', 'proposed_action')):
        return Response({'detail': 'Message trop long.'}, status=400)
    try:
        with transaction.atomic():
            m, created = AgentMessage.objects.get_or_create(
                external_id=external_id,
                defaults={
                    'agent': agent, 'agent_label': VALID_AGENTS[agent],
                    'sender': text_values['sender'], 'subject': subject,
                    'category': category, 'category_label': CATEGORIES[category],
                    'body': text_values['body'], 'analysis': text_values['analysis'],
                    'proposed_action': text_values['proposed_action'],
                    'action_code': action_code, 'context': context,
                },
            )
            if created:
                event(m, agent, 'reception', 'Proposition reçue ; validation administrative requise.')
                m.save(update_fields=['events', 'updated_at'])
    except IntegrityError:
        m = AgentMessage.objects.get(external_id=external_id)
        created = False
    if m.agent != agent:
        return Response({'detail': 'Cet identifiant appartient à un autre agent.'}, status=409)
    return Response(as_json(m), status=201 if created else 200)


@api_view(['POST'])
@permission_classes([AllowAny])
@transaction.atomic
def claim_action(request):
    """Réserver une instruction approuvée pour l'agent qui doit l'exécuter."""
    if not agent_authorized(request):
        return agent_denied()
    agent = request.data.get('agent')
    if agent not in VALID_AGENTS:
        return Response({'detail': 'Agent inconnu.'}, status=400)
    m = (AgentMessage.objects.select_for_update(skip_locked=True)
         .filter(agent=agent, status='en_attente_execution').order_by('created_at').first())
    if m is None:
        return Response({'message': None})
    m.status = 'en_cours_execution'
    event(m, agent, 'claim', 'Instruction approuvée récupérée par l’agent.')
    m.save()
    return Response({'message': as_json(m)})


@api_view(['POST'])
@permission_classes([AllowAny])
@transaction.atomic
def publish_result(request, message_id):
    if not agent_authorized(request):
        return agent_denied()
    m = get_object_or_404(AgentMessage.objects.select_for_update(), pk=message_id)
    if m.status != 'en_cours_execution' or request.data.get('agent') != m.agent:
        return Response({'detail': 'Aucune exécution autorisée pour ce message.'}, status=400)
    outcome = request.data.get('outcome')
    summary = str(request.data.get('result_summary') or '').strip()
    if outcome not in {'success', 'error'} or not summary or len(summary) > 16000:
        return Response({'detail': 'Résultat invalide.'}, status=400)
    m.status = 'resolu' if outcome == 'success' else 'erreur'
    m.result_summary = summary
    event(m, m.agent, 'result', 'Exécution terminée : ' + outcome)
    m.save()
    return Response(as_json(m))


@api_view(['POST'])
@permission_classes([AllowAny])
def ingest_vision_scan(request):
    """Accepte les cas ambigus produits par FastAPI, sans inscrire ni pointer.

    Une clé serveur X-UM6P-Agent-Key est obligatoire.
    """
    if not agent_authorized(request):
        return agent_denied()
    try:
        data = dict(request.data)
        formation_id = int(data.get('id_formation'))
        formation = Formations.objects.filter(id_formation=formation_id).first()
        if formation is None:
            return Response({'detail': 'Formation introuvable.'}, status=404)
        participants = list(Participants.objects.values(
            'id_participant', 'nom_complet', 'matricule'))
        cases = build_vision_cases(data, participants, formation.nom_formation)
    except (ValueError, TypeError, VisionPayloadError) as exc:
        return Response({'detail': str(exc)}, status=400)

    created_count = 0
    ids = []
    for case in cases:
        external_id = case.pop('external_id')
        with transaction.atomic():
            m, created = AgentMessage.objects.get_or_create(
                external_id=external_id, defaults=case)
            if m.agent != 'vision':
                return Response({'detail': 'Conflit de source agent.'}, status=409)
            if created:
                event(m, 'vision', 'reception',
                      'Résultat OCR ambigu reçu. Aucun pointage exécuté.')
                m.save(update_fields=['events', 'updated_at'])
                created_count += 1
            ids.append(m.pk)
    cache.set('um6p_vision_recent_connection', True, timeout=300)
    return Response({
        'created': created_count,
        'already_present': len(cases) - created_count,
        'pending_ids': ids,
        'message': 'Demandes transmises à l’administrateur ; aucun pointage modifié.',
    }, status=201 if created_count else 200)


# La boite Vision se consulte depuis le serveur FastAPI, jamais depuis React.
def _vision_scan_scope(request):
    scan_id = request.data.get('scan_id')
    if not isinstance(scan_id, str) or not re.fullmatch(r'[A-Za-z0-9_-]{8,90}', scan_id):
        raise ValueError('scan_id invalide.')
    try:
        formation_id = int(request.data.get('id_formation'))
    except (ValueError, TypeError):
        raise ValueError('Formation invalide.')
    target = request.data.get('target_field')
    if formation_id <= 0 or target not in ('resto', 'session'):
        raise ValueError('Formation ou type de pointage invalide.')
    return scan_id, formation_id, target


def _vision_messages(scan_id, formation_id, target):
    prefix = f'vision:scan:{scan_id}:'
    messages_qs = AgentMessage.objects.filter(agent='vision', external_id__startswith=prefix)
    # Ne pas mélanger les contextes si une requête est mal formée.
    return [m for m in messages_qs[:100] if
            (m.context or {}).get('scan_id') == scan_id
            and (m.context or {}).get('id_formation') == formation_id
            and (m.context or {}).get('target_field') == target]


@api_view(['POST'])
@permission_classes([AllowAny])
def vision_decisions(request):
    """Renvoie les choix de l'admin pour CE scan, sans modifier le pointage."""
    if not agent_authorized(request):
        return agent_denied()
    try:
        scan_id, formation_id, target = _vision_scan_scope(request)
    except ValueError as exc:
        return Response({'detail': str(exc)}, status=400)
    decisions = []
    waiting = 0
    for m in _vision_messages(scan_id, formation_id, target):
        selected = (m.selected_identity_id if
                    m.decision in ('approuver', 'modifier') and
                    m.status in ('en_attente_execution', 'en_cours_execution', 'resolu')
                    else None)
        if selected is None and m.status not in ('refuse', 'archive', 'resolu'):
            waiting += 1
        ctx = m.context or {}
        decisions.append({
            'message_id': m.pk, 'status': m.status,
            'source_type': ctx.get('source_type'),
            'row_index': ctx.get('row_index'),
            'detected_name': ctx.get('detected_name'),
            'selected_identity_id': selected,
            'ignored': m.decision == 'ignorer' and m.status in ('resolu', 'archive'),
            'is_signed': ctx.get('is_signed') is True,
        })
    return Response({'scan_id': scan_id, 'waiting': waiting, 'decisions': decisions})


@api_view(['POST'])
@permission_classes([AllowAny])
@transaction.atomic
def vision_complete(request):
    """Clôture UNIQUEMENT les décisions approuvées dont le pointage est enregistré.

    FastAPI transmet les IDs réellement commités après db.commit().
    """
    if not agent_authorized(request):
        return agent_denied()
    try:
        scan_id, formation_id, target = _vision_scan_scope(request)
        ids = request.data.get('committed_ids')
        if not isinstance(ids, list) or len(ids) > 150:
            raise ValueError('committed_ids invalide.')
        committed = {int(v) for v in ids}
        if any(v <= 0 for v in committed):
            raise ValueError('Identifiant participant invalide.')
    except (ValueError, TypeError) as exc:
        return Response({'detail': str(exc)}, status=400)
    resolved = 0
    # select_for_update : la décision ne peut pas changer durant le retour mobile.
    for m in _vision_messages(scan_id, formation_id, target):
        if m.status not in ('en_attente_execution', 'en_cours_execution'):
            continue
        if m.decision not in ('approuver', 'modifier') or m.selected_identity_id not in committed:
            continue
        m = AgentMessage.objects.select_for_update().get(pk=m.pk)
        m.status = 'resolu'
        m.result_summary = ('Identité confirmée par l’administrateur ; '
                            f'pointage {target} du participant #{m.selected_identity_id} '
                            'confirmé sur l’application mobile.')
        event(m, 'vision', 'result', m.result_summary)
        m.save(update_fields=['status', 'result_summary', 'events', 'updated_at'])
        resolved += 1
    return Response({'resolved': resolved})
