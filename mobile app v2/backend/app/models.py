"""SQLAlchemy 2.0 ORM models aligned with MCD_BDD_UM6P_pointages_compteurs + utilisateurs."""

from datetime import date, datetime, time
from typing import Optional

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    Time,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class Entreprise(Base):
    __tablename__ = "entreprises"

    id_entreprise: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    nom: Mapped[str] = mapped_column(String(150), nullable=False, unique=True)
    type_organisme: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)

    participants: Mapped[list["Participant"]] = relationship(back_populates="entreprise")


class Participant(Base):
    __tablename__ = "participants"

    id_participant: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    nom_complet: Mapped[str] = mapped_column(String(150), nullable=False)
    email: Mapped[Optional[str]] = mapped_column(String(150), nullable=True, unique=True)
    matricule: Mapped[Optional[str]] = mapped_column(String(50), nullable=True, unique=True)
    id_entreprise: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("entreprises.id_entreprise"), nullable=True
    )

    entreprise: Mapped[Optional["Entreprise"]] = relationship(back_populates="participants")
    inscriptions: Mapped[list["Inscription"]] = relationship(back_populates="participant")
    pointages: Mapped[list["Pointage"]] = relationship(back_populates="participant")


class Formation(Base):
    __tablename__ = "formations"

    id_formation: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    nom_formation: Mapped[str] = mapped_column(String(150), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    sessions: Mapped[list["SessionFormation"]] = relationship(back_populates="formation")
    inscriptions: Mapped[list["Inscription"]] = relationship(back_populates="formation")
    pointages: Mapped[list["Pointage"]] = relationship(back_populates="formation")


class Formateur(Base):
    __tablename__ = "formateurs"

    id_formateur: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    nom_complet: Mapped[str] = mapped_column(String(150), nullable=False)
    email: Mapped[Optional[str]] = mapped_column(String(150), nullable=True, unique=True)
    specialite: Mapped[Optional[str]] = mapped_column(String(150), nullable=True)

    sessions: Mapped[list["SessionFormation"]] = relationship(back_populates="formateur")
    utilisateur: Mapped[Optional["Utilisateur"]] = relationship(back_populates="formateur")


class Salle(Base):
    __tablename__ = "salles"
    __table_args__ = (CheckConstraint("capacite > 0", name="chk_capacite"),)

    id_salle: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    nom_salle: Mapped[str] = mapped_column(String(100), nullable=False, unique=True)
    capacite: Mapped[int] = mapped_column(Integer, nullable=False)

    sessions: Mapped[list["SessionFormation"]] = relationship(back_populates="salle")


class SessionFormation(Base):
    __tablename__ = "sessions"
    __table_args__ = (CheckConstraint("heure_debut < heure_fin", name="chk_heures_session"),)

    id_session: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    id_formation: Mapped[int] = mapped_column(
        Integer, ForeignKey("formations.id_formation"), nullable=False
    )
    id_salle: Mapped[int] = mapped_column(
        Integer, ForeignKey("salles.id_salle"), nullable=False
    )
    id_formateur: Mapped[int] = mapped_column(
        Integer, ForeignKey("formateurs.id_formateur"), nullable=False
    )
    date_session: Mapped[date] = mapped_column(Date, nullable=False)
    heure_debut: Mapped[time] = mapped_column(Time, nullable=False)
    heure_fin: Mapped[time] = mapped_column(Time, nullable=False)

    formation: Mapped["Formation"] = relationship(back_populates="sessions")
    salle: Mapped["Salle"] = relationship(back_populates="sessions")
    formateur: Mapped["Formateur"] = relationship(back_populates="sessions")


class Inscription(Base):
    __tablename__ = "inscriptions"
    __table_args__ = (
        UniqueConstraint(
            "id_participant", "id_formation", name="uq_inscription_participant_formation"
        ),
        CheckConstraint(
            "type_inscription IN ('prealable', 'sur_place')",
            name="chk_type_inscription",
        ),
    )

    id_inscription: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    id_participant: Mapped[int] = mapped_column(
        Integer, ForeignKey("participants.id_participant"), nullable=False
    )
    id_formation: Mapped[int] = mapped_column(
        Integer, ForeignKey("formations.id_formation"), nullable=False
    )
    date_inscription: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.current_timestamp()
    )
    type_inscription: Mapped[str] = mapped_column(String(20), nullable=False)
    token_qr: Mapped[Optional[str]] = mapped_column(String(100), nullable=True, unique=True)

    participant: Mapped["Participant"] = relationship(back_populates="inscriptions")
    formation: Mapped["Formation"] = relationship(back_populates="inscriptions")
    invitations: Mapped[list["Invitation"]] = relationship(back_populates="inscription")


class Invitation(Base):
    __tablename__ = "invitations"
    __table_args__ = (
        CheckConstraint(
            "statut_envoi IN ('a_envoyer', 'envoyee', 'echec')",
            name="chk_statut_envoi",
        ),
        CheckConstraint("tentatives >= 0", name="chk_tentatives"),
    )

    id_invitation: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    id_inscription: Mapped[int] = mapped_column(
        Integer, ForeignKey("inscriptions.id_inscription"), nullable=False
    )
    date_envoi: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    statut_envoi: Mapped[str] = mapped_column(
        String(20), nullable=False, server_default="a_envoyer"
    )
    tentatives: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    erreur_envoi: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    inscription: Mapped["Inscription"] = relationship(back_populates="invitations")


class Pointage(Base):
    __tablename__ = "pointages"
    __table_args__ = (
        UniqueConstraint(
            "id_participant", "id_formation", name="uq_pointage_participant_formation"
        ),
        CheckConstraint("nb_passages_resto >= 0", name="chk_nb_passages_resto"),
        CheckConstraint("nb_presences_salle >= 0", name="chk_nb_presences_salle"),
        CheckConstraint("resto = (nb_passages_resto > 0)", name="chk_coherence_resto"),
        CheckConstraint("session = (nb_presences_salle > 0)", name="chk_coherence_session"),
    )

    id_pointage: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    id_participant: Mapped[int] = mapped_column(
        Integer, ForeignKey("participants.id_participant"), nullable=False
    )
    id_formation: Mapped[int] = mapped_column(
        Integer, ForeignKey("formations.id_formation"), nullable=False
    )
    resto: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")
    session: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")
    entree_cci: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")
    nb_passages_resto: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    nb_presences_salle: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")

    participant: Mapped["Participant"] = relationship(back_populates="pointages")
    formation: Mapped["Formation"] = relationship(back_populates="pointages")


class Utilisateur(Base):
    __tablename__ = "utilisateurs"
    __table_args__ = (
        CheckConstraint(
            "type_utilisateur IN ('SECURITE', 'FORMATEUR', 'RESTAU')",
            name="utilisateurs_type_utilisateur_check",
        ),
    )

    id_utilisateur: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    identifiant: Mapped[str] = mapped_column(String(100), nullable=False, unique=True)
    mot_de_passe_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    type_utilisateur: Mapped[str] = mapped_column(String(20), nullable=False)
    id_formateur: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("formateurs.id_formateur", ondelete="SET NULL"), nullable=True
    )

    formateur: Mapped[Optional["Formateur"]] = relationship(back_populates="utilisateur")
