"""Réévaluer un ancien message IA avec les outils ORM de consultation.

Essai sans écriture :
  python manage.py agent_verifier_message --id 1 --dry-run
Mise à jour du message existant (pas de création de doublon) :
  python manage.py agent_verifier_message --id 1
"""
import json

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from agent_inbox.llm_tools import CATEGORIES, analyze_with_tools
from agent_inbox.models import AgentMessage


class Command(BaseCommand):
    help = 'Vérifie une réclamation existante via les outils ORM en lecture seule.'

    def add_arguments(self, parser):
        parser.add_argument('--id', type=int, required=True, help='ID du message IA déjà enregistré.')
        parser.add_argument('--dry-run', action='store_true', help='Affiche le résultat sans enregistrer.')

    def handle(self, *args, **options):
        try:
            msg = AgentMessage.objects.get(pk=options['id'])
        except AgentMessage.DoesNotExist as exc:
            raise CommandError('Message introuvable.') from exc
        if msg.agent != 'lecture':
            raise CommandError('Seuls les messages de l’agent de lecture sont pris en charge.')
        if msg.decision or msg.status not in {'nouveau', 'en_cours', 'erreur'}:
            raise CommandError('Une décision ou une exécution existe déjà ; analyse non modifiée.')
        original = dict(msg.context or {})
        attachments = original.get('attachments') if isinstance(original.get('attachments'), list) else []
        documents_excel = original.get('documents_excel') if isinstance(original.get('documents_excel'), list) else []
        # save_email avait ajouté cette ligne au message initial.
        body = msg.body.split('\n\nPièces jointes : ', 1)[0]
        category, analysis, proposed, context = analyze_with_tools(
            sender=msg.sender, subject=msg.subject, body=body, attachments=attachments,
            documents_excel=documents_excel)
        self.stdout.write('\nCatégorie : ' + CATEGORIES[category])
        self.stdout.write('\nAnalyse :\n' + analysis)
        self.stdout.write('\nAction proposée :\n' + proposed)
        self.stdout.write('\nCritères et preuves :\n' + json.dumps(
            context['verifications'], ensure_ascii=False, indent=2, default=str))
        if options['dry_run']:
            self.stdout.write(self.style.WARNING('\nMode test : rien n’a été enregistré.'))
            return
        with transaction.atomic():
            current = AgentMessage.objects.select_for_update().get(pk=msg.pk)
            if current.decision or current.status not in {'nouveau', 'en_cours', 'erreur'}:
                raise CommandError('Ce message a changé pendant l’analyse. Aucun écrasement.')
            current.category, current.category_label = category, CATEGORIES[category]
            current.analysis, current.proposed_action = analysis, proposed
            current.context = {**(current.context or {}), **context}
            current.events = [*(current.events or []), {
                'id': len(current.events or []) + 1, 'actor': 'lecture',
                'action': 'verification_metier',
                'detail': 'Consultation ORM en lecture seule ; aucune action métier exécutée.',
                'created_at': timezone.now().isoformat(),
            }]
            current.save(update_fields=[
                'category', 'category_label', 'analysis', 'proposed_action',
                'context', 'events', 'updated_at'])
        self.stdout.write(self.style.SUCCESS(f'Analyse du message #{msg.id} mise à jour.'))
