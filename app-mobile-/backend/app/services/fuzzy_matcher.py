from typing import List, Dict, Any, Optional, Tuple
from rapidfuzz import fuzz, process
from sqlalchemy.orm import Session
from sqlalchemy import text
from app.models import Participant, Inscription

def find_best_participant_match(
    detected_name: str,
    db_candidates: List[Dict[str, Any]],
    threshold: float = 60.0
) -> Tuple[Optional[Dict[str, Any]], float]:
    """
    Fuzzy match a detected handwritten name against registered candidates in memory
    using rapidfuzz token_sort_ratio and weighted partial ratio.
    """
    if not detected_name or not db_candidates:
        return None, 0.0

    names = [c["nom_complet"] for c in db_candidates]
    result = process.extractOne(
        detected_name,
        names,
        scorer=fuzz.token_sort_ratio
    )
    
    if result:
        best_name, score, index = result
        if score >= threshold:
            return db_candidates[index], float(score)
            
    # Try with partial_ratio for cases with missing middle names or titles
    result_partial = process.extractOne(
        detected_name,
        names,
        scorer=fuzz.partial_ratio
    )
    if result_partial:
        best_name, score, index = result_partial
        # Require higher threshold for partial matches
        if score >= max(threshold + 15.0, 75.0):
            return db_candidates[index], float(score)

    return None, 0.0

def search_participant_trgm(
    db: Session,
    query_name: str,
    id_formation: Optional[int] = None,
    limit: int = 5
) -> List[Dict[str, Any]]:
    """
    Deterministic fuzzy matching against PostgreSQL using pg_trgm similarity operator %.
    """
    clean_query = query_name.strip()
    if not clean_query:
        return []

    if id_formation:
        sql = text("""
            SELECT 
                p.id_participant,
                p.nom_complet,
                p.matricule,
                p.email,
                e.nom as nom_entreprise,
                similarity(p.nom_complet, :query) AS sim
            FROM participants p
            JOIN inscriptions i ON i.id_participant = p.id_participant
            LEFT JOIN entreprises e ON e.id_entreprise = p.id_entreprise
            WHERE i.id_formation = :id_formation
              AND (p.nom_complet % :query OR p.matricule ILIKE :mat_query OR similarity(p.nom_complet, :query) > 0.25)
            ORDER BY sim DESC
            LIMIT :limit
        """)
        params = {
            "query": clean_query,
            "mat_query": f"%{clean_query}%",
            "id_formation": id_formation,
            "limit": limit
        }
    else:
        sql = text("""
            SELECT 
                p.id_participant,
                p.nom_complet,
                p.matricule,
                p.email,
                e.nom as nom_entreprise,
                similarity(p.nom_complet, :query) AS sim
            FROM participants p
            LEFT JOIN entreprises e ON e.id_entreprise = p.id_entreprise
            WHERE (p.nom_complet % :query OR p.matricule ILIKE :mat_query OR similarity(p.nom_complet, :query) > 0.25)
            ORDER BY sim DESC
            LIMIT :limit
        """)
        params = {
            "query": clean_query,
            "mat_query": f"%{clean_query}%",
            "limit": limit
        }

    rows = db.execute(sql, params).mappings().all()
    return [dict(r) for r in rows]
