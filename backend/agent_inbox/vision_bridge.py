"""Bridge en lecture seule : résultat OCR de FastAPI -> demande de confirmation Django.

Aucun pointage, aucune inscription et aucun fichier image n'est modifié/stocker.
Le client FastAPI doit appeler l'API Django depuis le SERVEUR, jamais depuis React.
"""
from __future__ import annotations

from difflib import SequenceMatcher
import re
import unicodedata


class VisionPayloadError(ValueError):
    pass


def _norm(value):
    v = unicodedata.normalize('NFKD', str(value or ''))
    v = ''.join(c for c in v if not unicodedata.combining(c))
    return ' '.join(v.casefold().split())


def _percentage(value):
    try:
        number = float(value)
    except (ValueError, TypeError):
        return None
    if not 0 <= number <= 100:
        return None
    return round(number, 1)


def build_vision_cases(payload, participants, formation_name):
    """Prépare les demandes sans accès BD : participants issus de Django, pas du client.

    payload = format du POST /pointages/scan-sheet de FastAPI + scan_id unique.
    """
    if not isinstance(payload, dict):
        raise VisionPayloadError('Un objet JSON est attendu.')
    scan_id = payload.get('scan_id')
    if not isinstance(scan_id, str) or not re.fullmatch(r'[A-Za-z0-9_-]{8,90}', scan_id):
        raise VisionPayloadError('scan_id alphanumérique de 8 à 90 caractères requis.')
    target = payload.get('target_field')
    if target not in ('resto', 'session'):
        raise VisionPayloadError('target_field doit être resto ou session.')
    try:
        formation_id = int(payload.get('id_formation'))
    except (ValueError, TypeError):
        raise VisionPayloadError('id_formation invalide.')
    if formation_id <= 0:
        raise VisionPayloadError('id_formation invalide.')
    recognized = payload.get('recognized', [])
    unmatched = payload.get('unmatched', [])
    if (not isinstance(recognized, list) or not isinstance(unmatched, list)
            or len(recognized) + len(unmatched) > 80):
        raise VisionPayloadError('Listes OCR invalides ou trop longues (80 lignes maximum).')

    participant_list = []
    seen_ids = set()
    for p in participants:
        try:
            pid = int(p['id_participant'])
            name = str(p['nom_complet']).strip()
        except (KeyError, ValueError, TypeError):
            continue
        if not (pid > 0 and name and pid not in seen_ids):
            continue
        seen_ids.add(pid)
        participant_list.append({
            'id_participant': pid,
            'nom_complet': name[:150],
            'matricule': str(p.get('matricule') or '')[:50],
        })

    cases = []
    for origin, rows in (('recognized', recognized), ('unmatched', unmatched)):
        for index, row in enumerate(rows):
            if not isinstance(row, dict):
                raise VisionPayloadError('Chaque ligne OCR doit être un objet.')
            if origin == 'recognized' and row.get('uncertain') is not True:
                continue
            read_name = str(row.get('extracted_text') or '').strip()
            if not read_name:
                continue
            if len(read_name) > 150:
                raise VisionPayloadError('Nom OCR trop long.')
            source_pid = row.get('id_participant') if origin == 'recognized' else row.get('best_candidate_id')
            try:
                source_pid = int(source_pid) if source_pid is not None else None
            except (TypeError, ValueError):
                source_pid = None
            score = _percentage(row.get('match_score'))
            ranked = []
            normalized = _norm(read_name)
            for p in participant_list:
                similarity = SequenceMatcher(None, normalized, _norm(p['nom_complet'])).ratio()
                if p['id_participant'] == source_pid:
                    similarity = max(similarity, (score or 0.0) / 100)
                if similarity >= 0.58 or p['id_participant'] == source_pid:
                    ranked.append((similarity, p))
            ranked.sort(key=lambda x: (-x[0], x[1]['id_participant']))
            candidates = [dict(p, score=round(similarity, 3)) for similarity, p in ranked[:3]]

            signed = bool(row.get('is_signed', False))
            match_type = 'Plusieurs identités possibles' if len(candidates) > 1 else 'Correspondance à confirmer'
            if not candidates:
                match_type = 'Aucune identité fiable reconnue'
            reason = str(row.get('reason') or '')[:350]
            context = {
                'scan_id': scan_id,
                'source_type': origin,
                'row_index': index,
                'id_formation': formation_id,
                'nom_formation': formation_name,
                'target_field': target,
                'detected_name': read_name,
                'match_score': score,
                'is_signed': signed,
                'reason': reason or match_type,
                'candidates': candidates,
                'validation_humaine_requise': True,
                'pointage_non_effectue': True,
            }
            context_source = 'Salle' if target == 'session' else 'Restaurant'
            proposed = (
                'Examiner le nom extrait et vérifier la signature. '
                + ('Choisir la bonne identité parmi les candidats. ' if candidates
                   else 'Identifier le participant manuellement. ')
                + 'Ne valider le pointage dans l’application mobile qu’après confirmation.'
            )
            cases.append({
                'external_id': f'vision:scan:{scan_id}:{origin}:{index}',
                'agent': 'vision',
                'agent_label': 'Agent IA Vision',
                'sender': f'Fiche de présence — {context_source}',
                'subject': f'Identité à vérifier — {read_name}'[:255],
                'category': 'identite',
                'category_label': 'Identité',
                'body': f'Nom extrait : {read_name}. Formation : {formation_name}. {reason}',
                'analysis': f'{match_type}. Score OCR : {score if score is not None else "indéterminé"}. '
                            f'Signature : {"présente" if signed else "absente ou non détectée"}.',
                'proposed_action': proposed,
                'action_code': 'confirmer_identite' if candidates else 'examiner_demande',
                'context': context,
            })
    return cases
