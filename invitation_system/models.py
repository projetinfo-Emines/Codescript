"""
Data models module.
Contains SQLAlchemy 2.0 ORM models representing the complete normalized PostgreSQL schema,
as well as clean Pydantic DTOs for type-safe data transfer across the pipeline.
"""

from __future__ import annotations
import uuid
from datetime import date, datetime, timezone
from enum import Enum
from typing import List, Optional
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import (
    Boolean,
    Column,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    Index,
)
from sqlalchemy.orm import DeclarativeBase, relationship


# -----------------------------------------------------------------------------
# SQLAlchemy 2.0 Declarative ORM Base & Models
# -----------------------------------------------------------------------------

class Base(DeclarativeBase):
    """Base declarative class for all SQLAlchemy entities."""
    pass


class Employee(Base):
    """Employee entity. Represents internal OCP staff or external attendees."""

    __tablename__ = "employees"

    emp_id = Column(String(50), primary_key=True)
    full_name = Column(String(150), nullable=False)
    email = Column(String(255), unique=True, nullable=False, index=True)
    ocp_id = Column(String(50), unique=True, nullable=True)
    telephone = Column(String(30), nullable=True)

    # Relationships
    bookings = relationship("Booking", back_populates="employee", cascade="all, delete-orphan")
    pointages = relationship("Pointage", back_populates="employee", cascade="all, delete-orphan")

    def __repr__(self) -> str:
        status = f"OCP:{self.ocp_id}" if self.ocp_id else "External"
        return f"<Employee(emp_id='{self.emp_id}', name='{self.full_name}', status='{status}')>"


class Formateur(Base):
    """Instructor / Formateur entity (Internal OCP expert or external consultant)."""

    __tablename__ = "formateurs"

    id_formateur = Column(Integer, primary_key=True, autoincrement=True)
    nom = Column(String(100), nullable=False)
    prenom = Column(String(100), nullable=False)
    email = Column(String(255), unique=True, nullable=False)
    telephone = Column(String(30), nullable=True)
    specialite = Column(String(150), nullable=True)
    est_interne_ocp = Column(Boolean, default=False, nullable=False)
    ocp_id = Column(String(50), unique=True, nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)

    # Relationships
    sessions = relationship("Session", back_populates="formateur")

    @property
    def full_name(self) -> str:
        return f"{self.prenom} {self.nom}"

    def __repr__(self) -> str:
        return f"<Formateur(id={self.id_formateur}, name='{self.full_name}', spec='{self.specialite}')>"


class Salle(Base):
    """Training Room / Salle entity."""

    __tablename__ = "salles"

    salle_id = Column(Integer, primary_key=True, autoincrement=True)
    salle_name = Column(String(100), unique=True, nullable=False)
    capacity = Column(Integer, nullable=False)
    batiment = Column(String(100), nullable=True)
    etage = Column(String(50), nullable=True)

    # Relationships
    sessions = relationship("Session", back_populates="salle")

    def __repr__(self) -> str:
        return f"<Salle(id={self.salle_id}, name='{self.salle_name}', cap={self.capacity})>"


class Formation(Base):
    """Formation / Training program entity."""

    __tablename__ = "formations"

    formation_id = Column(Integer, primary_key=True, autoincrement=True)
    formation_name = Column(String(150), unique=True, nullable=False)
    description = Column(Text, nullable=True)
    volume_horaire = Column(Integer, default=0, nullable=True)

    # Relationships
    sessions = relationship("Session", back_populates="formation", cascade="all, delete-orphan")
    bookings = relationship("Booking", back_populates="formation", cascade="all, delete-orphan")

    def __repr__(self) -> str:
        return f"<Formation(id={self.formation_id}, name='{self.formation_name}')>"


class Session(Base):
    """Specific session slot scheduled for a training program in a designated room with an instructor."""

    __tablename__ = "sessions"
    __table_args__ = (
        UniqueConstraint("salle_id", "session_date", "creneau", name="uq_salle_horaire"),
        UniqueConstraint("id_formateur", "session_date", "creneau", name="uq_formateur_horaire"),
    )

    session_id = Column(Integer, primary_key=True, autoincrement=True)
    formation_id = Column(Integer, ForeignKey("formations.formation_id", ondelete="CASCADE"), nullable=False)
    salle_id = Column(Integer, ForeignKey("salles.salle_id", ondelete="RESTRICT"), nullable=False)
    id_formateur = Column(Integer, ForeignKey("formateurs.id_formateur", ondelete="RESTRICT"), nullable=False)
    session_date = Column(Date, nullable=False)
    creneau = Column(String(50), nullable=False)  # e.g., '08:30 - 10:30', '14:00 - 16:00'

    # Relationships
    formation = relationship("Formation", back_populates="sessions")
    salle = relationship("Salle", back_populates="sessions")
    formateur = relationship("Formateur", back_populates="sessions")

    def __repr__(self) -> str:
        return f"<Session(id={self.session_id}, date={self.session_date}, creneau='{self.creneau}')>"


