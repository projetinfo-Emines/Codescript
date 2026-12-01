"""
Minimalist, Premium Institutional PDF Generation Module.
Inspired by the visual identity of UM6P (Université Mohammed VI Polytechnique).

Design Philosophy:
- Refined university aesthetic: generous white space, crisp typography, subtle geometric precision.
- Authentic UM6P logo integration preserving exact colors, clarity, and proportions.
- Restrained color palette: UM6P forest green (#1A6B48), deep charcoal (#1A202C), soft neutral grays (#F8FAFC, #E2E8F0).
- Pure white background with hairline grid lines; elimination of heavy navy blocks and excessive boxes.
- Executive single-page A4 portrait guarantee with impeccable hierarchy and readability.
"""

import io
import logging
import os
import re
from datetime import datetime
from pathlib import Path
from typing import List, Optional, Tuple

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.platypus import (
    HRFlowable,
    Image,
    KeepTogether,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from invitation_system.config import settings
from invitation_system.models import BookingItineraryDTO, SessionDTO
from invitation_system.qr_generator import QRCodeGenerator

logger = logging.getLogger(__name__)

# -----------------------------------------------------------------------------
# Color Palette - UM6P Refined Academic Identity
# -----------------------------------------------------------------------------
HEX_UM6P_GREEN = "#1A6B48"        # Signature UM6P Forest Green
HEX_UM6P_GREEN_LIGHT = "#F0F7F4"  # Soft sage tint for session slot background
HEX_UM6P_GREEN_BORDER = "#2E8B57" # Precise accent border for sessions
HEX_CHARCOAL_TITLE = "#111827"    # Deep Charcoal for primary title and name
HEX_CHARCOAL_BODY = "#2D3748"     # Legible text for details
HEX_TEXT_MUTED = "#64748B"        # Subtle slate gray for secondary labels
HEX_TEXT_FAINT = "#94A3B8"        # Soft gray for metadata and footers
HEX_HAIRLINE = "#E2E8F0"          # Ultra-light hairline divider
HEX_GRID_LINE = "#E5E7EB"         # Light timetable grid lines
HEX_SLOT_EMPTY = "#FFFFFF"        # Clean quiet white for empty hours
HEX_GRID_HEADER_BG = "#F8FAFC"    # Muted institutional header for calendar

COLOR_UM6P_GREEN = colors.HexColor(HEX_UM6P_GREEN)
COLOR_UM6P_GREEN_LIGHT = colors.HexColor(HEX_UM6P_GREEN_LIGHT)
COLOR_UM6P_GREEN_BORDER = colors.HexColor(HEX_UM6P_GREEN_BORDER)
COLOR_CHARCOAL_TITLE = colors.HexColor(HEX_CHARCOAL_TITLE)
COLOR_CHARCOAL_BODY = colors.HexColor(HEX_CHARCOAL_BODY)
COLOR_TEXT_MUTED = colors.HexColor(HEX_TEXT_MUTED)
COLOR_TEXT_FAINT = colors.HexColor(HEX_TEXT_FAINT)
COLOR_HAIRLINE = colors.HexColor(HEX_HAIRLINE)
COLOR_GRID_LINE = colors.HexColor(HEX_GRID_LINE)
COLOR_SLOT_EMPTY = colors.HexColor(HEX_SLOT_EMPTY)
COLOR_GRID_HEADER_BG = colors.HexColor(HEX_GRID_HEADER_BG)


class InvitationPDFGenerator:
    """Renders a minimalist, university-grade invitation pass and timetable."""

    HOURLY_SLOTS = [
        ("08:00 - 09:00", 8),
        ("09:00 - 10:00", 9),
        ("10:00 - 11:00", 10),
        ("11:00 - 12:00", 11),
        ("12:00 - 13:00", 12),
        ("13:00 - 14:00", 13),
        ("14:00 - 15:00", 14),
        ("15:00 - 16:00", 15),
        ("16:00 - 17:00", 16),
        ("17:00 - 18:00", 17),
        ("18:00 - 19:00", 18),
        ("19:00 - 20:00", 19),
    ]

    WEEKDAYS_FR = ["Lundi", "Mardi", "Mercredi", "Jeudi", "Vendredi", "Samedi"]

    def __init__(self, itinerary: BookingItineraryDTO):
        self.itinerary = itinerary
        self.styles = self._setup_styles()
        self.logo_path = self._resolve_logo_path()

    def _resolve_logo_path(self) -> Optional[Path]:
        """Locates the authentic high-resolution UM6P logo asset."""
        candidate_paths = [
            Path(__file__).parent / "assets" / "um6p_logo.png",
            Path("invitation_system/assets/um6p_logo.png"),
            Path("test_output/um6p_rendered.png"),
        ]
        for p in candidate_paths:
            if p.exists():
                return p.resolve()

        # Try converting from SVG if PNG not yet generated
        svg_candidates = [
            Path("generated_passes/UM6P_wordmark_(2024).svg"),
            Path(__file__).parent / "assets" / "UM6P_wordmark_(2024).svg",
        ]
        for svg_path in svg_candidates:
            if svg_path.exists():
                try:
                    import fitz
                    target_png = Path(__file__).parent / "assets" / "um6p_logo.png"
                    target_png.parent.mkdir(parents=True, exist_ok=True)
                    doc = fitz.open(svg_path)
                    pix = doc[0].get_pixmap(dpi=300, alpha=True)
                    pix.save(target_png)
                    doc.close()
                    return target_png.resolve()
                except Exception as e:
                    logger.warning(f"Could not convert SVG to PNG: {e}")

        logger.warning("UM6P logo asset not found; rendering without image.")
        return None

    def _setup_styles(self) -> dict[str, ParagraphStyle]:
        """Builds refined typographical styles with academic precision."""
        base_sheets = getSampleStyleSheet()

        return {
            "InstName": ParagraphStyle(
                "InstName",
                parent=base_sheets["Normal"],
                fontName="Helvetica-Bold",
                fontSize=8.5,
                leading=10.5,
                textColor=COLOR_CHARCOAL_TITLE,
                alignment=2,  # Right-aligned
            ),
            "InstSub": ParagraphStyle(
                "InstSub",
                parent=base_sheets["Normal"],
                fontName="Helvetica",
                fontSize=7.5,
                leading=9.5,
                textColor=COLOR_TEXT_MUTED,
                alignment=2,
            ),
            "InstRef": ParagraphStyle(
                "InstRef",
                parent=base_sheets["Normal"],
                fontName="Helvetica",
                fontSize=7,
                leading=8.5,
                textColor=COLOR_TEXT_FAINT,
                alignment=2,
            ),
            "DocMainTitle": ParagraphStyle(
                "DocMainTitle",
                parent=base_sheets["Normal"],
                fontName="Helvetica-Bold",
                fontSize=13.5,
                leading=16.5,
                textColor=COLOR_CHARCOAL_TITLE,
                alignment=1,  # Center-aligned
                spaceAfter=2,
            ),
            "DocSubTitle": ParagraphStyle(
                "DocSubTitle",
                parent=base_sheets["Normal"],
                fontName="Helvetica",
                fontSize=8.5,
                leading=11,
                textColor=COLOR_UM6P_GREEN,
                alignment=1,
            ),
            "SectionTitle": ParagraphStyle(
                "SectionTitle",
                parent=base_sheets["Normal"],
                fontName="Helvetica-Bold",
                fontSize=8.5,
                leading=11,
                textColor=COLOR_CHARCOAL_TITLE,
                textTransform="uppercase",
            ),
            "SectionSubtitle": ParagraphStyle(
                "SectionSubtitle",
                parent=base_sheets["Normal"],
                fontName="Helvetica",
                fontSize=7.5,
                leading=9.5,
                textColor=COLOR_TEXT_MUTED,
            ),
            "ParticipantName": ParagraphStyle(
                "ParticipantName",
                parent=base_sheets["Normal"],
                fontName="Helvetica-Bold",
                fontSize=13,
                leading=15,
                textColor=COLOR_CHARCOAL_TITLE,
            ),
            "StatusBadge": ParagraphStyle(
                "StatusBadge",
                parent=base_sheets["Normal"],
                fontName="Helvetica-Bold",
                fontSize=8,
                leading=10,
                textColor=COLOR_UM6P_GREEN,
            ),
            "MetaField": ParagraphStyle(
                "MetaField",
                parent=base_sheets["Normal"],
                fontName="Helvetica",
                fontSize=8,
                leading=11,
                textColor=COLOR_CHARCOAL_BODY,
            ),
            "MetaLabel": ParagraphStyle(
                "MetaLabel",
                parent=base_sheets["Normal"],
                fontName="Helvetica-Bold",
                fontSize=7,
                leading=9,
                textColor=COLOR_TEXT_MUTED,
                textTransform="uppercase",
            ),
            "ProgramTitle": ParagraphStyle(
                "ProgramTitle",
                parent=base_sheets["Normal"],
                fontName="Helvetica-Bold",
                fontSize=9.5,
                leading=12,
                textColor=COLOR_CHARCOAL_TITLE,
            ),
            "ProgramDesc": ParagraphStyle(
                "ProgramDesc",
                parent=base_sheets["Normal"],
                fontName="Helvetica",
                fontSize=7.5,
                leading=9.5,
                textColor=COLOR_TEXT_MUTED,
            ),
            "QRInstructionTitle": ParagraphStyle(
                "QRInstructionTitle",
                parent=base_sheets["Normal"],
                fontName="Helvetica-Bold",
                fontSize=6.8,
                leading=8.5,
                textColor=COLOR_CHARCOAL_TITLE,
                alignment=1,
            ),
            "QRInstructionStep": ParagraphStyle(
                "QRInstructionStep",
                parent=base_sheets["Normal"],
                fontName="Helvetica",
                fontSize=6.3,
                leading=7.8,
                textColor=COLOR_TEXT_MUTED,
                alignment=1,
            ),
            "QRPasstoken": ParagraphStyle(
                "QRPasstoken",
                parent=base_sheets["Normal"],
                fontName="Courier",
                fontSize=6,
                leading=7.5,
                textColor=COLOR_TEXT_FAINT,
                alignment=1,
            ),
            "GridHeader": ParagraphStyle(
                "GridHeader",
                parent=base_sheets["Normal"],
                fontName="Helvetica-Bold",
                fontSize=7.2,
                leading=9,
                textColor=COLOR_CHARCOAL_TITLE,
                alignment=1,
            ),
            "GridTimeSlot": ParagraphStyle(
                "GridTimeSlot",
                parent=base_sheets["Normal"],
                fontName="Helvetica",
                fontSize=6.2,
                leading=7.5,
                textColor=COLOR_TEXT_MUTED,
                alignment=1,
            ),
            "SessionName": ParagraphStyle(
                "SessionName",
                parent=base_sheets["Normal"],
                fontName="Helvetica-Bold",
                fontSize=6.5,
                leading=8,
                textColor=COLOR_CHARCOAL_TITLE,
                alignment=1,
            ),
            "SessionDetail": ParagraphStyle(
                "SessionDetail",
                parent=base_sheets["Normal"],
                fontName="Helvetica",
                fontSize=5.8,
                leading=7.2,
                textColor=COLOR_TEXT_MUTED,
                alignment=1,
            ),
            "FooterNotice": ParagraphStyle(
                "FooterNotice",
                parent=base_sheets["Normal"],
                fontName="Helvetica",
                fontSize=6.3,
                leading=8.2,
                textColor=COLOR_TEXT_MUTED,
                alignment=1,
            ),
        }

    def generate(self) -> io.BytesIO:
        """
        Compiles the minimalist UM6P-inspired invitation pass in memory.
        Guaranteed to fit strictly on a single A4 portrait page.
        """
        pdf_buffer = io.BytesIO()

        # A4 portrait: 595.27 x 841.89 pt. Printable width: 595.27 - 48 = 547.27 pt.
        doc = SimpleDocTemplate(
            pdf_buffer,
            pagesize=A4,
            leftMargin=24,
            rightMargin=24,
            topMargin=18,
            bottomMargin=16,
            title=f"Convocation & Pass d'Accès - {self.itinerary.employee.full_name}",
            author="Université Mohammed VI Polytechnique (UM6P) / Groupe OCP",
            subject="Convocation Officielle et Pass d'Accès de Formation",
        )

        story = []

        # 1. Header (UM6P Logo + Institutional Identity + Issue Metadata)
        story.append(self._build_header_block())
        story.append(HRFlowable(width="100%", thickness=1.2, color=COLOR_UM6P_GREEN, spaceBefore=4, spaceAfter=8))

        # 2. Invitation Title Block (Understated, Centered)
        story.append(self._build_title_block())
        story.append(Spacer(1, 7))

        # 3. Participant Details & QR Access Pass Block (Balanced 2-Column Section)
        story.append(self._build_participant_and_pass_section())
        story.append(Spacer(1, 8))

        # 4. Academic Timetable Heading
        story.append(self._build_timetable_heading())
        story.append(Spacer(1, 3))

        # 5. Timetable Calendar Grid (Refined Academic Weekly Matrix)
        story.append(self._build_calendar_grid())
        story.append(Spacer(1, 6))

        # 6. Regulatory & Checkpoint Footer
        story.append(HRFlowable(width="100%", thickness=0.5, color=COLOR_HAIRLINE, spaceBefore=2, spaceAfter=4))
        story.append(self._build_footer_block())

        doc.build(story)
        pdf_buffer.seek(0)
        logger.info(
            f"Successfully compiled UM6P-style PDF pass for '{self.itinerary.employee.full_name}' "
            f"(Booking #{self.itinerary.booking_id}, size: {pdf_buffer.getbuffer().nbytes} bytes)"
        )
        return pdf_buffer

    def _build_header_block(self) -> Table:
        """
        Assembles institutional header:
        - Left: Authentic UM6P logo (proportions strictly preserved: aspect ratio 1.465)
        - Right: Elegant corporate/academic credentials & discreet reference metadata
        """
        # 1. Left cell: UM6P Logo
        logo_flowable = None
        if self.logo_path and self.logo_path.exists():
            # Original logo aspect ratio is 2493 x 1701 = 1.4656
            logo_width = 80
            logo_height = logo_width / 1.4656  # ~54.6 pt
            logo_flowable = Image(str(self.logo_path), width=logo_width, height=logo_height)
        else:
            logo_flowable = Paragraph("<b>UM6P</b><br/><font size=6>Université Mohammed VI</font>", self.styles["InstName"])

        # 2. Right cell: Institutional center & discreet reference metadata
        today_str = datetime.now().strftime("%d/%m/%Y")
        right_content = [
            Paragraph(f"<b>{settings.CCI_CENTER_NAME}</b>", self.styles["InstName"]),
            Spacer(1, 2),
            Paragraph(
                f"Réf: <b>BK-{self.itinerary.booking_id:05d}</b> &nbsp;&bull;&nbsp; Date: <b>{today_str}</b>",
                self.styles["InstRef"],
            ),
        ]

        header_table = Table(
            [[logo_flowable, right_content]],
            colWidths=[140, 407],
        )
        header_table.setStyle(
            TableStyle([
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("ALIGN", (0, 0), (0, -1), "LEFT"),
                ("ALIGN", (1, 0), (1, -1), "RIGHT"),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                ("TOPPADDING", (0, 0), (-1, -1), 0),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
            ])
        )
        return header_table

    def _build_title_block(self) -> Table:
        """Understated, prestigious central title."""
        title_content = [
            Paragraph("CONVOCATION &bull; PASS D'ACCÈS", self.styles["DocMainTitle"]),
            Paragraph("Formation Professionnelle & Sécurité sur Site", self.styles["DocSubTitle"]),
        ]
        t = Table([[title_content]], colWidths=[547])
        t.setStyle(
            TableStyle([
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                ("TOPPADDING", (0, 0), (-1, -1), 0),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
            ])
        )
        return t

    def _build_participant_and_pass_section(self) -> Table:
        """
        Balanced, minimalist 2-column layout without bureaucratic boxes:
        - Left column (360pt): Participant identity, status highlight, email, training title and syllabus.
        - Right column (187pt): Clean, square QR code pass without text clutter.
        """
        emp = self.itinerary.employee
        form = self.itinerary.formation

        # Status text styling
        if emp.is_ocp_employee:
            status_text = (
                f'<font color="{HEX_UM6P_GREEN}">&bull;&nbsp;'
                f'Collaborateur OCP &bull; Matricule: <b>{emp.ocp_id}</b></font>'
            )
        else:
            status_text = (
                f'<font color="{HEX_TEXT_MUTED}">&bull;&nbsp;'
                f'Participant Externe (Prestataire / Partenaire)</font>'
            )

        desc_text = form.description or "Programme certifiant de perfectionnement des compétences techniques et sécuritaires."
        if len(desc_text) > 155:
            desc_text = desc_text[:152] + "..."

        left_content = [
            Paragraph("PARTICIPANT CONVOQUÉ", self.styles["MetaLabel"]),
            Paragraph(emp.full_name, self.styles["ParticipantName"]),
            Spacer(1, 2),
            Paragraph(status_text, self.styles["StatusBadge"]),
            Spacer(1, 3),
            Paragraph(
                f"<font color='{HEX_TEXT_MUTED}'>Email :</font> <b>{emp.email}</b>",
                self.styles["MetaField"],
            ),
            Spacer(1, 5),
            HRFlowable(width="100%", thickness=0.4, color=COLOR_HAIRLINE, spaceBefore=0, spaceAfter=4),
            Paragraph("PROGRAMME DE FORMATION", self.styles["MetaLabel"]),
            Paragraph(form.formation_name, self.styles["ProgramTitle"]),
            Spacer(1, 2),
            Paragraph(desc_text, self.styles["ProgramDesc"]),
        ]

        # Right side: Crisp, prominent QR Code Pass (clean and uncluttered)
        qr_bytes = QRCodeGenerator.generate_qr_bytes(
            self.itinerary.ticket_token,
            fill_color=HEX_CHARCOAL_TITLE,
            back_color="#FFFFFF",
        )
        qr_img = Image(qr_bytes, width=86, height=86)

        right_content = [qr_img]

        main_table = Table(
            [[left_content, right_content]],
            colWidths=[360, 187],
        )
        main_table.setStyle(
            TableStyle([
                ("VALIGN", (0, 0), (0, -1), "TOP"),
                ("VALIGN", (1, 0), (1, -1), "MIDDLE"),
                ("ALIGN", (0, 0), (0, -1), "LEFT"),
                ("ALIGN", (1, 0), (1, -1), "CENTER"),
                # Subtle neutral background for the participant zone, with hairline boundary
                ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#FAFBFD")),
                ("BACKGROUND", (1, 0), (1, -1), colors.HexColor("#FFFFFF")),
                ("BOX", (0, 0), (0, -1), 0.5, COLOR_HAIRLINE),
                ("BOX", (1, 0), (1, -1), 0.75, COLOR_HAIRLINE),
                ("LINEBEFORE", (1, 0), (1, -1), 0.5, COLOR_HAIRLINE),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                ("LEFTPADDING", (0, 0), (0, -1), 8),
                ("RIGHTPADDING", (0, 0), (0, -1), 8),
                ("LEFTPADDING", (1, 0), (1, -1), 6),
                ("RIGHTPADDING", (1, 0), (1, -1), 6),
            ])
        )
        return main_table

    def _build_timetable_heading(self) -> Table:
        """Academic calendar section heading with training period."""
        date_str = ""
        if self.itinerary.sessions:
            dates = [s.session_date for s in self.itinerary.sessions]
            min_d, max_d = min(dates), max(dates)
            if min_d == max_d:
                date_str = f" &bull; Session prévue le {min_d.strftime('%d/%m/%Y')}"
            else:
                date_str = f" &bull; Période du {min_d.strftime('%d/%m/%Y')} au {max_d.strftime('%d/%m/%Y')}"

        heading_p = Paragraph(
            f"<b>CALENDRIER DE FORMATION</b> <font color='{HEX_TEXT_MUTED}'>{date_str}</font>",
            self.styles["SectionTitle"],
        )
        t = Table([[heading_p]], colWidths=[547])
        t.setStyle(
            TableStyle([
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                ("TOPPADDING", (0, 0), (-1, -1), 0),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 1),
            ])
        )
        return t

    @staticmethod
    def _parse_creneau(creneau_str: str) -> Tuple[int, int, int, int]:
        """Parses '08:30 - 10:30' into (sh, sm, eh, em)."""
        match = re.search(r"(\d{1,2}):(\d{2})\s*-\s*(\d{1,2}):(\d{2})", creneau_str)
        if match:
            return tuple(map(int, match.groups()))  # type: ignore
        return 8, 0, 10, 0

    def _build_calendar_grid(self) -> Table:
        """
        Constructs the refined, university-style academic weekly calendar matrix:
        - Clean white background with thin light-gray grid lines.
        - Quiet empty slots.
        - Muted UM6P sage green highlights (#F0F7F4) for scheduled sessions with slim green borders.
        - Dark legible text for session titles, muted gray for room and time.
        """
        # Time column = 67pt, 6 day columns = (547 - 67) / 6 = 80pt each
        col_widths = [67, 80, 80, 80, 80, 80, 80]

        # 1. Header row
        header_row = [Paragraph("<b>Créneau</b>", self.styles["GridHeader"])]
        for day in self.WEEKDAYS_FR:
            header_row.append(Paragraph(f"<b>{day}</b>", self.styles["GridHeader"]))

        table_data = [header_row]

        # 2. Build 12 hourly slot rows (08:00 to 20:00)
        for slot_label, _ in self.HOURLY_SLOTS:
            row = [Paragraph(slot_label, self.styles["GridTimeSlot"])]
            for _ in range(6):
                row.append("")  # Empty quiet cell
            table_data.append(row)

        table_styles = [
            # Header styling: subtle neutral background, charcoal text, clean border
            ("BACKGROUND", (0, 0), (-1, 0), COLOR_GRID_HEADER_BG),
            ("ALIGN", (0, 0), (-1, -1), "CENTER"),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            # Thin light-gray grid lines
            ("INNERGRID", (0, 0), (-1, -1), 0.35, COLOR_GRID_LINE),
            ("BOX", (0, 0), (-1, -1), 0.65, COLOR_HAIRLINE),
            ("LINEBELOW", (0, 0), (-1, 0), 1.0, COLOR_UM6P_GREEN),
            ("TOPPADDING", (0, 0), (-1, 0), 3),
            ("BOTTOMPADDING", (0, 0), (-1, 0), 3),
            ("TOPPADDING", (0, 1), (-1, -1), 1),
            ("BOTTOMPADDING", (0, 1), (-1, -1), 1),
            ("LEFTPADDING", (0, 0), (-1, -1), 2),
            ("RIGHTPADDING", (0, 0), (-1, -1), 2),
            # Quiet background for time column
            ("BACKGROUND", (0, 1), (0, -1), colors.HexColor("#FAFAFA")),
        ]

        # 3. Map Scheduled Sessions into Calendar Matrix
        for session in self.itinerary.sessions:
            day_idx = session.day_of_week_index
            if day_idx > 5:
                day_idx = 5  # Map Sunday to Saturday if present

            col_idx = day_idx + 1  # Offset by 1 for Time column

            sh, sm, eh, em = self._parse_creneau(session.creneau)

            # Slot index calculation (0 to 11 for 08:00 - 20:00)
            start_slot_idx = max(0, min(11, sh - 8))
            if em > 0:
                end_slot_idx = max(0, min(11, eh - 8))
            else:
                end_slot_idx = max(0, min(11, eh - 1 - 8))

            table_start_row = start_slot_idx + 1
            table_end_row = max(table_start_row, end_slot_idx + 1)

            # Session title formatted compactly
            session_title = self.itinerary.formation.formation_name
            if len(session_title) > 30:
                session_title = session_title[:28] + ".."

            cell_content = [
                Paragraph(f"<b>{session_title}</b>", self.styles["SessionName"]),
                Paragraph(f"📍 {session.salle_name}", self.styles["SessionDetail"]),
                Paragraph(f"🕒 {session.creneau}", self.styles["SessionDetail"]),
            ]

            table_data[table_start_row][col_idx] = cell_content

            # Clear covered cells
            for r in range(table_start_row + 1, table_end_row + 1):
                table_data[r][col_idx] = ""

            # Span cells across session duration
            if table_end_row > table_start_row:
                table_styles.append(("SPAN", (col_idx, table_start_row), (col_idx, table_end_row)))

            # Elegant UM6P academic styling: soft sage tint + green border accent + dark charcoal text
            table_styles.extend([
                ("BACKGROUND", (col_idx, table_start_row), (col_idx, table_end_row), COLOR_UM6P_GREEN_LIGHT),
                ("BOX", (col_idx, table_start_row), (col_idx, table_end_row), 0.75, COLOR_UM6P_GREEN_BORDER),
                ("VALIGN", (col_idx, table_start_row), (col_idx, table_end_row), "MIDDLE"),
                ("TOPPADDING", (col_idx, table_start_row), (col_idx, table_end_row), 2),
                ("BOTTOMPADDING", (col_idx, table_start_row), (col_idx, table_end_row), 2),
            ])

        # Precise row heights: 16pt header + 20.5pt for 12 hourly rows = 262pt total
        row_heights = [16] + [20.5] * 12

        grid_table = Table(table_data, colWidths=col_widths, rowHeights=row_heights)
        grid_table.setStyle(TableStyle(table_styles))
        return grid_table

    def _build_footer_block(self) -> Table:
        """Discreet, legible security rules and institutional coordination notice."""
        notice_text = (
            "<b>Consignes d'accès & sécurité :</b> Ce pass nominatif et infalsifiable doit obligatoirement "
            "être présenté (format imprimé ou smartphone) à chaque point de contrôle : "
            "(1) Entrée Principale du CCI, (2) Salle de Formation, et (3) Restauration. "
            "Tout manquement au pointage invalidera l'attestation finale de formation. "
            "En cas d'incident technique ou de perte, veuillez vous adresser au secrétariat académique."
        )

        footer_table = Table([[Paragraph(notice_text, self.styles["FooterNotice"])]], colWidths=[547])
        footer_table.setStyle(
            TableStyle([
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                ("TOPPADDING", (0, 0), (-1, -1), 1),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 1),
            ])
        )
        return footer_table
