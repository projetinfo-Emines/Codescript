from django.db import models
from django.utils import timezone
from django.core.validators import MinValueValidator
from django.core.exceptions import ValidationError


# ==========================================
# 1. ENTREPRISES
# ==========================================

class Entreprises(models.Model):
    id_entreprise = models.AutoField(primary_key=True)
    nom = models.CharField(unique=True, max_length=150)
    type_organisme = models.CharField(
        max_length=50, blank=True, null=True
    )

    class Meta:
        managed = False
        db_table = 'entreprises'

    def __str__(self):
        return self.nom


# ==========================================
# 2. PARTICIPANTS
# ==========================================

class Participants(models.Model):
    id_participant = models.AutoField(primary_key=True)
    nom_complet = models.CharField(max_length=150)
    email = models.EmailField(
        unique=True, max_length=150,
        blank=True, null=True
    )
    matricule = models.CharField(
        unique=True, max_length=50,
        blank=True, null=True
    )
    id_entreprise = models.ForeignKey(
        Entreprises,
        models.DO_NOTHING,
        db_column='id_entreprise',
        blank=True,
        null=True
    )

    class Meta:
        managed = False
        db_table = 'participants'

    def __str__(self):
        return self.nom_complet


# ==========================================
# 3. FORMATIONS
# ==========================================

class Formations(models.Model):
    id_formation = models.AutoField(primary_key=True)
    nom_formation = models.CharField(max_length=150)
    description = models.TextField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'formations'

    def __str__(self):
        return self.nom_formation


# ==========================================
# 4. FORMATEURS
# ==========================================

class Formateurs(models.Model):
    id_formateur = models.AutoField(primary_key=True)
    nom_complet = models.CharField(max_length=150)
    email = models.EmailField(
        unique=True, max_length=150,
        blank=True, null=True
    )
    specialite = models.CharField(
        max_length=150, blank=True, null=True
    )

    class Meta:
        managed = False
        db_table = 'formateurs'

    def __str__(self):
        return self.nom_complet


# ==========================================
# 5. SALLES
# ==========================================

class Salles(models.Model):
    id_salle = models.AutoField(primary_key=True)
    nom_salle = models.CharField(
        unique=True, max_length=100
    )
    capacite = models.IntegerField(
        validators=[MinValueValidator(1)]
    )

    class Meta:
        managed = False
        db_table = 'salles'

    def __str__(self):
        return self.nom_salle


# ==========================================
# 6. SESSIONS
# ==========================================

class Sessions(models.Model):
    id_session = models.AutoField(primary_key=True)

    id_formation = models.ForeignKey(
        Formations,
        models.DO_NOTHING,
        db_column='id_formation'
    )
    id_salle = models.ForeignKey(
        Salles,
        models.DO_NOTHING,
        db_column='id_salle'
    )
    id_formateur = models.ForeignKey(
        Formateurs,
        models.DO_NOTHING,
        db_column='id_formateur'
    )

    date_session = models.DateField()
    heure_debut = models.TimeField()
    heure_fin = models.TimeField()

    class Meta:
        managed = False
        db_table = 'sessions'

    def clean(self):
        super().clean()

        if self.heure_debut and self.heure_fin:
            if self.heure_fin <= self.heure_debut:
                raise ValidationError({
                    'heure_fin':
                    "L'heure de fin doit être supérieure "
                    "à l'heure de début."
                })

    def __str__(self):
        return f"{self.id_formation} - {self.date_session}"


# ==========================================
# 7. INSCRIPTIONS
# ==========================================

class Inscriptions(models.Model):

    TYPES_INSCRIPTION = [
        ('prealable', 'Préalable'),
        ('sur_place', 'Sur place'),
    ]

    id_inscription = models.AutoField(primary_key=True)

    id_participant = models.ForeignKey(
        Participants,
        models.DO_NOTHING,
        db_column='id_participant'
    )
    id_formation = models.ForeignKey(
        Formations,
        models.DO_NOTHING,
        db_column='id_formation'
    )

    date_inscription = models.DateTimeField(
        default=timezone.now
    )
    type_inscription = models.CharField(
        max_length=20,
        choices=TYPES_INSCRIPTION
    )
    token_qr = models.CharField(
        unique=True, max_length=100,
        blank=True, null=True
    )

    class Meta:
        managed = False
        db_table = 'inscriptions'
        unique_together = (
            ('id_participant', 'id_formation'),
        )

    def __str__(self):
        return f"{self.id_participant} - {self.id_formation}"


# ==========================================
# 8. INVITATIONS
# ==========================================

class Invitations(models.Model):

    STATUTS_ENVOI = [
        ('a_envoyer', 'À envoyer'),
        ('envoyee', 'Envoyée'),
        ('echec', 'Échec'),
    ]

    id_invitation = models.AutoField(primary_key=True)

    id_inscription = models.ForeignKey(
        Inscriptions,
        models.DO_NOTHING,
        db_column='id_inscription'
    )

    date_envoi = models.DateTimeField(
        blank=True, null=True
    )
    statut_envoi = models.CharField(
        max_length=20,
        choices=STATUTS_ENVOI,
        default='a_envoyer'
    )
    tentatives = models.IntegerField(
        default=0,
        validators=[MinValueValidator(0)]
    )
    erreur_envoi = models.TextField(
        blank=True, null=True
    )

    class Meta:
        managed = False
        db_table = 'invitations'

    def __str__(self):
        return f"Invitation {self.id_invitation}"


# ==========================================
# 9. POINTAGES
# ==========================================

class Pointages(models.Model):
    id_pointage = models.AutoField(primary_key=True)

    id_participant = models.ForeignKey(
        Participants,
        models.DO_NOTHING,
        db_column='id_participant'
    )
    id_formation = models.ForeignKey(
        Formations,
        models.DO_NOTHING,
        db_column='id_formation'
    )

    resto = models.BooleanField(default=False)
    session = models.BooleanField(default=False)
    entree_cci = models.BooleanField(default=False)

    nb_passages_resto = models.IntegerField(
        default=0,
        validators=[MinValueValidator(0)]
    )
    nb_presences_salle = models.IntegerField(
        default=0,
        validators=[MinValueValidator(0)]
    )

    class Meta:
        managed = False
        db_table = 'pointages'
        unique_together = (
            ('id_participant', 'id_formation'),
        )

    def clean(self):
        super().clean()

        if self.resto != (self.nb_passages_resto > 0):
            raise ValidationError({
                'resto': "Présence restaurant incohérente "
                         "avec le nombre de passages."
            })

        if self.session != (self.nb_presences_salle > 0):
            raise ValidationError({
                'session': "Présence en salle incohérente "
                           "avec le compteur."
            })

    def __str__(self):
        return f"{self.id_participant} - {self.id_formation}"