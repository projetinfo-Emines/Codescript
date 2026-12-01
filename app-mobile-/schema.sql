-- ==============================================================================
-- SCHEMA DDL: Training & Attendance Management System (EMINES / UM6P)
-- Database: um6p_attendance
-- ==============================================================================

CREATE EXTENSION IF NOT EXISTS pg_trgm;

-- 1. ENTREPRISES
CREATE TABLE IF NOT EXISTS entreprises (
    id_entreprise SERIAL PRIMARY KEY,
    nom VARCHAR(150) NOT NULL UNIQUE,
    type_organisme VARCHAR(50)
);

-- 2. FORMATIONS
CREATE TABLE IF NOT EXISTS formations (
    id_formation SERIAL PRIMARY KEY,
    nom_formation VARCHAR(150) NOT NULL,
    description TEXT
);

-- 3. PARTICIPANTS
-- NOTE: 'matricule' stores the physical badge ID scanned by OCR.
CREATE TABLE IF NOT EXISTS participants (
    id_participant SERIAL PRIMARY KEY,
    nom_complet VARCHAR(150) NOT NULL,
    email VARCHAR(150) UNIQUE,
    matricule VARCHAR(50) UNIQUE,
    id_entreprise INTEGER REFERENCES entreprises(id_entreprise) ON DELETE SET NULL
);

-- Index for trigram fuzzy search on nom_complet and matricule
CREATE INDEX IF NOT EXISTS idx_participants_nom_trgm ON participants USING gin (nom_complet gin_trgm_ops);
CREATE INDEX IF NOT EXISTS idx_participants_matricule ON participants (matricule);

-- 4. FORMATEURS
CREATE TABLE IF NOT EXISTS formateurs (
    id_formateur SERIAL PRIMARY KEY,
    nom_complet VARCHAR(150) NOT NULL,
    email VARCHAR(150) UNIQUE,
    specialite VARCHAR(150)
);

-- 5. SALLES
CREATE TABLE IF NOT EXISTS salles (
    id_salle SERIAL PRIMARY KEY,
    nom_salle VARCHAR(100) NOT NULL UNIQUE,
    capacite INTEGER NOT NULL CHECK (capacite > 0)
);

-- 6. SESSIONS
CREATE TABLE IF NOT EXISTS sessions (
    id_session SERIAL PRIMARY KEY,
    id_formation INTEGER NOT NULL REFERENCES formations(id_formation) ON DELETE CASCADE,
    id_salle INTEGER NOT NULL REFERENCES salles(id_salle) ON DELETE RESTRICT,
    id_formateur INTEGER NOT NULL REFERENCES formateurs(id_formateur) ON DELETE RESTRICT,
    date_session DATE NOT NULL,
    heure_debut TIME NOT NULL,
    heure_fin TIME NOT NULL,
    CONSTRAINT chk_session_heures CHECK (heure_debut < heure_fin)
);

-- 7. INSCRIPTIONS
CREATE TABLE IF NOT EXISTS inscriptions (
    id_inscription SERIAL PRIMARY KEY,
    id_participant INTEGER NOT NULL REFERENCES participants(id_participant) ON DELETE CASCADE,
    id_formation INTEGER NOT NULL REFERENCES formations(id_formation) ON DELETE CASCADE,
    date_inscription TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    type_inscription VARCHAR(20) NOT NULL CHECK (type_inscription IN ('prealable', 'sur_place')),
    token_qr VARCHAR(100) UNIQUE,
    CONSTRAINT uq_inscription_participant_formation UNIQUE (id_participant, id_formation)
);

CREATE INDEX IF NOT EXISTS idx_inscriptions_token_qr ON inscriptions (token_qr);

-- 8. INVITATIONS
CREATE TABLE IF NOT EXISTS invitations (
    id_invitation SERIAL PRIMARY KEY,
    id_inscription INTEGER NOT NULL REFERENCES inscriptions(id_inscription) ON DELETE CASCADE,
    date_envoi TIMESTAMP,
    statut_envoi VARCHAR(20) NOT NULL DEFAULT 'a_envoyer' CHECK (statut_envoi IN ('a_envoyer', 'envoyee', 'echec')),
    tentatives INTEGER NOT NULL DEFAULT 0,
    erreur_envoi TEXT
);

-- 9. POINTAGES (Cumulative tracking per participant and formation)
CREATE TABLE IF NOT EXISTS pointages (
    id_pointage SERIAL PRIMARY KEY,
    id_participant INTEGER NOT NULL REFERENCES participants(id_participant) ON DELETE CASCADE,
    id_formation INTEGER NOT NULL REFERENCES formations(id_formation) ON DELETE CASCADE,
    resto BOOLEAN NOT NULL DEFAULT FALSE,
    session BOOLEAN NOT NULL DEFAULT FALSE,
    entree_cci BOOLEAN NOT NULL DEFAULT FALSE,
    nb_passages_resto INTEGER NOT NULL DEFAULT 0 CHECK (nb_passages_resto >= 0),
    nb_presences_salle INTEGER NOT NULL DEFAULT 0 CHECK (nb_presences_salle >= 0),
    derniere_mise_a_jour TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_pointage_participant_formation UNIQUE (id_participant, id_formation)
);

-- 10. UTILISATEURS (Role-Based Access Control)
CREATE TABLE IF NOT EXISTS utilisateurs (
    id_utilisateur SERIAL PRIMARY KEY,
    identifiant VARCHAR(100) NOT NULL UNIQUE,
    mot_de_passe_hash VARCHAR(255) NOT NULL,
    type_utilisateur VARCHAR(20) NOT NULL CHECK (type_utilisateur IN ('SECURITE', 'FORMATEUR', 'RESTAU')),
    id_formateur INTEGER REFERENCES formateurs(id_formateur) ON DELETE SET NULL
);

-- Create a log / audit trail for individual scan events
CREATE TABLE IF NOT EXISTS scan_logs (
    id_scan SERIAL PRIMARY KEY,
    id_participant INTEGER REFERENCES participants(id_participant) ON DELETE CASCADE,
    id_formation INTEGER REFERENCES formations(id_formation) ON DELETE CASCADE,
    id_utilisateur INTEGER REFERENCES utilisateurs(id_utilisateur) ON DELETE SET NULL,
    scan_type VARCHAR(20) NOT NULL CHECK (scan_type IN ('ENTREE_CCI', 'SESSION_SALLE', 'RESTAURATION')),
    methode_pointage VARCHAR(30) NOT NULL CHECK (methode_pointage IN ('QR_CODE', 'OCR_BADGE', 'OCR_EMARGEMENT', 'MANUEL')),
    timestamp_scan TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    succes BOOLEAN NOT NULL DEFAULT TRUE,
    details TEXT
);
