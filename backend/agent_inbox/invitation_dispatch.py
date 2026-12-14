"""Invitations approuvees avec le modele ORIGINAL du collegue.

La mise en page PDF et le corps HTML des invitations ne sont pas recrees ici :
ils proviennent exclusivement de invitation_system/pdf_generator.py et
invitation_system/email_service.py du depot UM6P. Les QR contiennent
exactement inscriptions.token_qr pour le scanner FastAPI.

Aucun envoi n'est declenche par le LLM, la lecture IMAP ou le clic React seul.
"""
from contextlib import contextmanager
from datetime import date, timedelta
from pathlib import Path
from xml.sax.saxutils import escape
import os
import smtplib
import ssl
import sys
from django.db.models import F
from django.utils import timezone
from formations.models import Invitations


def _modules_du_collegue():
    """Rend le module original accessible depuis le backend Django.

    manage.py s'execute dans backend/ alors que invitation_system/ se trouve
    a la racine du depot. On NE modifie PAS le code de l'ami.
    """
    racine = Path(__file__).resolve().parents[2]
    generateur = racine / 'invitation_system' / 'pdf_generator.py'
    if not generateur.is_file():
        raise RuntimeError(
            'Modele PDF du collegue introuvable : conserver le dossier '
            'UM6P_WEB/invitation_system (avec son logo assets/um6p_logo.png).'
        )
    if str(racine) not in sys.path:
        sys.path.insert(0, str(racine))
    try:
        from invitation_system.pdf_generator import InvitationPDFGenerator
        from invitation_system.email_service import EmailService
        from invitation_system.models import (
            BookingItineraryDTO, EmployeeDTO, FormationDTO, SessionDTO,
        )
    except ImportError as exc:
        raise RuntimeError(
            'Dependance du modele original absente du venv Django. '
            'Verifier reportlab, qrcode, Pillow, pydantic, '
            'pydantic-settings et SQLAlchemy.'
        ) from exc
    return (InvitationPDFGenerator, EmailService,
            BookingItineraryDTO, EmployeeDTO, FormationDTO, SessionDTO)


def _itinerary(participant, formation, inscription, session_date, creneau):
    """Convertit les modeles Django actuels vers les DTOs utilises par l'ami.

    L'original dessine un calendrier hebdomadaire lundi-samedi. On affiche
    les sessions de la semaine de la date approuvee, pas celles d'une autre
    semaine dans les memes colonnes. Aucune donnee n'est modifiee.
    """
    from formations.models import Sessions

    (InvitationPDFGenerator, EmailService, BookingItineraryDTO,
     EmployeeDTO, FormationDTO, SessionDTO) = _modules_du_collegue()

    if not inscription.token_qr:
        raise RuntimeError('Inscription sans token_qr : invitation impossible.')
    try:
        date_cible = date.fromisoformat(str(session_date))
    except ValueError as exc:
        raise RuntimeError('Date de session non valide pour le pass.') from exc
    if date_cible.weekday() == 6:
        raise RuntimeError('Le modele du collegue ne comporte pas de colonne dimanche.')

    debut_semaine = date_cible - timedelta(days=date_cible.weekday())
    fin_semaine = debut_semaine + timedelta(days=5)
    sessions = list(
        Sessions.objects.select_related('id_salle', 'id_formateur')
        .filter(id_formation=formation, date_session__range=(debut_semaine, fin_semaine))
        .order_by('date_session', 'heure_debut', 'pk')
    )
    if not sessions:
        raise RuntimeError('Aucune seance pour cette formation pendant la semaine approuvee.')
    # Se proteger contre une discordance entre Excel et formation : la date et
    # les heures approuvees doivent vraiment exister dans le calendrier PDF.
    heures_cible = str(creneau or '').replace(' ', '')
    if not any(
        s.date_session == date_cible
        and f'{s.heure_debut:%H:%M}-{s.heure_fin:%H:%M}' == heures_cible
        for s in sessions
    ):
        raise RuntimeError('Le creneau approuve ne correspond plus aux sessions de la formation.')

    # Paragraph (ReportLab) interprete les balises XML. Escaper les champs
    # affiches pour qu'un nom ou une description ne puisse modifier le style.
    def propre(value):
        return escape(str(value or '').replace('\n', ' ').replace('\r', ' '))

    entreprise = getattr(participant, 'id_entreprise', None)
    nom_entreprise = str(getattr(entreprise, 'nom', '') or '').strip().upper()
    statut_ocp = (nom_entreprise == 'OCP' or nom_entreprise.startswith('OCP '))
    employee = EmployeeDTO(
        emp_id=str(participant.matricule or f'UM6P-{participant.pk}'),
        full_name=propre(participant.nom_complet),
        email=str(participant.email or ''),
        ocp_id=str(participant.matricule) if statut_ocp and participant.matricule else None,
    )
    program = FormationDTO(
        formation_id=formation.pk,
        formation_name=propre(formation.nom_formation),
        description=propre(formation.description or ''),
    )
    creneaux = [
        SessionDTO(
            session_id=s.pk,
            session_date=s.date_session,
            creneau=f'{s.heure_debut:%H:%M} - {s.heure_fin:%H:%M}',
            salle_name=propre(s.id_salle.nom_salle),
            formateur_name=propre(s.id_formateur.nom_complet),
        )
        for s in sessions
    ]
    return BookingItineraryDTO(
        booking_id=inscription.pk,
        employee=employee,
        formation=program,
        ticket_token=str(inscription.token_qr),
        sessions=creneaux,
    )


