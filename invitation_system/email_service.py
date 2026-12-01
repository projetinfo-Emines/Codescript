"""
Automated SMTP Email Dispatcher module.
Constructs multipart MIME messages with HTML and text bodies,
attaches the generated PDF pass directly from memory, and handles
secure delivery over TLS/SSL with comprehensive error logging.
"""

import io
import logging
import smtplib
from email.header import Header
from email.mime.application import MIMEApplication
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.utils import formataddr, formatdate, make_msgid
from typing import Optional

from invitation_system.config import settings
from invitation_system.models import BookingItineraryDTO

logger = logging.getLogger(__name__)


class EmailDispatchError(Exception):
    """Custom exception raised when an email cannot be dispatched."""
    pass


class EmailService:
    """Production-grade SMTP email service supporting STARTTLS and SSL."""

    def __init__(
        self,
        host: Optional[str] = None,
        port: Optional[int] = None,
        username: Optional[str] = None,
        password: Optional[str] = None,
        use_tls: Optional[bool] = None,
        use_ssl: Optional[bool] = None,
        sender_name: Optional[str] = None,
        sender_email: Optional[str] = None,
    ):
        self.host = host or settings.SMTP_HOST
        self.port = port or settings.SMTP_PORT
        self.username = username or settings.SMTP_USER
        self.password = password or settings.SMTP_PASSWORD
        self.use_tls = use_tls if use_tls is not None else settings.SMTP_USE_TLS
        self.use_ssl = use_ssl if use_ssl is not None else settings.SMTP_USE_SSL
        self.sender_name = sender_name or settings.SENDER_NAME
        self.sender_email = sender_email or settings.effective_sender_email

    def build_invitation_message(
        self,
        itinerary: BookingItineraryDTO,
        pdf_bytes: io.BytesIO,
        recipient_override: Optional[str] = None,
    ) -> MIMEMultipart:
        """
        Constructs a multipart/mixed MIME message containing:
        - multipart/alternative body (Plain text fallback + Styled HTML)
        - application/pdf attachment with filename 'Pass_Invitation_{emp_id}.pdf'
        """
        emp = itinerary.employee
        form = itinerary.formation
        target_email = recipient_override or emp.email

        # 1. Root Multipart Container
        msg = MIMEMultipart("mixed")
        subject = f"Convocation & Pass d'Accès : {form.formation_name} - {emp.full_name}"
        msg["Subject"] = Header(subject, "utf-8").encode()
        msg["From"] = formataddr((str(Header(self.sender_name, "utf-8")), self.sender_email))
        msg["To"] = formataddr((str(Header(emp.full_name, "utf-8")), target_email))
        msg["Date"] = formatdate(localtime=True)
        msg["Message-ID"] = make_msgid(domain=self.host if "." in self.host else "ocp.ma")

        # 2. Alternative Content Container (Plain text + HTML)
        alt_part = MIMEMultipart("alternative")

        # Plain Text Body
        text_body = self._build_plain_text_body(itinerary)
        alt_part.attach(MIMEText(text_body, "plain", "utf-8"))

        # HTML Body
        html_body = self._build_html_body(itinerary)
        alt_part.attach(MIMEText(html_body, "html", "utf-8"))

        msg.attach(alt_part)

        # 3. PDF Attachment (Directly from in-memory BytesIO)
        pdf_bytes.seek(0)
        attachment = MIMEApplication(pdf_bytes.read(), _subtype="pdf")
        filename = f"Pass_Invitation_{emp.emp_id}.pdf"
        attachment.add_header(
            "Content-Disposition",
            "attachment",
            filename=("utf-8", "", filename),
        )
        msg.attach(attachment)

        return msg

    def send_invitation(
        self,
        itinerary: BookingItineraryDTO,
        pdf_bytes: io.BytesIO,
        dry_run: bool = False,
        recipient_override: Optional[str] = None,
    ) -> bool:
        """
        Sends the invitation email with the attached PDF.

        :param itinerary: Participant and program data DTO.
        :param pdf_bytes: In-memory PDF stream.
        :param dry_run: If True, simulates creation and skips actual SMTP network transmission.
        :param recipient_override: Optional email address to override recipient (for tests/dispatch).
        :return: True if sent successfully or simulated in dry_run mode.
        """
        recipient = recipient_override or itinerary.employee.email
        logger.info(f"Preparing invitation email for {recipient} ({itinerary.employee.full_name})...")

        msg = self.build_invitation_message(itinerary, pdf_bytes, recipient_override=recipient_override)

        if dry_run:
            logger.info(f"[DRY-RUN] Simulated email dispatch to '{recipient}'. No actual SMTP calls made.")
            return True

        # Validation of credentials prior to sending
        if not self.sender_email or not self.host:
            raise EmailDispatchError(
                "SMTP configuration incomplete. Please verify SMTP_HOST and SMTP_USER in your .env file."
            )

        try:
            if self.use_ssl or self.port == 465:
                logger.debug(f"Connecting to SMTP SSL server {self.host}:{self.port}...")
                with smtplib.SMTP_SSL(self.host, self.port, timeout=settings.SMTP_TIMEOUT_SECONDS) as server:
                    if self.username and self.password:
                        server.login(self.username, self.password)
                    server.send_message(msg)
            else:
                logger.debug(f"Connecting to SMTP server {self.host}:{self.port}...")
                with smtplib.SMTP(self.host, self.port, timeout=settings.SMTP_TIMEOUT_SECONDS) as server:
                    server.ehlo()
                    if self.use_tls:
                        logger.debug("Establishing STARTTLS encryption...")
                        server.starttls()
                        server.ehlo()
                    if self.username and self.password:
                        logger.debug(f"Authenticating as {self.username}...")
                        server.login(self.username, self.password)
                    server.send_message(msg)

            logger.info(f"Successfully dispatched invitation email to '{recipient}'.")
            return True

        except smtplib.SMTPAuthenticationError as exc:
            err_msg = f"SMTP Authentication failed for user '{self.username}': {exc}"
            logger.error(err_msg)
            raise EmailDispatchError(err_msg) from exc
        except smtplib.SMTPConnectError as exc:
            err_msg = f"Failed to connect to SMTP server '{self.host}:{self.port}': {exc}"
            logger.error(err_msg)
            raise EmailDispatchError(err_msg) from exc
        except smtplib.SMTPRecipientsRefused as exc:
            err_msg = f"Recipient '{recipient}' was refused by the mail server: {exc}"
            logger.error(err_msg)
            raise EmailDispatchError(err_msg) from exc
        except Exception as exc:
            err_msg = f"Unexpected SMTP error while sending to '{recipient}': {exc}"
            logger.error(err_msg)
            raise EmailDispatchError(err_msg) from exc

    def _build_plain_text_body(self, itinerary: BookingItineraryDTO) -> str:
        """Constructs plain text fallback email."""
        emp = itinerary.employee
        form = itinerary.formation

        sessions_lines = []
        for s in itinerary.sessions:
            sessions_lines.append(f" - {s.day_name_fr} ({s.session_date.strftime('%d/%m/%Y')}): {s.creneau} | Salle: {s.salle_name}")

        sessions_block = "\n".join(sessions_lines) if sessions_lines else "Voir planning en pièce jointe."

        return f"""Bonjour {emp.full_name},

Vous êtes officiellement convoqué(e) à la session de formation suivante :

Programme : {form.formation_name}
Statut : {emp.status_label}
Matricule / Identifiant : {emp.emp_id}

Planning de vos sessions :
{sessions_block}

Veuillez trouver ci-joint votre CONVOCATION & PASS D'ACCÈS OFFICIEL (format PDF) comportant votre QR Code nominatif.

CONSIGNES DE SÉCURITÉ & ACCÈS :
Présentez ce pass (imprimé ou sur écran de smartphone) aux 3 bornes de contrôle :
 1. Poste de garde / Entrée principale CCI
 2. Émargement à l'entrée de la Salle de Formation
 3. Accès au Restaurant d'entreprise

Code de secours du pass : {itinerary.ticket_token}

Cordialement,
Direction du Capital Humain - Groupe OCP
Centre de Compétences Industrielles (CCI)
"""

    def _build_html_body(self, itinerary: BookingItineraryDTO) -> str:
        """Constructs responsive, high-end HTML email with corporate branding."""
        emp = itinerary.employee
        form = itinerary.formation

        badge_color = "#166534" if emp.is_ocp_employee else "#334155"
        badge_bg = "#DCFCE7" if emp.is_ocp_employee else "#F1F5F9"
        badge_label = f"Collaborateur OCP (ID: {emp.ocp_id})" if emp.is_ocp_employee else "Participant Externe"

        # Build sessions HTML table
        session_rows_html = ""
        for s in itinerary.sessions:
            session_rows_html += f"""
            <tr style="border-bottom: 1px solid #E2E8F0;">
                <td style="padding: 10px 12px; font-weight: 600; color: #0F172A;">{s.day_name_fr} {s.session_date.strftime('%d/%m/%Y')}</td>
                <td style="padding: 10px 12px; color: #2563EB; font-weight: bold;">{s.creneau}</td>
                <td style="padding: 10px 12px; color: #475569;">📍 {s.salle_name}</td>
            </tr>
            """

        return f"""<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<style>
  body {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif; background-color: #F8FAFC; margin: 0; padding: 24px; color: #1E293B; }}
  .container {{ max-width: 600px; margin: 0 auto; background: #FFFFFF; border-radius: 8px; border: 1px solid #E2E8F0; overflow: hidden; }}
  .header {{ background-color: #0B2545; color: #FFFFFF; padding: 24px 28px; text-align: left; }}
  .header h1 {{ margin: 0 0 6px 0; font-size: 19px; letter-spacing: 0.5px; text-transform: uppercase; }}
  .header p {{ margin: 0; font-size: 13px; color: #94A3B8; }}
  .content {{ padding: 28px; }}
  .badge {{ display: inline-block; padding: 4px 10px; border-radius: 4px; font-size: 12px; font-weight: bold; background: {badge_bg}; color: {badge_color}; }}
  .info-box {{ background-color: #F0F9FF; border-left: 4px solid #0284C7; padding: 14px 16px; margin: 20px 0; border-radius: 0 6px 6px 0; }}
  .schedule-table {{ width: 100%; border-collapse: collapse; margin-top: 14px; font-size: 13px; }}
  .schedule-table th {{ background: #F1F5F9; color: #475569; text-align: left; padding: 8px 12px; font-size: 11px; text-transform: uppercase; }}
  .checkpoints {{ background: #FEF3C7; border: 1px solid #FCD34D; border-radius: 6px; padding: 14px 16px; margin: 24px 0; font-size: 12.5px; color: #92400E; }}
  .footer {{ background: #F8FAFC; border-top: 1px solid #E2E8F0; padding: 18px 28px; font-size: 11.5px; color: #64748B; text-align: center; }}
</style>
</head>
<body>
<div class="container">
  <div class="header">
    <h1>{settings.ORGANIZATION_NAME}</h1>
    <p>Direction du Capital Humain • {settings.CCI_CENTER_NAME}</p>
  </div>
  <div class="content">
    <p style="font-size: 15px; margin-top: 0;">Bonjour <strong>{emp.full_name}</strong>,</p>
    <p style="font-size: 13.5px; line-height: 1.5; color: #334155;">
      Nous avons le plaisir de vous confirmer votre inscription officielle au programme de formation professionnelle ci-dessous.
    </p>

    <div class="info-box">
      <div style="font-size: 11px; font-weight: bold; color: #0284C7; text-transform: uppercase;">Programme Enrôlé</div>
      <div style="font-size: 16px; font-weight: bold; color: #0F172A; margin: 2px 0 6px 0;">{form.formation_name}</div>
      <div class="badge">{badge_label}</div>
      <div style="font-size: 12px; color: #64748B; margin-top: 6px;">Identifiant d'inscription : <strong>{emp.emp_id}</strong></div>
    </div>

    <p style="font-size: 13.5px; font-weight: bold; margin-bottom: 6px; color: #0F172A;">Votre Emploi du Temps :</p>
    <table class="schedule-table">
      <thead>
        <tr>
          <th>Jour</th>
          <th>Horaire</th>
          <th>Salle</th>
        </tr>
      </thead>
      <tbody>
        {session_rows_html}
      </tbody>
    </table>

    <div class="checkpoints">
      <strong>⚠️ PASS D'ACCÈS OBLIGATOIRE EN PIÈCE JOINTE :</strong><br/>
      Veuillez télécharger et conserver le pass PDF attaché (<strong>Pass_Invitation_{emp.emp_id}.pdf</strong>).
      Son QR Code sécurisé doit être présenté à chaque passage :
      <ol style="margin: 6px 0 0 18px; padding: 0;">
        <li>Entrée Principale du CCI (Poste de sécurité)</li>
        <li>Émargement à l'accès en Salle de Formation</li>
        <li>Pointage au Restaurant d'entreprise</li>
      </ol>
      <div style="margin-top: 6px; font-size: 11px; font-family: monospace;">Token de secours : {itinerary.ticket_token}</div>
    </div>
  </div>
  <div class="footer">
    Direction du Capital Humain & Académie Industrielle • Groupe OCP<br/>
    Document généré automatiquement. Pour toute question, veuillez vous adresser au secrétariat de formation.
  </div>
</div>
</body>
</html>
"""
