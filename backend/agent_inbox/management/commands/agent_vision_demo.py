"""Démo sans photographie : crée une demande Vision simulée dans la boîte agents.

Par défaut simulation seule. --apply crée un message AgentMessage, aucun pointage.
"""
from uuid import uuid4

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from agent_inbox.models import AgentMessage
from agent_inbox.views import event
from agent_inbox.vision_bridge import build_vision_cases
from formations.models import Formations, Participants


class Command(BaseCommand):
    help = 'Teste la boîte de réception Vision sans modifier les pointages.'

    def add_arguments(self, parser):
        parser.add_argument('--apply', action='store_true', help='Enregistrer un message DEMO Vision.')

    def handle(self, *args, **options):
        p = Participants.objects.order_by('id_participant').first()
        f = Formations.objects.order_by('id_formation').first()
        if not p or not f:
            raise CommandError('Ajoutez d’abord au moins un participant et une formation.')
        candidates = list(Participants.objects.values(
            'id_participant', 'nom_complet', 'matricule')[:1500])
        scan_id = 'demo_' + uuid4().hex[:16]
        scan_payload = {
            'scan_id': scan_id,
            'id_formation': f.id_formation,
            'target_field': 'session',
            'recognized': [{
                'id_participant': p.id_participant,
                'extracted_text': p.nom_complet,
                'uncertain': True,
                'match_score': 83.0,
                'is_signed': True,
            }],
            'unmatched': [],
        }
        cases = build_vision_cases(scan_payload, candidates, f.nom_formation)
        if not cases:
            raise CommandError('Impossible de préparer le cas de démonstration.')
        case = cases[0]
        case['subject'] = '[TEST Vision] ' + case['subject']
        case['analysis'] = ('DÉMONSTRATION (OCR simulé, pas une vraie photo). '
                            + case['analysis'])
        case['context']['simulation'] = True
        self.stdout.write(f"DÉMO : {p.nom_complet} / {f.nom_formation} — "
                          f"{len(case['context']['candidates'])} candidat(s).")
        if not options['apply']:
            self.stdout.write('SIMULATION : aucun message créé. Pour voir le cas, ajouter --apply.')
            return
        external_id = case.pop('external_id')
        with transaction.atomic():
            m = AgentMessage.objects.create(external_id=external_id, **case)
            event(m, 'vision', 'reception', 'DEMO : aucun scan réel, aucun pointage.')
            m.save(update_fields=['events', 'updated_at'])
        self.stdout.write(self.style.SUCCESS(
            f'Créé : message Vision de démonstration #{m.pk}. Aucun pointage modifié.'))
