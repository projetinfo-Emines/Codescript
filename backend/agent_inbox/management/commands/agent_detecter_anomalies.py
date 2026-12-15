"""Signale les incohérences sans modifier les pointages ou inscriptions."""
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from agent_inbox.anomaly_detection import iterer_anomalies
from agent_inbox.models import AgentMessage


class Command(BaseCommand):
    help = ('Détecte les incohérences de pointage : simulation par défaut. '
            '--apply enregistre les nouveaux messages uniquement.')

    def add_arguments(self, parser):
        parser.add_argument('--apply', action='store_true', help='Créer les alertes en base.')
        parser.add_argument('--formation', type=int, help='Limiter à une formation (ID).')
        parser.add_argument('--limit', type=int, default=20,
                            help='Nombre maximum de signalements examinés (défaut 20).')

    def handle(self, *args, **options):
        limit = options['limit']
        if limit < 1 or limit > 500:
            raise CommandError('--limit doit être compris entre 1 et 500.')
        if options['formation'] is not None and options['formation'] < 1:
            raise CommandError('--formation doit être un identifiant positif.')

        total = 0
        created = 0
        existing = 0
        for anomaly in iterer_anomalies(options['formation']):
            if total >= limit:
                break
            total += 1
            if not options['apply']:
                self.stdout.write(f'SIMULATION : {anomaly.subject} | {anomaly.external_id}')
                continue
            with transaction.atomic():
                m, is_created = AgentMessage.objects.get_or_create(
                    external_id=anomaly.external_id,
                    defaults={
                        'agent': 'service',
                        'agent_label': 'Service des pointages',
                        'sender': 'Contrôle automatique PostgreSQL',
                        'subject': anomaly.subject,
                        'category': 'pointage',
                        'category_label': 'Pointage',
                        'status': 'nouveau',
                        'body': anomaly.body,
                        'analysis': anomaly.analysis,
                        'proposed_action': anomaly.proposed_action,
                        'action_code': 'verifier_pointage',
                        'context': anomaly.context,
                        'events': [{
                            'id': 1,
                            'actor': 'service',
                            'action': 'reception',
                            'detail': 'Anomalie détectée automatiquement ; aucune correction appliquée.',
                            'created_at': timezone.now().isoformat(),
                        }],
                    },
                )
            if is_created:
                created += 1
                self.stdout.write(self.style.SUCCESS(f'Créé : message #{m.id} — {m.subject}'))
            else:
                existing += 1
                self.stdout.write(f'Déjà enregistré : message #{m.id} — {m.subject}')

        if not options['apply']:
            self.stdout.write(self.style.SUCCESS(
                f'SIMULATION terminée : {total} signalement(s) examiné(s), aucune écriture.'
            ))
        else:
            self.stdout.write(self.style.SUCCESS(
                f'Terminé : {created} nouveau(x), {existing} déjà présent(s). '
                'Aucun pointage ni aucune inscription modifié.'
            ))
        if total == limit:
            self.stdout.write('Limite atteinte : augmenter --limit pour examiner davantage de cas.')
