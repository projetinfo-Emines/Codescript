"""Génère un e-mail .eml avec Excel valide adapté à une session EXISTANTE.

Aucun participant créé, aucune invitation envoyée par cette commande.
L'alias Gmail +um6ptest reçoit les vraies invitations seulement après autorisation.
"""
import os
from datetime import date
from email.message import EmailMessage
from io import BytesIO
from pathlib import Path
from uuid import uuid4
from django.core.management.base import BaseCommand, CommandError
from formations.models import Sessions


class Command(BaseCommand):
    help = 'Prépare un vrai scénario de test Excel aligné sur les sessions PostgreSQL.'

    def add_arguments(self, parser):
        parser.add_argument('--sortie', default='agent_inbox/test_envoi_approbation.eml')

    def handle(self, *args, **opts):
        account = (os.getenv('EMAIL_ACCOUNT') or '').strip().lower()
        if not account.endswith('@gmail.com'):
            raise CommandError('Utiliser EMAIL_ACCOUNT Gmail dédié dans backend/.env pour tester avec un alias +um6ptest.')
        try:
            from openpyxl import Workbook
        except ImportError as exc:
            raise CommandError('Installer openpyxl dans le venv Django.') from exc
        future = Sessions.objects.select_related('id_formation').filter(
            date_session__gte=date.today()).order_by('date_session','heure_debut').first()
        session = future or Sessions.objects.select_related('id_formation').order_by('-date_session','-heure_debut').first()
        if session is None:
            raise CommandError('Aucune session dans PostgreSQL : planifier une formation avant ce test.')
        local, domain = account.split('@', 1)
        alias = local + '+um6ptest@' + domain
        suffix = uuid4().hex[:10].upper()
        wb = Workbook()
        sheet = wb.active
        sheet.title = 'Participants'
        sheet.append(['nom', 'matricule', 'email', 'date', 'creneau'])
        sheet.append(['Participant Test UM6P', 'TEST-INV-'+suffix, alias,
            session.date_session.isoformat(),
            f'{session.heure_debut:%H:%M}-{session.heure_fin:%H:%M}'])
        out = BytesIO()
        wb.save(out)
        mail = EmailMessage()
        mail['From'] = 'organisateur@example.test'
        mail['To'] = account
        mail['Subject'] = 'Liste participants test - '+session.id_formation.nom_formation
        mail.set_content('Bonjour, merci de préparer cette invitation de test.\n'
            'La validation doit être effectuée par un administrateur de la plateforme.')
        mail.add_attachment(out.getvalue(), maintype='application',
            subtype='vnd.openxmlformats-officedocument.spreadsheetml.sheet',
            filename='test_approbation.xlsx')
        target = Path(opts['sortie'])
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(mail.as_bytes())
        self.stdout.write(f'Fichier généré : {target.resolve()}')
        self.stdout.write(f'Formation à sélectionner sur le site : {session.id_formation.nom_formation} (ID {session.id_formation_id})')
        self.stdout.write(f'Session : {session.date_session.isoformat()} {session.heure_debut:%H:%M}-{session.heure_fin:%H:%M}')
        self.stdout.write('Destinataire de test : alias Gmail +um6ptest du compte de l’agent.')
        if not future:
            self.stdout.write(self.style.WARNING('La session sélectionnée est passée : ce test porte sur le fonctionnement technique.'))
        self.stdout.write('Aucune modification PostgreSQL ni envoi SMTP effectué.')
