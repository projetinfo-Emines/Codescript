from typing import List, Optional
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Participant, Inscription, Pointage, Utilisateur, ScanLog
from app.schemas import (
    ExtractedBadgeData,
    HandwrittenSheetOCRResponse,
    CommitAttendanceBatchRequest,
    CheckInResult,
    ParticipantResponse
)
from app.auth import get_current_user, require_roles
from app.services.ocr_agent import vision_agent

router = APIRouter(prefix="/vision", tags=["Vision AI OCR Agent"])

@router.post("/badge-scan")
async def scan_badge_image(
    file: UploadFile = File(...),
    id_formation: Optional[int] = Form(None),
    db: Session = Depends(get_db),
    current_user: Utilisateur = Depends(get_current_user)
):
    """
    Zero-shot physical badge OCR. Extracts matricule, name, and verifies against DB.
    """
    image_bytes = await file.read()
    if not image_bytes:
        raise HTTPException(status_code=400, detail="Fichier image vide ou corrompu")

    extracted: ExtractedBadgeData = await vision_agent.extract_badge_ocr(image_bytes)

    # Search for matching participant by extracted matricule or full name
    participant = None
    if extracted.matricule:
        participant = db.query(Participant).filter(Participant.matricule.ilike(f"%{extracted.matricule.strip()}%")).first()
    
    if not participant and extracted.nom_complet:
        from app.services.fuzzy_matcher import search_participant_trgm
        matches = search_participant_trgm(db, query_name=extracted.nom_complet, id_formation=id_formation, limit=1)
        if matches:
            participant = db.query(Participant).filter(Participant.id_participant == matches[0]["id_participant"]).first()

    matched_resp = None
    if participant:
        matched_resp = ParticipantResponse(
            id_participant=participant.id_participant,
            nom_complet=participant.nom_complet,
            email=participant.email,
            matricule=participant.matricule,
            id_entreprise=participant.id_entreprise,
            nom_entreprise=participant.entreprise.nom if participant.entreprise else None
        )

    return {
        "extracted": extracted,
        "matched_participant": matched_resp,
        "found": participant is not None
    }


@router.post("/sheet-scan", response_model=HandwrittenSheetOCRResponse)
async def scan_handwritten_sheet(
    id_formation: int = Form(...),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: Utilisateur = Depends(require_roles(["FORMATEUR", "SECURITE"]))
):
    """
    Zero-shot handwritten attendance sheet (feuille d'émargement) OCR.
    Extracts handwritten names and signatures, performs deterministic fuzzy matching against
    registered participants for the formation, and returns a reviewable table.
    """
    image_bytes = await file.read()
    if not image_bytes:
        raise HTTPException(status_code=400, detail="Fichier image vide")

    # Fetch registered candidates for this formation
    inscriptions = (
        db.query(Inscription, Participant, Pointage)
        .join(Participant, Participant.id_participant == Inscription.id_participant)
        .outerjoin(Pointage, (Pointage.id_participant == Participant.id_participant) & (Pointage.id_formation == id_formation))
        .filter(Inscription.id_formation == id_formation)
        .all()
    )

    db_candidates = []
    for insc, part, ptg in inscriptions:
        db_candidates.append({
            "id_participant": part.id_participant,
            "nom_complet": part.nom_complet,
            "matricule": part.matricule,
            "nom_entreprise": part.entreprise.nom if part.entreprise else None,
            "deja_present": ptg.session if ptg else False
        })

    result = await vision_agent.extract_handwritten_sheet_ocr(
        image_bytes=image_bytes,
        db_candidates=db_candidates,
        id_formation=id_formation
    )
    return result


@router.post("/sheet-commit")
def commit_sheet_attendance(
    req: CommitAttendanceBatchRequest,
    db: Session = Depends(get_db),
    current_user: Utilisateur = Depends(require_roles(["FORMATEUR", "SECURITE"]))
):
    """
    Commits presence for all confirmed participants from the handwritten sheet review.
    """
    updated_count = 0
    now = datetime.utcnow()

    for pid in req.participant_ids:
        ptg = (
            db.query(Pointage)
            .filter(
                Pointage.id_participant == pid,
                Pointage.id_formation == req.id_formation
            )
            .first()
        )
        if not ptg:
            ptg = Pointage(
                id_participant=pid,
                id_formation=req.id_formation,
                session=True,
                nb_presences_salle=1,
                derniere_mise_a_jour=now
            )
            db.add(ptg)
            updated_count += 1
        else:
            if not ptg.session:
                ptg.session = True
                ptg.nb_presences_salle += 1
                ptg.derniere_mise_a_jour = now
                updated_count += 1

        # Audit log
        scan_log = ScanLog(
            id_participant=pid,
            id_formation=req.id_formation,
            id_utilisateur=current_user.id_utilisateur,
            scan_type="SESSION_SALLE",
            methode_pointage="OCR_EMARGEMENT",
            succes=True,
            details=f"Émargement validé par OCR feuille d'émargement"
        )
        db.add(scan_log)

    db.commit()

    return {
        "success": True,
        "message": f"{updated_count} présences enregistrées avec succès depuis la feuille d'émargement",
        "updated_count": updated_count,
        "id_formation": req.id_formation
    }
