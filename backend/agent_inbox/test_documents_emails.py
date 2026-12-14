"""Tests sans données PostgreSQL : filtrage et inspection Excel locale."""
from io import BytesIO
from unittest import skipIf
from django.test import SimpleTestCase
from email.message import EmailMessage

from .email_documents import ignore_account_notification, inspect_email_documents, inspect_xlsx

try:
    import openpyxl
except ImportError:
    openpyxl = None


class FiltresEmailsTests(SimpleTestCase):
    def test_alerte_securite_google_ignoree(self):
        self.assertTrue(ignore_account_notification('Google <no-reply@accounts.google.com>'))
        self.assertFalse(ignore_account_notification('inscriptions@um6p.ma'))
        self.assertFalse(ignore_account_notification('participant@gmail.com'))

    def test_xls_ancien_format_rejete_sans_import(self):
        result = inspect_xlsx('participants.xls', b'not an excel')
        self.assertEqual(result['statut'], 'a_verifier')
        self.assertFalse(result['import_effectue'])

    @skipIf(openpyxl is None, 'openpyxl non installé')
    def test_lit_xlsx_et_detecte_doublon(self):
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.append(['name','id','date','creneau','email'])
        ws.append(['Amina','A-01','2026-12-20','Matin','amina@example.test'])
        ws.append(['Amine','A-02','2026-12-20','Matin','amina@example.test'])
        file = BytesIO()
        wb.save(file)
        result = inspect_xlsx('liste.xlsx', file.getvalue())
        self.assertEqual(result['lignes_examinees'], 2)
        self.assertIn('nom', result['colonnes_reconnues'])
        self.assertIn('email', result['colonnes_reconnues'])
        self.assertEqual(result['statut'], 'a_corriger')
        self.assertTrue(any('double' in error for error in result['erreurs']))
        self.assertFalse(result['import_effectue'])

        email = EmailMessage()
        email['From'] = 'formateur@example.test'
        email['To'] = 'test@example.test'
        email['Subject'] = 'Liste de participants'
        email.set_content('Liste Excel en pièce jointe.')
        email.add_attachment(file.getvalue(), maintype='application', subtype='vnd.openxmlformats-officedocument.spreadsheetml.sheet', filename='liste.xlsx')
        reports = inspect_email_documents(email.as_bytes())
        self.assertEqual(len(reports), 1)
        self.assertEqual(reports[0]['lignes_examinees'], 2)