def build_pass_pdf(participant, formation, inscription, session_date, creneau):
    """Renvoie les octets du PDF ORIGINAL (logo, QR, emploi du temps)."""
    pdf_gen, *_ = _modules_du_collegue()
    return pdf_gen(_itinerary(participant, formation, inscription,
                              session_date, creneau)).generate().getvalue()


def smtp_config():
    username = (os.getenv('SMTP_USER') or os.getenv('EMAIL_ACCOUNT') or '').strip()
    password = (os.getenv('SMTP_PASSWORD') or os.getenv('EMAIL_PASSWORD') or '').strip()
    if not username or not password:
        raise RuntimeError('SMTP_USER/SMTP_PASSWORD (ou EMAIL_ACCOUNT/EMAIL_PASSWORD) absents de backend/.env.')
    return username, password


@contextmanager
def smtp_authenticated():
    username, password = smtp_config()
    host = os.getenv('SMTP_HOST', 'smtp.gmail.com')
    port = int(os.getenv('SMTP_PORT', '587'))
    with smtplib.SMTP(host, port, timeout=25) as server:
        server.ehlo()
        server.starttls(context=ssl.create_default_context())
        server.ehlo()
        server.login(username, password)
        yield server


def deliver_approved(message, formation, rows, id_invitations, server):
    """Utilise les PDF ET les emails HTML originaux du collegue.

    Un envoi SMTP peut avoir reussi avant qu'un crash soit constate : en cas
    d'incertitude, ne pas rejouer le message sans controle administratif.
    """
    pdf_generator, EmailService, *_ = _modules_du_collegue()
    username, password = smtp_config()
    email_service = EmailService(
        host=os.getenv('SMTP_HOST', 'smtp.gmail.com'),
        port=int(os.getenv('SMTP_PORT', '587')),
        username=username, password=password,
        sender_email=username,
    )
    errors, sent, skipped = [], 0, 0
    for row, invitation_id in zip(rows, id_invitations):
        inv = Invitations.objects.select_related(
            'id_inscription__id_participant',
            'id_inscription__id_formation',
        ).get(pk=invitation_id)
        if inv.statut_envoi == 'envoyee':
            skipped += 1
            continue
        inscription = inv.id_inscription
        participant = inscription.id_participant
        try:
            itinerary = _itinerary(
                participant, formation, inscription, row['date'], row['creneau']
            )
            pdf_buffer = pdf_generator(itinerary).generate()
            email = email_service.build_invitation_message(itinerary, pdf_buffer)
            email['X-UM6P-Invitation'] = '1'  # Evite une boucle dans le lecteur IMAP.
            server.send_message(email)
            Invitations.objects.filter(pk=inv.pk).update(
                statut_envoi='envoyee', date_envoi=timezone.now(),
                tentatives=F('tentatives') + 1, erreur_envoi='',
            )
            sent += 1
        except Exception as exc:
            # Ne jamais enregistrer de secrets SMTP dans les journaux ni la BD.
            Invitations.objects.filter(pk=inv.pk).update(
                statut_envoi='echec', tentatives=F('tentatives') + 1,
                erreur_envoi=type(exc).__name__,
            )
            errors.append(f'Invitation n° {inv.pk} : {type(exc).__name__}')
    return {'envoyes': sent, 'deja_envoyes': skipped, 'erreurs': errors}
