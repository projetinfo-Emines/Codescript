"""Regression tests for truncated JSON from the local vision model."""
from types import SimpleNamespace
from unittest.mock import patch

import cv2
import numpy as np

from app.services.ocr_agent import (
    SheetRowSchema,
    SheetStripExtractionSchema,
    _call_ollama_structured,
    extract_handwritten_attendance,
)


def _ollama_response(text):
    return SimpleNamespace(message=SimpleNamespace(content=text))


def test_incomplete_json_retried_with_larger_budget():
    fake = SimpleNamespace()
    fake.chat = lambda **kwargs: None
    calls = []

    def chat(**kwargs):
        calls.append(kwargs)
        if len(calls) == 1:
            return _ollama_response('{"rows": [{"extracted_text": "Hassan')
        return _ollama_response('{"rows": [{"extracted_text": "Hassan Rami", "is_signed": true, "confidence": 0.95}]}')

    fake.chat = chat
    with patch("app.services.ocr_agent.ollama.Client", return_value=fake), patch(
        "app.services.ocr_agent.time.sleep"
    ):
        result = _call_ollama_structured(
            "Lis cette fiche", "image-b64", SheetStripExtractionSchema
        )

    assert len(result.rows) == 1
    assert result.rows[0].extracted_text == "Hassan Rami"
    assert [c["options"]["num_predict"] for c in calls] == [2048, 4096]


def test_sheet_ocr_does_not_show_database_candidates_to_model():
    pic = np.full((160, 400, 3), 255, dtype=np.uint8)
    success, png = cv2.imencode(".png", pic)
    assert success
    seen_prompts = []

    def recognize(prompt, _image, _schema):
        seen_prompts.append(prompt)
        return SheetStripExtractionSchema(
            rows=[SheetRowSchema(extracted_text="Hassan Rami", is_signed=True, confidence=0.98)]
        )

    with patch("app.services.ocr_agent._call_ollama_structured", side_effect=recognize), patch(
        "app.services.ocr_agent._slice_into_3_overlapping_strips", side_effect=lambda image: [image]
    ):
        result = extract_handwritten_attendance(
            png.tobytes(),
            [{"id_participant": 42, "nom_complet": "Hassan Rami", "matricule": "DEMO-42"}],
        )

    assert len(seen_prompts) == 1
    assert "DEMO-42" not in seen_prompts[0]
    assert result["recognized"][0]["id_participant"] == 42
