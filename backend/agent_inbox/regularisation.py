"""Régularisation contrôlée des pointages déjà enregistrés.

Seuls les pointages avec présence effective et participant identifié par une
clé étrangère peuvent entraîner une inscription sur place. Aucun indicateur
de présence ni aucune invitation n'est modifié ici.
"""
from django.db import transaction
from django.db.models import Exists, OuterRef, Q
from django.utils import timezone

from formations.models import Inscriptions, Pointages
from agent_inbox.models import AgentMessage


PRESENCE = (Q(entree_cci=True) | Q(resto=True) | Q(session=True)
            | Q(nb_passages_resto__gt=0) | Q(nb_presences_salle__gt=0))


def pointage_constate(pointage):
    """Règle métier pure : une ligne vide ne constitue pas un pointage."""
    return bool(pointage.entree_cci or pointage.resto or pointage.session
                or (pointage.nb_passages_resto or 0) > 0
                or (pointage.nb_presences_salle or 0) > 0)


def pointages_sans_inscription(id_formation=None):
    inscription = Inscriptions.objects.filter(
        id_participant_id=OuterRef('id_participant_id'),
        id_formation_id=OuterRef('id_formation_id'),
    )
    qs = (Pointages.objects.select_related('id_participant', 'id_formation')
          .filter(PRESENCE)
          .annotate(_est_inscrit=Exists(inscription))
          .filter(_est_inscrit=False).order_by('id_pointage'))
    if id_formation is not None:
        qs = qs.filter(id_formation_id=id_formation)
    return qs


def solder_ancienne_alerte(id_pointage, id_inscription):
    """Ferme une ancienne alerte devenue sans objet, sans effacer l'historique."""
    external_id = f'controle-pointage:v1:sans_inscription:{id_pointage}'
    m = AgentMessage.objects.select_for_update().filter(external_id=external_id).first()
    if not m or m.status in {'resolu', 'archive', 'refuse'}:
        return False
    texte = (f'Inscription sur place n°{id_inscription} confirmée dans PostgreSQL ; '
             'pointage conservé sans modification.')
    m.status = 'resolu'
    m.result_summary = texte
    m.events = [*(m.events or []), {
        'id': len(m.events or []) + 1, 'actor': 'service',
        'action': 'regularisation_sur_place', 'detail': texte,
        'created_at': timezone.now().isoformat(),
    }]
    m.save(update_fields=['status', 'result_summary', 'events', 'updated_at'])
    return True


def regulariser_un_pointage(id_pointage):
    """Transactions et unicité : pas de double inscription en cas de répétition."""
    with transaction.atomic():
        p = Pointages.objects.select_for_update().get(pk=id_pointage)
        if not pointage_constate(p):
            return {'etat': 'ignore', 'inscription_id': None, 'alerte_soldee': False}
        inscription, cree = Inscriptions.objects.get_or_create(
            id_participant_id=p.id_participant_id,
            id_formation_id=p.id_formation_id,
            defaults={
                'type_inscription': 'sur_place',
                'date_inscription': timezone.now(),
                'token_qr': None,
            },
        )
        soldee = solder_ancienne_alerte(p.pk, inscription.pk)
        return {'etat': 'cree' if cree else 'existant',
                'inscription_id': inscription.pk, 'alerte_soldee': soldee}
