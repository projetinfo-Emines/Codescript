"""Outils de consultation métier à destination de l'agent IA.

Ces fonctions ne font que lire les données via l'ORM Django. Aucun SQL
fourni par un LLM n'est jamais exécuté, et aucun QR token n'est exposé.
"""
from formations.models import Inscriptions, Invitations, Participants


MAX_RESULTS = 5


def rechercher_participant(*, email=None, nom=None, matricule=None):
    """Trouver un participant par critère explicite (e-mail/matricule exacts).

    Une recherche par nom est une aide à l'administrateur, pas une preuve
    d'identité. L'expéditeur d'un mail n'est pas authentifié par son From.
    """
    email = (email or '').strip()[:150]
    nom = (nom or '').strip()[:150]
    matricule = (matricule or '').strip()[:50]
    if email and '@' in email:
        qs = Participants.objects.filter(email__iexact=email)
        critere = 'email'
    elif matricule and len(matricule) >= 4:
        qs = Participants.objects.filter(matricule__iexact=matricule)
        critere = 'matricule'
    elif len(nom) >= 4:
        qs = Participants.objects.filter(nom_complet__icontains=nom)
        critere = 'nom'
    else:
        return {'critere': 'insuffisant', 'resultats': [], 'nombre_affiche': 0,
                'ambigu': True, 'identite_verifiee': False}

    items = list(qs.order_by('id_participant').values(
        'id_participant', 'nom_complet', 'email', 'matricule')[:MAX_RESULTS + 1])
    return {
        'critere': critere,
        'resultats': items[:MAX_RESULTS],
        'nombre_affiche': min(len(items), MAX_RESULTS),
        'resultats_supplementaires': len(items) > MAX_RESULTS,
        'ambigu': len(items) != 1,
        # Même l'email expéditeur peut être usurpé. Vérification humaine requise.
        'identite_verifiee': False,
    }


def verifier_inscription(*, id_participant, formation=None):
    """Consulter les inscriptions du participant, éventuellement par formation."""
    qs = Inscriptions.objects.filter(id_participant_id=id_participant)
    formation = (formation or '').strip()[:150]
    if formation:
        qs = qs.filter(id_formation__nom_formation__icontains=formation)
    rows = list(qs.order_by('id_inscription').values(
        'id_inscription', 'id_formation_id', 'id_formation__nom_formation',
        'date_inscription', 'type_inscription')[:MAX_RESULTS + 1])
    results = [{
        'id_inscription': row['id_inscription'],
        'id_formation': row['id_formation_id'],
        'nom_formation': row['id_formation__nom_formation'],
        'type_inscription': row['type_inscription'],
        'date_inscription': row['date_inscription'].isoformat() if row['date_inscription'] else None,
    } for row in rows[:MAX_RESULTS]]
    return {
        'filtre_formation': formation or None,
        'inscriptions': results,
        'nombre_affiche': len(results),
        'resultats_supplementaires': len(rows) > MAX_RESULTS,
        'aucune_correspondance': not bool(rows),
    }


def verifier_invitation(*, id_inscription):
    """Afficher l'état d'envoi des invitations sans révéler les jetons QR."""
    rows = list(Invitations.objects.filter(id_inscription_id=id_inscription)
                .order_by('-id_invitation').values(
                    'id_invitation', 'statut_envoi', 'date_envoi',
                    'tentatives', 'erreur_envoi')[:MAX_RESULTS + 1])
    items = [{
        'id_invitation': row['id_invitation'],
        'statut_envoi': row['statut_envoi'],
        'date_envoi': row['date_envoi'].isoformat() if row['date_envoi'] else None,
        'tentatives': row['tentatives'],
        'erreur_envoi': (row['erreur_envoi'] or '')[:250],
    } for row in rows[:MAX_RESULTS]]
    return {'invitations': items, 'nombre_affiche': len(items),
            'resultats_supplementaires': len(rows) > MAX_RESULTS,
            'aucune_correspondance': not bool(rows)}
