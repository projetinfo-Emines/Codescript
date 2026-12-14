"""Traite UNIQUEMENT les imports Excel approuvés par un administrateur Django.

D'abord : python manage.py agent_executer_invitations --once --id 7
Puis, pour un véritable envoi autorisé :
  UM6P_AUTORISER_ENVOI=OUI + --once --send --id 7
Ne lancez jamais le mode --send sur les données de test example.*.
"""
import os
import time
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone
from agent_inbox.models import AgentMessage
from agent_inbox.workflow_import import get_approved_rows, import_approved_rows, PlanInvalide
from agent_inbox.invitation_dispatch import deliver_approved, smtp_config, smtp_authenticated


class Command(BaseCommand):
    help = 'Simule ou exécute les invitations QR approuvées. Simulation par défaut.'

    def add_arguments(self, parser):
        parser.add_argument('--once', action='store_true')
        parser.add_argument('--poll', action='store_true')
        parser.add_argument('--interval', type=int, default=30)
        parser.add_argument('--id', type=int)
        parser.add_argument('--send', action='store_true',
                            help='Crée les inscriptions et envoie réellement les e-mails (garde-fou .env).')

    def handle(self, *args, **opts):
        if opts['send']:
            if os.getenv('UM6P_AUTORISER_ENVOI') != 'OUI':
                raise CommandError('Envoi BLOQUÉ : définir UM6P_AUTORISER_ENVOI=OUI dans backend/.env après test.')
            try:
                smtp_config()
                from agent_inbox.invitation_dispatch import _modules_du_collegue
                _modules_du_collegue()  # Le modele original doit etre disponible avant tout envoi.
            except (RuntimeError, ImportError) as exc:
                raise CommandError(str(exc)) from exc
        while True:
            qs = AgentMessage.objects.filter(agent='lecture', action_code='preparer_invitations_excel',
                status='en_attente_execution', decision='approuver').order_by('created_at','pk')
            if opts['id']:
                qs = qs.filter(pk=opts['id'])
            ids = list(qs.values_list('pk', flat=True)[:20])
            if not ids:
                self.stdout.write('Aucune invitation approuvée en attente.')
            for pk in ids:
                self.process(pk, send=opts['send'])
            if not opts['poll']:
                return
            try:
                time.sleep(max(opts['interval'], 15))
            except KeyboardInterrupt:
                return

    def process(self, pk, *, send):
        m = AgentMessage.objects.get(pk=pk)
        context = m.context or {}
        conf = context.get('validation_administrateur', {})
        formation_id = conf.get('id_formation')
        if not conf.get('autorise_envoi') or not formation_id:
            self.stderr.write(f'#{pk} : confirmation de formation manquante.')
            return
        try:
            formation, rows = get_approved_rows(m, formation_id)
        except PlanInvalide as exc:
            self.stderr.write(f'#{pk} : {exc}')
            return
        if not send:
            self.stdout.write(f'SIMULATION : message #{pk} : {len(rows)} ligne(s) valides, '
                f'formation « {formation.nom_formation} ». Aucune écriture ni aucun e-mail.')
            return
        # Verrou exclusif : le même message ne peut être réservé deux fois.
        with transaction.atomic():
            locked = AgentMessage.objects.select_for_update().get(pk=pk)
            if locked.status != 'en_attente_execution':
                return
            locked.status = 'en_cours_execution'
            locked.events = [*(locked.events or []), {'id':len(locked.events or [])+1,
                'actor':'lecture','action':'debut_import',
                'detail':'Traitement des inscriptions approuvées démarré.',
                'created_at':timezone.now().isoformat()}]
            locked.save(update_fields=['status','events','updated_at'])
        try:
            # Authentification SMTP avant TOUTE écriture dans les tables métier.
            from formations.models import Invitations
            with smtp_authenticated() as server:
                report = import_approved_rows(m, formation_id)
                invitation_ids = []
                for row in rows:
                    inv = Invitations.objects.filter(
                        id_inscription__id_participant__email__iexact=row['email'],
                        id_inscription__id_formation=formation).order_by('id_invitation').first()
                    if not inv:
                        raise RuntimeError('Invitation attendue introuvable après import.')
                    invitation_ids.append(inv.pk)
                delivery = deliver_approved(m, formation, rows, invitation_ids, server)
            success = not delivery['erreurs']
            summary = (f'Participants créés : {report["participants_crees"]}, '
                       f'inscriptions créées : {report["inscriptions_creees"]}, '
                       f'invitations créées : {report["invitations_creees"]}, '
                       f'e-mails envoyés : {delivery["envoyes"]}, '
                       f'déjà envoyés : {delivery["deja_envoyes"]}.')
            if delivery['erreurs']:
                summary += ' Erreurs : '+ '; '.join(delivery['erreurs'][:10])
        except Exception as exc:
            success = False
            summary = f'Traitement interrompu : {type(exc).__name__} : {str(exc)[:200]}'
        with transaction.atomic():
            locked = AgentMessage.objects.select_for_update().get(pk=pk)
            locked.status = 'resolu' if success else 'erreur'
            locked.result_summary = summary
            locked.events = [*(locked.events or []), {'id':len(locked.events or [])+1,
                'actor':'lecture','action':'resultat_envoi',
                'detail': summary[:500], 'created_at':timezone.now().isoformat()}]
            locked.save(update_fields=['status','result_summary','events','updated_at'])
        self.stdout.write(f'#{pk} : {summary}')
