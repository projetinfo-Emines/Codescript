"""Import approuvé d'un fichier Excel : contrôles serveur + invitations QR.

Aucune décision n'est prise par le LLM. La validation explicite de l'admin
porte sur la formation ET sur un instantané complet, contrôlé côté Django.
"""
import re
import secrets
from datetime import date, datetime
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db import transaction
from django.utils import timezone
from formations.models import Formations, Sessions, Participants, Inscriptions, Invitations

MAX_ROWS = 200
FAKE_DOMAINS = {'example.test', 'example.com', 'example.org', 'example.net'}


class PlanInvalide(ValueError):
    pass


def normalized_date(value):
    if not value:
        raise PlanInvalide('Date absente dans le fichier Excel.')
    value = str(value).strip().split('T',1)[0]
    for fmt in ('%Y-%m-%d', '%d/%m/%Y', '%d-%m-%Y'):
        try:
            return datetime.strptime(value, fmt).date()
        except ValueError:
            continue
    raise PlanInvalide(f'Date Excel invalide : {value[:50]}.')


def normalized_hours(value):
    value = str(value or '').strip()
    m = re.fullmatch(r'(\d{1,2}):(\d{2})\s*[-–—à]\s*(\d{1,2}):(\d{2})', value)
    if not m:
        raise PlanInvalide(f'Créneau invalide : {value[:45]}. Format attendu : 09:00-12:00.')
    a, b, c, d = map(int, m.groups())
    if a > 23 or c > 23 or b > 59 or d > 59 or (a,b) >= (c,d):
        raise PlanInvalide('Créneau horaire incohérent.')
    return f'{a:02d}:{b:02d}', f'{c:02d}:{d:02d}'


def get_approved_rows(message, formation_id):
    """Relit les preuves conservées, jamais un corps de mail ni une phrase du LLM."""
    if message.agent != 'lecture' or message.action_code != 'preparer_invitations_excel':
        raise PlanInvalide('Ce message n’autorise pas un import automatique. Renvoyer un nouvel Excel valide.')
    docs = (message.context or {}).get('documents_excel', [])
    if len(docs) != 1:
        raise PlanInvalide('Une seule pièce Excel par validation est autorisée.')
    doc = docs[0]
    rows = doc.get('lignes_import', [])
    if doc.get('statut') != 'pret_pour_verification' or doc.get('erreurs') or doc.get('analyse_partielle'):
        raise PlanInvalide('Fichier Excel incomplet ou comportant des anomalies.')
    if not isinstance(rows, list) or not 1 <= len(rows) <= MAX_ROWS or len(rows) != doc.get('lignes_examinees'):
        raise PlanInvalide('Instantané Excel incomplet : renvoyer la pièce jointe.')
    try:
        formation = Formations.objects.get(pk=int(formation_id))
    except (Formations.DoesNotExist, ValueError, TypeError, OverflowError):
        raise PlanInvalide('Sélectionner une formation existante dans la plateforme.')
    clean = []
    emails = set()
    matricules = set()
    for pos, row in enumerate(rows, start=2):
        if not isinstance(row, dict):
            raise PlanInvalide(f'Ligne {pos} illisible.')
        nom = str(row.get('nom') or '').strip()[:150]
        email = str(row.get('email') or '').strip().lower()[:150]
        matricule = str(row.get('matricule') or '').strip()[:50]
        if not nom or not email:
            raise PlanInvalide(f'Ligne {pos} : nom et e-mail obligatoires.')
        try:
            validate_email(email)
        except ValidationError:
            raise PlanInvalide(f'Ligne {pos} : e-mail invalide.')
        if email.rsplit('@', 1)[-1] in FAKE_DOMAINS:
            raise PlanInvalide('Adresses fictives example.* : test autorisé en simulation uniquement, pas d’import ni d’envoi.')
        if email in emails or (matricule and matricule.casefold() in matricules):
            raise PlanInvalide(f'Ligne {pos} : doublon dans le fichier Excel.')
        emails.add(email)
        if matricule:
            matricules.add(matricule.casefold())
        d = normalized_date(row.get('date'))
        debut, fin = normalized_hours(row.get('creneau'))
        session_ok = Sessions.objects.filter(
            id_formation=formation, date_session=d,
            heure_debut=debut, heure_fin=fin).exists()
        if not session_ok:
            raise PlanInvalide(f'Ligne {pos} : aucune session de « {formation.nom_formation} » le {d.isoformat()} de {debut} à {fin}.')
        known_email = Participants.objects.filter(email__iexact=email).first()
        known_id = Participants.objects.filter(matricule__iexact=matricule).first() if matricule else None
        if known_email and (known_email.nom_complet.casefold() != nom.casefold() or
                            (matricule and known_email.matricule and known_email.matricule.casefold() != matricule.casefold())):
            raise PlanInvalide(f'Ligne {pos} : identité incompatible avec le participant déjà existant.')
        if known_id and (known_id.email or '').casefold() != email:
            raise PlanInvalide(f'Ligne {pos} : ce matricule est lié à une autre adresse e-mail.')
        if known_email and known_id and known_email.pk != known_id.pk:
            raise PlanInvalide(f'Ligne {pos} : matricule et e-mail associés à deux participants distincts.')
        clean.append({'nom':nom,'email':email,'matricule':matricule,'date':d.isoformat(),
                      'creneau':f'{debut}-{fin}', 'id_participant': known_email.pk if known_email else None})
    return formation, clean


def import_approved_rows(message, formation_id):
    """Création atomique, réutilise les inscriptions et invitations déjà présentes.

    N'envoie aucun mail ; le worker gère l'envoi après commit.
    """
    with transaction.atomic():
        formation, rows = get_approved_rows(message, formation_id)
        summary = {'participants_crees':0,'inscriptions_creees':0,
                   'invitations_creees':0,'invitations_existantes':0,
                   'inscriptions_a_envoyer': []}
        for row in rows:
            person = Participants.objects.filter(email__iexact=row['email']).first()
            if person is None:
                person = Participants.objects.create(
                    nom_complet=row['nom'], email=row['email'],
                    matricule=row['matricule'] or None)
                summary['participants_crees'] += 1
            inscription, created = Inscriptions.objects.get_or_create(
                id_participant=person, id_formation=formation,
                defaults={'date_inscription':timezone.now(), 'type_inscription':'prealable',
                          'token_qr': 'UM6P-'+secrets.token_urlsafe(27)})
            summary['inscriptions_creees'] += int(created)
            if not inscription.token_qr:
                inscription.token_qr = 'UM6P-'+secrets.token_urlsafe(27)
                inscription.save(update_fields=['token_qr'])
            inv = Invitations.objects.filter(id_inscription=inscription).order_by('id_invitation').first()
            if inv is None:
                inv = Invitations.objects.create(id_inscription=inscription,
                    statut_envoi='a_envoyer', tentatives=0)
                summary['invitations_creees'] += 1
            else:
                summary['invitations_existantes'] += 1
            if inv.statut_envoi != 'envoyee':
                summary['inscriptions_a_envoyer'].append(inv.pk)
        return summary
