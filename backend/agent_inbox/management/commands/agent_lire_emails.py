"""Lecture IMAP locale, sans envoi automatique et avec validation administrative.

Test reproductible sans messagerie :
    python manage.py agent_lire_emails --eml-file exemple.eml

Vraie boîte (variables .env EMAIL_ACCOUNT / EMAIL_PASSWORD) :
    python manage.py agent_lire_emails --once
"""
import hashlib
import imaplib
import os
import re
import time
from email import policy
from email.parser import BytesParser
from email.utils import parseaddr
from html import unescape

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone
from agent_inbox.models import AgentMessage
from agent_inbox.llm_tools import analyze_with_tools
from agent_inbox.email_documents import ignore_account_notification, inspect_email_documents, is_generated_invitation


def extract_email(raw):
    email = BytesParser(policy=policy.default).parsebytes(raw)
    name, addr = parseaddr(str(email.get('From', '')))
    subject = str(email.get('Subject', '(sans objet)'))[:255]
    plain = email.get_body(preferencelist=('plain',)) if email.is_multipart() else email
    try:
        body = plain.get_content() if plain else ''
    except Exception:
        body = ''
    if not isinstance(body, str):
        body = str(body)
    if not body.strip():
        html = email.get_body(preferencelist=('html',))
        try:
            body = re.sub(r'<[^>]*>', ' ', html.get_content()) if html else ''
        except Exception:
            body = ''
    body = unescape(re.sub(r'\s+', ' ', body)).strip()[:12000]
    attachments = [str(p.get_filename())[:120] for p in email.walk() if p.get_content_disposition() == 'attachment' and p.get_filename()]
    return (addr or name or str(email.get('From', ''))[:255]), subject, body, attachments[:20]


def save_email(external_id, raw):
    sender, subject, body, attachments = extract_email(raw)
    if ignore_account_notification(sender) or is_generated_invitation(raw):
        return None, False  # Alerte Google ignorée : aucun message en base.
    existing = AgentMessage.objects.filter(external_id=external_id).first()
    if existing:
        return existing, False
    documents_excel = inspect_email_documents(raw)
    category, analysis, proposed, context = analyze_with_tools(
        sender=sender, subject=subject, body=body, attachments=attachments,
        documents_excel=documents_excel)
    with transaction.atomic():
        msg, created = AgentMessage.objects.get_or_create(
            external_id=external_id,
            defaults={
                'agent': 'lecture', 'agent_label': 'Agent IA de lecture',
                'sender': sender, 'subject': subject,
                'category': category,
                'category_label': {'reclamation': 'Réclamation', 'planification': 'Planification', 'autre': 'Autre'}[category],
                'body': body + (f'\n\nPièces jointes : {", ".join(attachments)}' if attachments else ''),
                'analysis': analysis, 'proposed_action': proposed,
                'action_code': ('preparer_invitations_excel'
                    if len(documents_excel) == 1
                    and documents_excel[0].get('statut') == 'pret_pour_verification'
                    and len(documents_excel[0].get('lignes_import', [])) == documents_excel[0].get('lignes_examinees')
                    else 'verifier_document' if documents_excel else 'examiner_demande'),
                'context': context,
            },
        )
        if created:
            msg.events = [{'id': 1, 'actor': 'lecture', 'action': 'reception',
                           'detail': 'Courriel lu ; proposition en attente de validation.',
                           'created_at': timezone.now().isoformat()}]
            msg.save(update_fields=['events', 'updated_at'])
    return msg, created


class Command(BaseCommand):
    help = 'Lit les e-mails IMAP dans PostgreSQL ; ou teste un .eml sans messagerie. Aucune invitation n\'est envoyée.'

    def add_arguments(self, parser):
        parser.add_argument('--eml-file', help='Importer un courriel .eml pour tester sans boîte e-mail.')
        parser.add_argument('--once', action='store_true', help='Lire une seule fois (défaut).')
        parser.add_argument('--poll', action='store_true', help='Lire périodiquement jusqu’à Ctrl+C.')
        parser.add_argument('--interval', type=int, default=30, help='Secondes entre deux lectures (minimum 15).')

    def handle(self, *args, **options):
        filename = options.get('eml_file')
        if filename:
            try:
                with open(filename, 'rb') as stream:
                    raw = stream.read(2_000_001)
            except OSError as exc:
                raise CommandError(str(exc)) from exc
            if len(raw) > 2_000_000:
                raise CommandError('Courriel de test trop volumineux (max 2 Mo).')
            unique = 'eml-test-' + hashlib.sha256(raw).hexdigest()
            msg, created = save_email(unique, raw)
            if msg is None:
                self.stdout.write('Notification Google ignorée (aucun message enregistré).')
            else:
                self.stdout.write(f'{"Créé" if created else "Déjà présent"} : message #{msg.id} — {msg.subject}')
            return
        account = os.getenv('EMAIL_ACCOUNT', '').strip()
        password = os.getenv('EMAIL_PASSWORD', '').strip()
        if not account or not password:
            raise CommandError('Configurer EMAIL_ACCOUNT et EMAIL_PASSWORD dans backend/.env (jamais dans React).')
        interval = max(15, options['interval'])
        while True:
            self.poll(account, password)
            if not options['poll']:
                break
            try:
                time.sleep(interval)
            except KeyboardInterrupt:
                self.stdout.write('Lecture arrêtée.')
                break

    def poll(self, account, password):
        host = os.getenv('IMAP_SERVER', 'imap.gmail.com')
        port = int(os.getenv('IMAP_PORT', '993'))
        folder = os.getenv('IMAP_FOLDER', 'INBOX')
        try:
            with imaplib.IMAP4_SSL(host, port) as imap:
                imap.login(account, password)
                status, _ = imap.select(folder, readonly=True)
                if status != 'OK':
                    raise CommandError('Dossier IMAP inaccessible.')
                _, v = imap.response('UIDVALIDITY')
                validity = v[0].decode('ascii','replace') if v and v[0] else 'unknown'
                status, data = imap.uid('search', None, 'UNSEEN')
                if status != 'OK':
                    raise CommandError('Recherche IMAP impossible.')
                uids = (data[0] or b'').split()[-50:]
                count = 0
                ignored = 0
                for uid in uids:
                    uid_str = uid.decode('ascii', 'replace')
                    unique = 'imap-' + hashlib.sha256(f'{account.lower()}:{validity}:{uid_str}'.encode()).hexdigest()
                    if AgentMessage.objects.filter(external_id=unique).exists():
                        continue
                    result, parts = imap.uid('fetch', uid, '(BODY.PEEK[])')
                    if result != 'OK':
                        continue
                    raw = next((p[1] for p in parts if isinstance(p, tuple) and isinstance(p[1], bytes)), None)
                    if raw and len(raw) <= 2_000_000:
                        msg, created = save_email(unique, raw)
                        count += int(created)
                        ignored += int(msg is None)
                self.stdout.write(f'Lecture IMAP terminée : {count} nouveau(x) message(s), {ignored} alerte(s) Google ignorée(s).')
        except (imaplib.IMAP4.error, OSError) as exc:
            raise CommandError(f'Erreur IMAP : {exc}') from exc
