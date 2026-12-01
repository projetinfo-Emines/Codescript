"""
Repository module for relational data access.
Executes optimized queries to retrieve booking itineraries, participant details,
and chronological training session schedules.
"""

import logging
from typing import List, Optional
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload
from invitation_system.models import (
    Booking,
    BookingItineraryDTO,
    Employee,
    EmployeeDTO,
    Formation,
    FormationDTO,
    Salle,
    Formateur,
    Session as TrainingSession,
    SessionDTO,
)

logger = logging.getLogger(__name__)


class BookingRepository:
    """Repository handling all database queries for participant passes and itineraries."""

    @staticmethod
    def get_itinerary_by_booking_id(db: Session, booking_id: int) -> Optional[BookingItineraryDTO]:
        """
        Retrieves complete itinerary for a single booking:
        - Participant information from employees
        - Program details from formations
        - Ticket token UUID from bookings
        - All linked training sessions ordered chronologically with room names & instructors
        """
        stmt = (
            select(Booking)
            .options(
                joinedload(Booking.employee),
                joinedload(Booking.formation),
            )
            .where(Booking.booking_id == booking_id)
        )
        booking = db.execute(stmt).scalars().first()
        if not booking:
            logger.warning(f"No booking found for booking_id={booking_id}")
            return None

        # Fetch chronological sessions for this formation
        sessions_stmt = (
            select(TrainingSession)
            .options(
                joinedload(TrainingSession.salle),
                joinedload(TrainingSession.formateur),
            )
            .where(TrainingSession.formation_id == booking.formation_id)
            .order_by(TrainingSession.session_date.asc(), TrainingSession.creneau.asc())
        )
        sessions_records = db.execute(sessions_stmt).scalars().all()

        return BookingRepository._map_to_dto(booking, sessions_records)

    @staticmethod
    def get_pending_itineraries(
        db: Session,
        formation_id: Optional[int] = None,
        only_unchecked_in: bool = True,
    ) -> List[BookingItineraryDTO]:
        """
        Retrieves itineraries for all pending bookings.
        Optionally filters by formation_id or check-in status.
        """
        stmt = (
            select(Booking)
            .options(
                joinedload(Booking.employee),
                joinedload(Booking.formation),
            )
        )
        if only_unchecked_in:
            stmt = stmt.where(Booking.is_checked_in.is_(False))

        if formation_id is not None:
            stmt = stmt.where(Booking.formation_id == formation_id)

        stmt = stmt.order_by(Booking.booking_id.asc())
        bookings = db.execute(stmt).scalars().all()

        results: List[BookingItineraryDTO] = []
        sessions_cache: dict[int, list[TrainingSession]] = {}

        for b in bookings:
            fid = b.formation_id
            if fid not in sessions_cache:
                s_stmt = (
                    select(TrainingSession)
                    .options(
                        joinedload(TrainingSession.salle),
                        joinedload(TrainingSession.formateur),
                    )
                    .where(TrainingSession.formation_id == fid)
                    .order_by(TrainingSession.session_date.asc(), TrainingSession.creneau.asc())
                )
                sessions_cache[fid] = list(db.execute(s_stmt).scalars().all())

            dto = BookingRepository._map_to_dto(b, sessions_cache[fid])
            results.append(dto)

        logger.info(f"Retrieved {len(results)} pending booking itineraries from database.")
        return results

    @staticmethod
    def _map_to_dto(booking: Booking, sessions: list[TrainingSession]) -> BookingItineraryDTO:
        """Helper to map ORM models to clean Pydantic DTO."""
        session_dtos = [
            SessionDTO(
                session_id=s.session_id,
                session_date=s.session_date,
                creneau=s.creneau,
                salle_name=s.salle.salle_name if s.salle else "Salle Non Définie",
                capacity=s.salle.capacity if s.salle else None,
                formateur_name=s.formateur.full_name if (s.formateur is not None) else None,
            )
            for s in sessions
        ]

        return BookingItineraryDTO(
            booking_id=booking.booking_id,
            employee=EmployeeDTO(
                emp_id=booking.employee.emp_id,
                full_name=booking.employee.full_name,
                email=booking.employee.email,
                ocp_id=booking.employee.ocp_id,
                telephone=booking.employee.telephone,
            ),
            formation=FormationDTO(
                formation_id=booking.formation.formation_id,
                formation_name=booking.formation.formation_name,
                description=booking.formation.description,
                volume_horaire=booking.formation.volume_horaire or 0,
            ),
            ticket_token=str(booking.ticket_token),
            is_checked_in=booking.is_checked_in,
            created_at=booking.created_at,
            sessions=session_dtos,
        )
