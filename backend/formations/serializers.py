
from rest_framework import serializers
from django.db.models import Q

from .models import (
    Entreprises,
    Participants,
    Formations,
    Formateurs,
    Salles,
    Sessions,
    Inscriptions,
    Invitations,
    Pointages,
)


# ==========================================
# 1. ENTREPRISES
# ==========================================

class EntreprisesSerializer(serializers.ModelSerializer):

    class Meta:
        model = Entreprises
        fields = '__all__'


# ==========================================
# 2. PARTICIPANTS
# ==========================================

class ParticipantsSerializer(serializers.ModelSerializer):

    nom_entreprise = serializers.CharField(
        source='id_entreprise.nom',
        read_only=True,
        default=None
    )

    class Meta:
        model = Participants
        fields = '__all__'


# ==========================================
# 3. FORMATIONS
# ==========================================

class FormationsSerializer(serializers.ModelSerializer):

    class Meta:
        model = Formations
        fields = '__all__'


# ==========================================
# 4. FORMATEURS
# ==========================================

class FormateursSerializer(serializers.ModelSerializer):

    class Meta:
        model = Formateurs
        fields = '__all__'


# ==========================================
# 5. SALLES
# ==========================================

class SallesSerializer(serializers.ModelSerializer):

    class Meta:
        model = Salles
        fields = '__all__'


# ==========================================
# 6. SESSIONS
# ==========================================

class SessionsSerializer(serializers.ModelSerializer):

    nom_formation = serializers.CharField(
        source='id_formation.nom_formation',
        read_only=True
    )

    nom_salle = serializers.CharField(
        source='id_salle.nom_salle',
        read_only=True
    )

    nom_formateur = serializers.CharField(
        source='id_formateur.nom_complet',
        read_only=True
    )

    class Meta:
        model = Sessions
        fields = '__all__'

    def validate(self, attrs):

        instance = self.instance

        def valeur(champ):
            return attrs.get(
                champ,
                getattr(instance, champ, None)
            )

        date = valeur('date_session')
        debut = valeur('heure_debut')
        fin = valeur('heure_fin')
        salle = valeur('id_salle')
        formateur = valeur('id_formateur')

        # Vérification des horaires
        if fin <= debut:
            raise serializers.ValidationError({
                'heure_fin':
                "L'heure de fin doit être supérieure "
                "à l'heure de début."
            })

        # Recherche des sessions qui se chevauchent
        conflits = Sessions.objects.filter(
            date_session=date,
            heure_debut__lt=fin,
            heure_fin__gt=debut
        )

        # Exclure la session en cours de modification
        if instance is not None:
            conflits = conflits.exclude(pk=instance.pk)

        erreurs = {}

        # Vérification de la disponibilité de la salle
        if conflits.filter(id_salle=salle).exists():
            erreurs['id_salle'] = (
                "Cette salle est déjà occupée "
                "pendant ce créneau."
            )

        # Vérification de la disponibilité du formateur
        if conflits.filter(id_formateur=formateur).exists():
            erreurs['id_formateur'] = (
                "Ce formateur est déjà occupé "
                "pendant ce créneau."
            )

        if erreurs:
            raise serializers.ValidationError(erreurs)

        return attrs


# ==========================================
# 7. INSCRIPTIONS
# ==========================================

class InscriptionsSerializer(serializers.ModelSerializer):

    nom_participant = serializers.CharField(
        source='id_participant.nom_complet',
        read_only=True
    )

    nom_formation = serializers.CharField(
        source='id_formation.nom_formation',
        read_only=True
    )

    class Meta:
        model = Inscriptions
        fields = '__all__'

    def validate_token_qr(self, value):
        if value is not None and not value.strip():
            return None
        return value


# ==========================================
# 8. INVITATIONS
# ==========================================

class InvitationsSerializer(serializers.ModelSerializer):

    nom_participant = serializers.CharField(
        source='id_inscription.id_participant.nom_complet',
        read_only=True
    )

    nom_formation = serializers.CharField(
        source='id_inscription.id_formation.nom_formation',
        read_only=True
    )

    class Meta:
        model = Invitations
        fields = '__all__'


# ==========================================
# 9. POINTAGES
# ==========================================

class PointagesSerializer(serializers.ModelSerializer):

    nom_participant = serializers.CharField(
        source='id_participant.nom_complet',
        read_only=True
    )

    nom_formation = serializers.CharField(
        source='id_formation.nom_formation',
        read_only=True
    )

    class Meta:
        model = Pointages
        fields = '__all__'

    def validate(self, attrs):

        instance = self.instance

        correspondances = [
            ('resto', 'nb_passages_resto'),
            ('session', 'nb_presences_salle'),
        ]

        for booleen, compteur in correspondances:

            # Si le compteur est modifié
            if compteur in attrs:

                nombre = attrs[compteur]

                if (
                    booleen in attrs
                    and attrs[booleen] != (nombre > 0)
                ):
                    raise serializers.ValidationError({
                        booleen:
                        "Le statut et le compteur "
                        "sont incohérents."
                    })

                attrs[booleen] = nombre > 0

            # Si seul le booléen est modifié
            elif booleen in attrs:

                ancien_nombre = getattr(
                    instance, compteur, 0
                )

                if attrs[booleen]:
                    attrs[compteur] = max(1, ancien_nombre)
                else:
                    attrs[compteur] = 0

        return attrs
