"""Filtre d'alertes Google et préanalyse Excel (.xlsx) : AUCUN import métier.

Les pièces jointes restent non fiables ; leur aperçu est borné et présenté à
l'administrateur. Les inscriptions ne sont jamais modifiées par ce module.
"""
from email import policy
from email.parser import BytesParser
from email.utils import parseaddr
from io import BytesIO
from zipfile import ZipFile, BadZipFile
import re
import unicodedata

GOOGLE_ALERT_SENDERS = {'no-reply@accounts.google.com', 'security-noreply@accounts.google.com'}


def ignore_account_notification(sender):
    return parseaddr(sender)[1].casefold() in GOOGLE_ALERT_SENDERS


def is_generated_invitation(raw):
    """Empêche que nos propres envois SMTP reviennent comme demandes IA."""
    mail = BytesParser(policy=policy.default).parsebytes(raw, headersonly=True)
    return mail.get('X-UM6P-Invitation', '') == '1'


def normalize_header(value):
    text = unicodedata.normalize('NFKD', str(value or ''))
    text = ''.join(ch for ch in text if not unicodedata.combining(ch))
    key = re.sub(r'[^a-z0-9]+', '_', text.lower()).strip('_')
    return {'name': 'nom', 'nom_complet': 'nom', 'participant': 'nom',
            'id': 'matricule', 'identifiant': 'matricule',
            'e_mail': 'email', 'mail': 'email',
            'date_session': 'date', 'date_formation': 'date',
            'horaire': 'creneau'}.get(key, key)


def text_cell(value):
    if value is None:
        return ''
    if hasattr(value, 'isoformat'):
        return value.isoformat()[:50]
    return str(value).replace('\n', ' ').replace('\r', ' ').strip()[:120]


def inspect_xlsx(name, content):
    """Ne lit que 200 lignes, 30 colonnes et 5 exemples (sans importer)."""
    result = {'fichier': name[:120], 'statut': 'a_verifier', 'lignes_examinees': 0,
              'colonnes_reconnues': [], 'colonnes_manquantes': [],
              'erreurs': [], 'apercu': [], 'lignes_import': [], 'analyse_partielle': False,
              'import_effectue': False}
    if not name.casefold().endswith('.xlsx'):
        result['erreurs'].append('Format .xls non pris en charge : convertir en .xlsx.')
        return result
    if len(content) > 750_000:
        result['erreurs'].append('Fichier trop volumineux (limite de préanalyse : 750 Ko).')
        return result
    try:
        with ZipFile(BytesIO(content)) as archive:
            if sum(m.file_size for m in archive.infolist()) > 12_000_000:
                result['erreurs'].append('Classeur trop volumineux après décompression.')
                return result
    except (BadZipFile, OSError, ValueError):
        result['erreurs'].append('Le contenu ne constitue pas un classeur Excel valide.')
        return result
    try:
        from openpyxl import load_workbook
    except ImportError:
        result['erreurs'].append('Installer openpyxl dans le venv Django pour lire .xlsx.')
        return result
    workbook = None
    try:
        workbook = load_workbook(BytesIO(content), read_only=True, data_only=True)
        rows = workbook.active.iter_rows(max_col=30, values_only=True)
        header = next(rows, None)
        if header is None:
            result['erreurs'].append('Classeur vide.')
            return result
        names = [normalize_header(cell) for cell in header]
        positions = {key: names.index(key) for key in ('nom', 'matricule', 'email', 'date', 'creneau') if key in names}
        result['colonnes_reconnues'] = list(positions)
        result['colonnes_manquantes'] = [key for key in ('nom', 'email') if key not in positions]
        if result['colonnes_manquantes']:
            result['erreurs'].append('Colonnes indispensables manquantes : '+', '.join(result['colonnes_manquantes']))
        empty = duplicates = 0
        addresses = set()
        for index, row in enumerate(rows):
            if index >= 200:
                result['analyse_partielle'] = True
                break
            if not any(str(v).strip() for v in row if v is not None):
                continue
            result['lignes_examinees'] += 1
            record = {key: text_cell(row[pos] if pos < len(row) else None) for key, pos in positions.items()}
            if (('nom' in record and not record['nom']) or ('email' in record and not record['email'])):
                empty += 1
            address = record.get('email', '').casefold()
            if address:
                if address in addresses:
                    duplicates += 1
                addresses.add(address)
            # Snapshot limité à 200 lignes, conservé en base pour permettre une
            # validation ultérieure sans se fier à un simple aperçu de 5 lignes.
            result['lignes_import'].append(record)
            if len(result['apercu']) < 5:
                result['apercu'].append(record)
        if empty:
            result['erreurs'].append(f'{empty} ligne(s) sans nom ou e-mail.')
        if duplicates:
            result['erreurs'].append(f'{duplicates} adresse(s) e-mail en double.')
        if result['lignes_examinees'] == 0:
            result['erreurs'].append('Aucun participant dans la feuille Excel.')
        if result['analyse_partielle']:
            result['erreurs'].append('Plus de 200 lignes : vérification complète nécessaire.')
        result['statut'] = 'a_corriger' if result['erreurs'] else 'pret_pour_verification'
    except (OSError, ValueError, KeyError, TypeError, BadZipFile) as exc:
        result['erreurs'].append('Erreur de lecture Excel : ' + type(exc).__name__)
    finally:
        if workbook is not None:
            workbook.close()
    return result


def inspect_email_documents(raw):
    mail = BytesParser(policy=policy.default).parsebytes(raw)
    documents = []
    for part in mail.walk():
        name = part.get_filename() or ''
        if part.get_content_disposition() != 'attachment' or not name.casefold().endswith(('.xlsx', '.xls')):
            continue
        if len(documents) >= 3:
            break
        try:
            content = part.get_payload(decode=True)
            if not isinstance(content, bytes):
                raise ValueError('Pièce jointe non décodable')
            documents.append(inspect_xlsx(name, content))
        except (ValueError, TypeError, OSError) as exc:
            documents.append({'fichier': name[:120], 'statut': 'a_verifier',
                              'erreurs': ['Pièce jointe illisible : ' + type(exc).__name__],
                              'apercu': [], 'import_effectue': False})
    return documents
