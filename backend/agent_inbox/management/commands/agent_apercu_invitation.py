"""Produit un apercu PDF avec le generateur ORIGINAL de invitation_system/.

Commande de lecture seule : ne cree aucune inscription, ne change aucun
statut d'invitation et n'envoie aucun e-mail.
"""
from pathlib import Path
from django.core.management.base import BaseCommand, CommandError
from formations.models import Inscriptions, Sessions
from agent_inbox.invitation_dispatch import build_pass_pdf


class Command(BaseCommand):
    help = 'Exporte un PDF de controle avec le modele original du collegue, sans envoi ni ecriture metier.'

    def add_arguments(self, parser):
        parser.add_argument('--id-inscription', type=int)
        parser.add_argument('--sortie', default='agent_inbox/apercu_modele_collegue.pdf')

    def handle(self, *args, **options):
        qs = Inscriptions.objects.select_related('id_participant', 'id_formation').filter(
            token_qr__isnull=False,
        ).exclude(token_qr='').order_by('pk')
        if options['id_inscription']:
            qs = qs.filter(pk=options['id_inscription'])

        choisie = None
        session = None
        for candidate in qs[:300]:
            possible = Sessions.objects.filter(
                id_formation=candidate.id_formation,
            ).order_by('date_session', 'heure_debut')
            for item in possible:
                if item.date_session.weekday() < 6:
                    choisie, session = candidate, item
                    break
            if choisie:
                break
        if not choisie:
            raise CommandError('Aucune inscription avec QR et session lundi-samedi disponible.')

        try:
            pdf = build_pass_pdf(
                choisie.id_participant,
                choisie.id_formation,
                choisie,
                session.date_session.isoformat(),
                f'{session.heure_debut:%H:%M}-{session.heure_fin:%H:%M}',
            )
        except Exception as exc:
            raise CommandError(f'Apercu non genere : {type(exc).__name__} : {exc}') from exc
        dest = Path(options['sortie'])
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(pdf)
        self.stdout.write(f'Modele original utilise : UM6P_WEB/invitation_system/pdf_generator.py')
        self.stdout.write(f'Apercu PDF : {dest.resolve()}')
        self.stdout.write(f'Inscription n° {choisie.pk} - {choisie.id_formation.nom_formation}')
        self.stdout.write('Aucune inscription modifiee ; aucun e-mail envoye.')