class Booking(Base):
    """Booking entity linking an employee to a formation with a unique ticket token."""

    __tablename__ = "bookings"
    __table_args__ = (
        UniqueConstraint("emp_id", "formation_id", name="uq_emp_formation"),
    )

    booking_id = Column(Integer, primary_key=True, autoincrement=True)
    emp_id = Column(String(50), ForeignKey("employees.emp_id", ondelete="CASCADE"), nullable=False)
    formation_id = Column(Integer, ForeignKey("formations.formation_id", ondelete="CASCADE"), nullable=False)
    ticket_token = Column(
        Uuid(as_uuid=True),
        unique=True,
        nullable=False,
        default=uuid.uuid4,
    )
    is_checked_in = Column(Boolean, default=False, nullable=False)
    check_in_time = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)

    # Relationships
    employee = relationship("Employee", back_populates="bookings")
    formation = relationship("Formation", back_populates="bookings")

    def __repr__(self) -> str:
        return f"<Booking(id={self.booking_id}, emp='{self.emp_id}', token='{self.ticket_token}')>"


class Pointage(Base):
    """Daily check-in / pointage tracking across CCI entrance, sessions, and catering."""

    __tablename__ = "pointages"
    __table_args__ = (
        UniqueConstraint("emp_id", "visite_date", name="uq_emp_date_pointage"),
    )

    pointage_id = Column(Integer, primary_key=True, autoincrement=True)
    emp_id = Column(String(50), ForeignKey("employees.emp_id", ondelete="CASCADE"), nullable=False)
    visite_date = Column(Date, nullable=False)
    entree_cci = Column(Boolean, default=False, nullable=False)
    presence_session = Column(Boolean, default=False, nullable=False)
    restaurant = Column(Boolean, default=False, nullable=False)
    updated_at = Column(
        DateTime,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    # Relationships
    employee = relationship("Employee", back_populates="pointages")

    def __repr__(self) -> str:
        return f"<Pointage(id={self.pointage_id}, emp='{self.emp_id}', date={self.visite_date})>"


class CoordinatorReclamation(Base):
    """Coordinator grievance, reclamation, or support request archive."""

    __tablename__ = "coordinator_reclamations"

    reclamation_id = Column(Integer, primary_key=True, autoincrement=True)
    sender_email = Column(String(255), nullable=False, index=True)
    sender_name = Column(String(150), nullable=True)
    subject = Column(String(255), nullable=True)
    raw_email = Column(Text, nullable=False)
    resume = Column(Text, nullable=False)
    urgency = Column(String(20), default="MEDIUM", nullable=False)  # 'LOW', 'MEDIUM', 'HIGH', 'CRITICAL'
    detected_formation = Column(String(150), nullable=True)
    is_resolved = Column(Boolean, default=False, nullable=False)
    received_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)

    __table_args__ = (
        Index("idx_reclamations_status", "is_resolved", "urgency"),
    )

    def __repr__(self) -> str:
        return (
            f"<CoordinatorReclamation(id={self.reclamation_id}, sender='{self.sender_email}', "
            f"urgency='{self.urgency}', resolved={self.is_resolved})>"
        )


# -----------------------------------------------------------------------------
# Pydantic DTOs for Type-Safe Pipeline Transport
# -----------------------------------------------------------------------------

class EmployeeDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    emp_id: str
    full_name: str
    email: str
    ocp_id: Optional[str] = None
    telephone: Optional[str] = None

    @property
    def is_ocp_employee(self) -> bool:
        return bool(self.ocp_id and self.ocp_id.strip())

    @property
    def status_label(self) -> str:
        if self.is_ocp_employee:
            return f"Collaborateur OCP (Matricule: {self.ocp_id})"
        return "Participant Externe"


class FormateurDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id_formateur: int
    nom: str
    prenom: str
    email: str
    telephone: Optional[str] = None
    specialite: Optional[str] = None
    est_interne_ocp: bool = False
    ocp_id: Optional[str] = None

    @property
    def full_name(self) -> str:
        return f"{self.prenom} {self.nom}"


class SalleDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    salle_id: int
    salle_name: str
    capacity: int
    batiment: Optional[str] = None
    etage: Optional[str] = None


class FormationDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    formation_id: int
    formation_name: str
    description: Optional[str] = None
    volume_horaire: Optional[int] = 0


class SessionDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    session_id: int
    session_date: date
    creneau: str
    salle_name: str
    capacity: Optional[int] = None
    formateur_name: Optional[str] = None

    @property
    def day_of_week_index(self) -> int:
        return self.session_date.weekday()

    @property
    def day_name_fr(self) -> str:
        days = ["Lundi", "Mardi", "Mercredi", "Jeudi", "Vendredi", "Samedi", "Dimanche"]
        return days[self.day_of_week_index]

    @property
    def day_name_en(self) -> str:
        days = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
        return days[self.day_of_week_index]


class BookingItineraryDTO(BaseModel):
    """Complete itinerary and pass data needed to generate the PDF and send email."""
    model_config = ConfigDict(from_attributes=True)

    booking_id: int
    employee: EmployeeDTO
    formation: FormationDTO
    ticket_token: str
    is_checked_in: bool = False
    created_at: Optional[datetime] = None
    sessions: List[SessionDTO] = Field(default_factory=list)

    @property
    def formatted_token(self) -> str:
        return str(self.ticket_token)

    @property
    def short_token(self) -> str:
        tok = str(self.ticket_token)
        return tok[:8].upper() + "..." + tok[-8:].upper()


class CoordinatorReclamationDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    reclamation_id: Optional[int] = None
    sender_email: str
    sender_name: Optional[str] = None
    subject: Optional[str] = None
    raw_email: str
    resume: str
    urgency: str = "MEDIUM"
    detected_formation: Optional[str] = None
    is_resolved: bool = False
    received_at: Optional[datetime] = None
