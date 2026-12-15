"""Contrôles déterministes des pointages UM6P (lecture seule des tables métier).

Les incohérences sont des *signalements à vérifier*, jamais une décision
sur la présence réelle d'une personne. Aucune inscription ni aucun pointage
n'est modifié par ce module.
"""
from dataclasses import dataclass

from django.db.models import Exists, OuterRef

from formations.models import Inscriptions, Pointages


@dataclass(frozen=True)
class Anomalie:
    external_id: str
    subject: str
    body: str
    analysis: str
    proposed_action: str
    context: dict


def construire_anomalies(*, id_pointage, id_participant, nom_participant,
                         id_formation, nom_formation, entree_cci,
                         resto, salle, inscription_existe):
    """Fonction pure, testable sans PostgreSQL et sans LLM."""
    contexte = {
        'id_pointage': id_pointage,
        'id_participant': id_participant,
        'nom_participant': nom_participant,
        'id_formation': id_formation,
        'nom_formation': nom_formation,
        'entree_cci': bool(entree_cci),
        'resto': bool(resto),
        'salle': bool(salle),
        'inscription_existe': bool(inscription_existe),
        'source': 'controle_postgresql',
        'validation_humaine_requise': True,
    }
    infos = f'{nom_participant} — {nom_formation} (pointage n°{id_pointage})'
    anomalies = []
    if (resto or salle) and not entree_cci:
        anomalies.append(Anomalie(
            external_id=f'controle-pointage:v1:cci_absent:{id_pointage}',
            subject=f'Entrée CCI non pointée — {nom_participant}',
            body=f'Une présence au restaurant et/ou en salle est enregistrée pour {infos}, sans pointage Entrée CCI.',
            analysis=('Incohérence entre les indicateurs de présence en base : '
                      'restauration/salle enregistrée, entrée CCI absente. '
                      'Cela ne prouve pas une absence physique à l’entrée.'),
            proposed_action=('Comparer avec le registre de sécurité et les fiches de présence. '
                             'Corriger le pointage uniquement après vérification humaine.'),
            context={**contexte, 'anomaly_code': 'cci_absent'},
        ))
    if (resto or salle or entree_cci) and not inscription_existe:
        anomalies.append(Anomalie(
            external_id=f'controle-pointage:v1:sans_inscription:{id_pointage}',
            subject=f'Pointage sans inscription — {nom_participant}',
            body=f'Un pointage existe pour {infos}, mais aucune inscription correspondante à cette formation n’a été trouvée.',
            analysis=('Une personne a pu être accueillie sur place sans inscription préalable, '
                      'ou l’inscription n’a pas été enregistrée. Ce signalement ne doit pas bloquer son accueil.'),
            proposed_action=('Vérifier le contexte et, si nécessaire, régulariser l’inscription '
                             'après validation de l’administrateur, sans supprimer le pointage.'),
            context={**contexte, 'anomaly_code': 'sans_inscription'},
        ))
    return anomalies


def iterer_anomalies(id_formation=None):
    """Lit les pointages avec un seul contrôle SQL d'existence d'inscription."""
    inscriptions = Inscriptions.objects.filter(
        id_participant_id=OuterRef('id_participant_id'),
        id_formation_id=OuterRef('id_formation_id'),
    )
    query = (Pointages.objects
             .select_related('id_participant', 'id_formation')
             .annotate(_inscription_existe=Exists(inscriptions))
             .order_by('id_pointage'))
    if id_formation is not None:
        query = query.filter(id_formation_id=id_formation)
    for p in query.iterator(chunk_size=300):
        yield from construire_anomalies(
            id_pointage=p.id_pointage,
            id_participant=p.id_participant_id,
            nom_participant=p.id_participant.nom_complet,
            id_formation=p.id_formation_id,
            nom_formation=p.id_formation.nom_formation,
            entree_cci=p.entree_cci,
            resto=p.resto,
            salle=p.session,
            inscription_existe=p._inscription_existe,
        )
