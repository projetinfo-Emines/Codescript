"""Exemple pour le collègue : à appeler coté serveur FastAPI APRES le scan de fiche.

Ne jamais importer dans le frontend React : la clé reste côté backend.
La réponse OCR de FastAPI a déjà les listes recognized/unmatched.
"""
import json
import os
from urllib.request import Request, urlopen
from uuid import uuid4


def remonter_ambiguites_vision(scan_result, scan_id=None, *, server_url=None, key=None):
    """Transmet les lignes incertaines de FastAPI vers l'inbox de Django."""
    if hasattr(scan_result, 'model_dump'):
        scan_result = scan_result.model_dump()
    recognized = [row for row in scan_result.get('recognized', []) if row.get('uncertain')]
    unmatched = scan_result.get('unmatched', [])
    if not recognized and not unmatched:
        return {'created': 0, 'message': 'Aucune ambiguïté OCR détectée.'}
    key = key or os.environ.get('AGENT_INBOX_API_KEY')
    if not key:
        raise RuntimeError('AGENT_INBOX_API_KEY absente côté FastAPI.')
    base = (server_url or os.environ.get('UM6P_DJANGO_URL') or 'http://127.0.0.1:8000').rstrip('/')
    payload = {
        'scan_id': scan_id or uuid4().hex,
        'id_formation': scan_result['id_formation'],
        'target_field': scan_result['target_field'],
        'recognized': recognized,
        'unmatched': unmatched,
    }
    data = json.dumps(payload, ensure_ascii=False).encode('utf-8')
    req = Request(
        f'{base}/api/agent-inbox/vision/scan/',
        data=data,
        headers={
            'Content-Type': 'application/json',
            'X-UM6P-Agent-Key': key,
        },
        method='POST',
    )
    with urlopen(req, timeout=8) as response:
        return json.load(response)
