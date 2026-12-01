from datetime import datetime, date, time
from sqlalchemy import (
    Column, Integer, String, Text, Boolean, Date, Time, 
    DateTime, ForeignKey, UniqueConstraint, CheckConstraint
)
from sqlalchemy.orm import relationship
from app.database import Base

class Entreprise(Base):
    __tablename__ = "entreprises"

    id_entreprise = Column(Integer, primary_key=True, index=True)
    nom = Column(String(150), nullable=False, unique=True)
    type_organisme = Column(String(50), nullable=True)

    participants = relationship("Participant", back_populates="entreprise")


class Formation(Base):
    __tablename__ = "formations"

    id_formation = Column(Integer, primary_key=True, index=True)
    nom_formation = Column(String(150), nullable=False)
    description = Column(Text, nullable=True)

    sessions = relationship("SessionModel", back_populates="formation", cascade="all, delete-orphan")
    inscriptions = relationship("Inscription", back_populates="formation", cascade="all, delete-orphan")
    pointages = relationship("Pointage", back_populates="formation", cascade="all, delete-orphan")


class Participant(Base):
    __tablename__ = "participants"

    id_participant = Column(Integer, primary_key=True, index=True)
    nom_complet = Column(String(150), nullable=False)
    email = Column(String(150), unique=True, nullable=True)
    matricule = Column(String(50), unique=True, nullable=True, index=True)
    id_entreprise = Column(Integer, ForeignKey("entreprises.id_entreprise", ondelete="SET NULL"), nullable=True)

    entreprise = relationship("Entreprise", back_populates="participants")
    inscriptions = relationship("Inscription", back_populates="participant", cascade="all, delete-orphan")
    pointages = relationship("Pointage", back_populates="participant", cascade="all, delete-orphan")


class Formateur(Base):
    __tablename__ = "formateurs"

    id_formateur = Column(Integer, primary_key=True, index=True)
    nom_complet = Column(String(150), nullable=False)
    email = Column(String(150), unique=True, nullable=True)
    specialite = Column(String(150), nullable=True)

    sessions = relationship("SessionModel", back_populates="formateur")
    utilisateurs = relationship("Utilisateur", back_populates="formateur")


class Salle(Base):
    __tablename__ = "salles"

    id_salle = Column(Integer, primary_key=True, index=True)
    nom_salle = Column(String(100), nullable=False, unique=True)
    capacite = Column(Integer, nullable=False)

    sessions = relationship("SessionModel", back_populates="salle")


class SessionModel(Base):
    __tablename__ = "sessions"

    id_session = Column(Integer, primary_key=True, index=True)
    id_formation = Column(Integer, ForeignKey("formations.id_formation", ondelete="CASCADE"), nullable=False)
    id_salle = Column(Integer, ForeignKey("salles.id_salle", ondelete="RESTRICT"), nullable=False)
    id_formateur = Column(Integer, ForeignKey("formateurs.id_formateur", ondelete="RESTRICT"), nullable=False)
    date_session = Column(Date, nullable=False)
    heure_debut = Column(Time, nullable=False)
    heure_fin = Column(Time, nullable=False)

    formation = relationship("Formation", back_populates="sessions")
    salle = relationship("Salle", back_populates="sessions")
    formateur = relationship("Formateur", back_populates="sessions")


class Inscription(Base):
    __tablename__ = "inscriptions"

    id_inscription = Column(Integer, primary_key=True, index=True)
    id_participant = Column(Integer, ForeignKey("participants.id_participant", ondelete="CASCADE"), nullable=False)
    id_formation = Column(Integer, ForeignKey("formations.id_formation", ondelete="CASCADE"), nullable=False)
    date_inscription = Column(DateTime, nullable=False, default=datetime.utcnow)
    type_inscription = Column(String(20), nullable=False)  # 'prealable', 'sur_place'
    token_qr = Column(String(100), unique=True, nullable=True, index=True)

    __table_args__ = (
        UniqueConstraint('id_participant', 'id_formation', name='uq_inscription_participant_formation'),
    )

    participant = relationship("Participant", back_populates="inscriptions")
    formation = relationship("Formation", back_populates="inscriptions")
    invitations = relationship("Invitation", back_populates="inscription", cascade="all, delete-orphan")


class Invitation(Base):
    __tablename__ = "invitations"

    id_invitation = Column(Integer, primary_key=True, index=True)
    id_inscription = Column(Integer, ForeignKey("inscriptions.id_inscription", ondelete="CASCADE"), nullable=False)
    date_envoi = Column(DateTime, nullable=True)
    statut_envoi = Column(String(20), nullable=False, default="a_envoyer")  # 'a_envoyer', 'envoyee', 'echec'
    tentatives = Column(Integer, nullable=False, default=0)
    erreur_envoi = Column(Text, nullable=True)

    inscription = relationship("Inscription", back_populates="invitations")


class Pointage(Base):
    __tablename__ = "pointages"

    id_pointage = Column(Integer, primary_key=True, index=True)
    id_participant = Column(Integer, ForeignKey("participants.id_participant", ondelete="CASCADE"), nullable=False)
    id_formation = Column(Integer, ForeignKey("formations.id_formation", ondelete="CASCADE"), nullable=False)
    resto = Column(Boolean, nullable=False, default=False)
    session = Column(Boolean, nullable=False, default=False)
    entree_cci = Column(Boolean, nullable=False, default=False)
    nb_passages_resto = Column(Integer, nullable=False, default=0)
    nb_presences_salle = Column(Integer, nullable=False, default=0)
    derniere_mise_a_jour = Column(DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)

    __table_args__ = (
        UniqueConstraint('id_participant', 'id_formation', name='uq_pointage_participant_formation'),
    )

    participant = relationship("Participant", back_populates="pointages")
    formation = relationship("Formation", back_populates="pointages")


class Utilisateur(Base):
    __tablename__ = "utilisateurs"

    id_utilisateur = Column(Integer, primary_key=True, index=True)
    identifiant = Column(String(100), nullable=False, unique=True, index=True)
    mot_de_passe_hash = Column(String(255), nullable=False)
    type_utilisateur = Column(String(20), nullable=False)  # 'SECURITE', 'FORMATEUR', 'RESTAU'
    id_formateur = Column(Integer, ForeignKey("formateurs.id_formateur", ondelete="SET NULL"), nullable=True)

    formateur = relationship("Formateur", back_populates="utilisateurs")


class ScanLog(Base):
    __tablename__ = "scan_logs"

    id_scan = Column(Integer, primary_key=True, index=True)
    id_participant = Column(Integer, ForeignKey("participants.id_participant", ondelete="CASCADE"), nullable=True)
    id_formation = Column(Integer, ForeignKey("formations.id_formation", ondelete="CASCADE"), nullable=True)
    id_utilisateur = Column(Integer, ForeignKey("utilisateurs.id_utilisateur", ondelete="SET NULL"), nullable=True)
    scan_type = Column(String(20), nullable=False)  # 'ENTREE_CCI', 'SESSION_SALLE', 'RESTAURATION'
    methode_pointage = Column(String(30), nullable=False)  # 'QR_CODE', 'OCR_BADGE', 'OCR_EMARGEMENT', 'MANUEL'
    timestamp_scan = Column(DateTime, nullable=False, default=datetime.utcnow)
    succes = Column(Boolean, nullable=False, default=True)
    details = Column(Text, nullable=True)
