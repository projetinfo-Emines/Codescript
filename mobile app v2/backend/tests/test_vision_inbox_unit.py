"""Tests sans PostgreSQL et sans requete reseau reelle."""
import io
import json
from pathlib import Path
from unittest.mock import patch
import sys

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.services import vision_inbox as bridge
from fastapi import HTTPException


class FakeResponse:
    def __init__(self, body):
        self.stream = io.BytesIO(json.dumps(body).encode('utf-8'))

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return None

    def read(self):
        return self.stream.read()


def test_scan_vision_envoie_les_lignes_ambiguës_seulement():
    scan = {
        'scan_id': 'scan_12345678', 'id_formation': 2, 'target_field': 'session',
        'recognized': [
            {'extracted_text': 'Amina', 'uncertain': True},
            {'extracted_text': 'Malik', 'uncertain': False},
        ],
        'unmatched': [{'extracted_text': 'Inconnu'}],
    }
    with patch.object(bridge, '_configuration', return_value=('http://127.0.0.1:8000', 'secret')):
        with patch.object(bridge, 'urlopen', return_value=FakeResponse({'created': 2, 'pending_ids': [8, 9]})) as send:
            returned = bridge.publish_scan(scan)
    data = json.loads(send.call_args.args[0].data)
    assert [item['extracted_text'] for item in data['recognized']] == ['Amina']
    assert data['unmatched'][0]['extracted_text'] == 'Inconnu'
    assert returned['status'] == 'transmis'
    assert returned['pending_ids'] == [8, 9]


def test_aucune_ambiguite_n_envoie_rien():
    with patch.object(bridge, '_post') as post:
        result = bridge.publish_scan({
            'scan_id': 'scan_12345678', 'id_formation': 2, 'target_field': 'resto',
            'recognized': [{'uncertain': False}], 'unmatched': [],
        })
        post.assert_not_called()
    assert result['status'] == 'aucun_cas'


def test_roles_formateur_et_restauration_limites():
    import pytest
    pytest.importorskip("passlib")
    from app.routers.pointages import _resolve_target_field
    class User:
        def __init__(self, role):
            self.type_utilisateur = role
    assert _resolve_target_field(User('FORMATEUR'), 'session') == 'session'
    assert _resolve_target_field(User('RESTAU'), 'resto') == 'resto'
    for role, target in [('FORMATEUR', 'resto'), ('RESTAU', 'session'), ('FORMATEUR', 'entree_cci')]:
        try:
            _resolve_target_field(User(role), target)
            assert False, 'La requête aurait dû être refusée.'
        except HTTPException as exc:
            assert exc.status_code == 403


def test_cle_obligatoire():
    with patch.object(bridge, '_configuration', return_value=('http://127.0.0.1:8000', '')):
        try:
            bridge.fetch_decisions('scan_12345678', 2, 'session')
            assert False, 'Une clé absente doit bloquer la requête.'
        except bridge.VisionBridgeError:
            pass
