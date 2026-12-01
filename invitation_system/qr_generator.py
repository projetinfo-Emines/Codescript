"""
Dynamic in-memory QR Code generation module.
Encodes cryptographically secure ticket tokens into crisp QR codes
using qrcode and Pillow entirely within memory buffers (io.BytesIO).
"""

import io
import logging
import qrcode
from qrcode.constants import ERROR_CORRECT_M
from PIL import Image

logger = logging.getLogger(__name__)


class QRCodeGenerator:
    """Generates crisp QR code images purely in memory without disk I/O."""

    DEFAULT_BOX_SIZE = 10
    DEFAULT_BORDER = 2
    FILL_COLOR = "#0F172A"  # Elegant Slate / Dark Navy
    BACK_COLOR = "#FFFFFF"  # Pure White

    @classmethod
    def generate_qr_bytes(
        cls,
        token_str: str,
        box_size: int = DEFAULT_BOX_SIZE,
        border: int = DEFAULT_BORDER,
        fill_color: str = FILL_COLOR,
        back_color: str = BACK_COLOR,
    ) -> io.BytesIO:
        """
        Encodes a UUID token into a PNG image within an in-memory BytesIO stream.

        :param token_str: UUID or string ticket token.
        :param box_size: Number of pixels per QR code module.
        :param border: Width of the white border in modules.
        :param fill_color: Color of the QR modules.
        :param back_color: Background color.
        :return: io.BytesIO containing the PNG image.
        """
        if not token_str or not token_str.strip():
            raise ValueError("Ticket token cannot be empty for QR code generation.")

        qr = qrcode.QRCode(
            version=None,  # Automatically determine smallest version fitting content
            error_correction=ERROR_CORRECT_M,  # ~15% error correction
            box_size=box_size,
            border=border,
        )

        qr.add_data(token_str.strip())
        qr.make(fit=True)

        img: Image.Image = qr.make_image(fill_color=fill_color, back_color=back_color)

        # Write to in-memory buffer
        buffer = io.BytesIO()
        img.save(buffer, format="PNG", optimize=True)
        buffer.seek(0)

        logger.debug(f"Generated in-memory QR code for token {token_str[:8]}... (Size: {buffer.getbuffer().nbytes} bytes)")
        return buffer
