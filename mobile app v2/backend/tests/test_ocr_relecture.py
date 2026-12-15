"""Non-signe n'implique pas une identite ambigue : controle manuel distinct."""
from pathlib import Path
from unittest.mock import patch
import sys
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.services import ocr_agent


def test_nom_exact_sans_signature_reste_identifie_et_non_pointe():
    strip = ocr_agent.SheetStripExtractionSchema(rows=[ocr_agent.SheetRowSchema(
        extracted_text='Hassan Rami', extracted_matricule=None,
        is_signed=False, confidence=0.98,
    )])
    candidate = dict(id_participant=37, nom_complet='Hassan Rami', matricule='DEMO-2026-0037',
                     entreprise_nom='OCP', inscribed_in_formation=True)
    with patch.object(ocr_agent, '_load_oriented_bgr', return_value=np.zeros((80, 80, 3), dtype=np.uint8)), \
         patch.object(ocr_agent, '_apply_clahe', side_effect=lambda bgr, **kwargs:bgr), \
         patch.object(ocr_agent, '_slice_into_3_overlapping_strips', side_effect=lambda bgr:[bgr]), \
         patch.object(ocr_agent, '_resize_max_dim', side_effect=lambda bgr, **kwargs:bgr), \
         patch.object(ocr_agent, '_encode_jpeg_b64', return_value='aGVsbG8='), \
         patch.object(ocr_agent, '_call_ollama_structured', return_value=strip):
        result = ocr_agent.extract_handwritten_attendance(b'fake', [candidate])
    assert result['recognized'][0]['nom_complet'] == 'Hassan Rami'
    assert result['recognized'][0]['is_signed'] is False
    assert result['recognized'][0]['uncertain'] is False
