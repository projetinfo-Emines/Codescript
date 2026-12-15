"""Communication serveur-a-serveur avec la boite d'agents Django.

La cle ne quitte jamais FastAPI ; aucun secret dans l'application React.
Un echec de liaison ne doit pas faire echouer l'analyse OCR deja reussie.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
from uuid import uuid4

from dotenv import dotenv_values
from app.config import settings


class VisionBridgeError(RuntimeError):
    pass


def _configuration():
    # Demo locale : le lanceur existant ne transmet actuellement que DATABASE_URL.
    # Lire uniquement la cle du Django .env deja present sur le MEME ordinateur.
    # Sur deux machines, utiliser les variables d'environnement du processus FastAPI.
    root = Path(__file__).resolve().parents[4]
    django_env = root / 'backend' / '.env'
    local_config = dotenv_values(django_env) if django_env.is_file() else {}
    key = os.getenv('AGENT_INBOX_API_KEY') or local_config.get('AGENT_INBOX_API_KEY') or ''
    server = (os.getenv('UM6P_DJANGO_URL') or 'http://127.0.0.1:8000').rstrip('/')
    return server, key


def _post(path: str, payload: dict) -> dict:
    server, secret = _configuration()
    if not secret:
        raise VisionBridgeError('AGENT_INBOX_API_KEY manquante dans backend/.env (Django).')
    req = Request(
        f'{server}/api/agent-inbox/{path.lstrip("/")}',
        data=json.dumps(payload, ensure_ascii=False).encode('utf-8'),
        headers={
            'Content-Type': 'application/json',
            'X-UM6P-Agent-Key': secret,
        },
        method='POST',
    )
    try:
        with urlopen(req, timeout=6) as response:
            return json.loads(response.read().decode('utf-8'))
    except HTTPError as exc:
        info = exc.read(350).decode('utf-8', errors='replace')
        raise VisionBridgeError(f'Django HTTP {exc.code}: {info}') from exc
    except (URLError, TimeoutError, OSError, ValueError) as exc:
        raise VisionBridgeError(f'Connexion Django impossible: {exc}') from exc


def publish_scan(scan_data: dict) -> dict:
    """Remonte seulement les lignes incertaines, sans photo ni liste complete."""
    recognized = [r for r in scan_data['recognized'] if r.get('uncertain')]
    unmatched = list(scan_data['unmatched'])
    if not recognized and not unmatched:
        return {'status': 'aucun_cas', 'created': 0, 'pending_ids': []}
    result = _post('vision/scan/', {
        'scan_id': scan_data['scan_id'],
        'id_formation': scan_data['id_formation'],
        'target_field': scan_data['target_field'],
        'recognized': recognized,
        'unmatched': unmatched,
    })
    return {'status': 'transmis', **result}


def fetch_decisions(scan_id: str, formation_id: int, target_field: str) -> dict:
    return _post('vision/decisions/', {
        'scan_id': scan_id,
        'id_formation': formation_id,
        'target_field': target_field,
    })


def complete_decisions(scan_id: str, formation_id: int, target_field: str,
                       committed_ids: list[int]) -> dict:
    return _post('vision/complete/', {
        'scan_id': scan_id,
        'id_formation': formation_id,
        'target_field': target_field,
        'committed_ids': committed_ids,
    })
