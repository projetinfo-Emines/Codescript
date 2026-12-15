export type UserRole = 'SECURITE' | 'FORMATEUR' | 'RESTAU';
export type TargetField = 'session' | 'resto' | 'entree_cci';

export function getAllowedTargetFieldForRole(role: UserRole): TargetField {
  if (role === 'FORMATEUR') return 'session';
  if (role === 'RESTAU') return 'resto';
  return 'entree_cci';
}

export interface UserInfo {
  id_utilisateur: number;
  identifiant: string;
  type_utilisateur: UserRole;
  id_formateur: number | null;
  nom_affiche: string;
  allowed_target_field?: TargetField | null;
}

export interface LoginResponse {
  access_token: string;
  token_type: string;
  user: UserInfo;
}

export interface HealthResponse {
  status: string;
  database: string;
  ollama: string;
  ollama_model: string;
  ollama_model_ready: boolean;
}

export interface Entreprise {
  id_entreprise: number;
  nom: string;
  type_organisme: string | null;
}

export interface Formation {
  id_formation: number;
  nom_formation: string;
  description: string | null;
  prochaine_session_date: string | null;
  prochaine_session_debut: string | null;
  prochaine_session_fin: string | null;
  salle_nom: string | null;
  formateur_nom: string | null;
  capacite: number | null;
  inscrits_count: number;
  presents_count: number;
}

export interface RecentPointage {
  id_pointage: number;
  id_participant: number;
  id_formation: number;
  nom_complet: string;
  matricule: string | null;
  entreprise_nom: string | null;
  nom_formation: string;
  entree_cci: boolean;
  session: boolean;
  resto: boolean;
  nb_presences_salle: number;
  nb_passages_resto: number;
}

export interface DashboardSummary {
  user: UserInfo;
  active_formation: Formation | null;
  total_inscrits: number;
  total_emarges: number;
  total_entree_cci: number;
  total_session: number;
  total_resto: number;
  recent_pointages: RecentPointage[];
}

export interface ScanQrResponse {
  id_participant: number;
  nom_complet: string;
  matricule: string | null;
  email: string | null;
  entreprise_nom: string | null;
  entreprise_type: string | null;
  id_formation: number;
  nom_formation: string;
  salle_nom: string | null;
  date_session: string | null;
  heure_debut: string | null;
  heure_fin: string | null;
  id_inscription: number;
  type_inscription: string;
  token_qr: string;
  already_checked_in: boolean;
}

export interface CheckinQrResponse {
  message: string;
  checked_in_at: string;
  id_pointage: number;
  id_participant: number;
  nom_complet: string;
  matricule: string | null;
  entreprise_nom: string | null;
  id_formation: number;
  nom_formation: string;
  salle_nom: string | null;
  entree_cci: boolean;
  session: boolean;
  resto: boolean;
}

export interface BadgeOcrData {
  matricule: string;
  nom_complet: string;
  entreprise: string | null;
  confidence: number;
}

export interface ParticipantSummary {
  id_participant: number;
  nom_complet: string;
  matricule: string | null;
  email: string | null;
  id_entreprise: number | null;
  entreprise_nom: string | null;
}

export interface AgentCandidateInfo {
  id_participant: number;
  nom_complet: string;
  matricule: string | null;
  email?: string | null;
  entreprise_nom: string | null;
  match_score: number;
  inscribed_in_formation: boolean;
}

export interface AgentExtractedData {
  extracted_text: string;
  extracted_matricule?: string | null;
  entreprise?: string | null;
  is_signed?: boolean | null;
  ocr_confidence?: number | null;
  match_score?: number | null;
}

export interface AgentReviewMessage {
  message_id: string;
  agent_source: string;
  agent_version: string;
  issue_type: string;
  severity: string;
  status: string;
  created_at: string;
  summary: string;
  details: string;
  extracted_data: AgentExtractedData;
  candidates: AgentCandidateInfo[];
  context: {
    flow: string;
    id_formation: number | null;
    nom_formation: string | null;
    target_field: TargetField;
    user_role: UserRole;
    triggered_by_user_id: number | null;
    triggered_by_identifiant: string | null;
  };
  human_validation: {
    required: boolean;
    recommended_action: string;
    allowed_actions: string[];
    suggested_candidate_id: number | null;
    payload_template: Record<string, unknown>;
  };
}

export interface ScanBadgeResponse {
  exists_in_db: boolean;
  ocr: BadgeOcrData;
  participant: ParticipantSummary | null;
  formations: Formation[];
  entreprises: Entreprise[];
  ocr_uncertain?: boolean;
  uncertainty_reason?: string | null;
  possible_matches?: AgentCandidateInfo[];
  agent_messages?: AgentReviewMessage[];
}

export interface ConfirmBadgePayload {
  exists_in_db: boolean;
  id_participant?: number | null;
  matricule?: string | null;
  nom_complet?: string | null;
  email?: string | null;
  id_entreprise?: number | null;
  entreprise_nom?: string | null;
  id_formation: number;
  validate_attendance: boolean;
}

export interface ConfirmBadgeResponse {
  message: string;
  created_participant: boolean;
  participant: ParticipantSummary;
  id_formation: number;
  nom_formation: string;
  type_inscription: string;
  entree_cci: boolean;
  id_pointage: number | null;
}

export interface SheetRecognizedRow {
  id_participant: number;
  nom_complet: string;
  matricule: string | null;
  entreprise_nom: string | null;
  extracted_text: string;
  is_signed: boolean;
  match_score: number;
  ocr_confidence?: number;
  uncertain: boolean;
  uncertainty_reason?: string | null;
  auto_selectable?: boolean;
  inscribed_in_formation: boolean;
  already_marked: boolean;
  recently_marked: boolean;
}

export interface SheetUnmatchedRow {
  extracted_text: string;
  is_signed: boolean;
  best_candidate_id: number | null;
  best_candidate_name: string | null;
  match_score: number;
  ocr_confidence?: number;
  issue_type?: string;
  candidates?: AgentCandidateInfo[];
  reason: string;
}

export interface VisionDecision {
  message_id: number;
  status: string;
  source_type: 'recognized' | 'unmatched';
  row_index: number;
  detected_name: string;
  selected_identity_id: number | null;
  ignored: boolean;
  is_signed: boolean;
}

export interface VisionDecisionsResponse {
  scan_id: string;
  waiting: number;
  decisions: VisionDecision[];
}

export interface ScanSheetResponse {
  scan_id: string;
  vision_status: string;
  vision_pending_count: number;
  vision_message_ids: number[];
  vision_detail: string | null;
  id_formation: number;
  nom_formation: string;
  target_field: TargetField;
  total_detected: number;
  recognized_count: number;
  unmatched_count: number;
  uncertain_count?: number;
  ambiguous_count?: number;
  recognized: SheetRecognizedRow[];
  unmatched: SheetUnmatchedRow[];
  all_participants: ParticipantSummary[];
  agent_messages?: AgentReviewMessage[];
}

export interface CommitSheetResponse {
  message: string;
  id_formation: number;
  target_field: TargetField;
  committed_ids: number[];
  committed_count: number;
  skipped_cooldown: number[];
  details: Array<{
    id_participant: number;
    nom_complet: string;
    id_pointage: number;
    entree_cci: boolean;
    session: boolean;
    resto: boolean;
    nb_presences_salle: number;
    nb_passages_resto: number;
  }>;
}

export interface AgentMessageReportPayload {
  issue_type: string;
  summary: string;
  details: string;
  id_formation?: number | null;
  nom_formation?: string | null;
  target_field?: TargetField | null;
  extracted_data?: AgentExtractedData;
  candidates?: AgentCandidateInfo[];
  recommended_action?: string;
  suggested_candidate_id?: number | null;
}

export interface AgentMessageReportResponse {
  queued: boolean;
  message: string;
  agent_message: AgentReviewMessage;
}

export class ApiError extends Error {
  status: number;
  constructor(message: string, status: number) {
    super(message);
    this.status = status;
  }
}

const STORAGE_URL_KEY = 'um6p_api_base_url';
const STORAGE_TOKEN_KEY = 'um6p_auth_token';
const STORAGE_USER_KEY = 'um6p_auth_user';

export function normalizeBaseUrl(rawUrl: string): string {
  let clean = (rawUrl || '').trim();
  if (!clean) return 'http://localhost:8000';
  if (!/^https?:\/\//i.test(clean)) {
    clean = `http://${clean}`;
  }
  clean = clean.replace(/\/+$/, '');
  if (clean.toLowerCase().endsWith('/api')) {
    clean = clean.slice(0, -4);
  }
  return clean;
}

export function getDefaultServerUrl(): string {
  const envUrl = import.meta.env.VITE_API_BASE_URL as string | undefined;
  if (envUrl && envUrl.trim()) {
    return normalizeBaseUrl(envUrl);
  }
  if (typeof window !== 'undefined' && window.location?.hostname) {
    const host = window.location.hostname;
    if (host && host !== 'localhost' && host !== '127.0.0.1') {
      return `http://${host}:8000`;
    }
  }
  return 'http://localhost:8000';
}

export function getServerUrl(): string {
  if (typeof window === 'undefined') return getDefaultServerUrl();
  const saved = window.localStorage.getItem(STORAGE_URL_KEY);
  return saved ? normalizeBaseUrl(saved) : getDefaultServerUrl();
}

export function setServerUrl(url: string): string {
  const normalized = normalizeBaseUrl(url);
  if (typeof window !== 'undefined') {
    window.localStorage.setItem(STORAGE_URL_KEY, normalized);
  }
  return normalized;
}

export function getStoredToken(): string | null {
  if (typeof window === 'undefined') return null;
  return window.localStorage.getItem(STORAGE_TOKEN_KEY);
}

export function getStoredUser(): UserInfo | null {
  if (typeof window === 'undefined') return null;
  const raw = window.localStorage.getItem(STORAGE_USER_KEY);
  if (!raw) return null;
  try {
    return JSON.parse(raw) as UserInfo;
  } catch {
    return null;
  }
}

export function saveAuthSession(token: string, user: UserInfo): void {
  if (typeof window === 'undefined') return;
  window.localStorage.setItem(STORAGE_TOKEN_KEY, token);
  window.localStorage.setItem(STORAGE_USER_KEY, JSON.stringify(user));
}

export function clearAuthSession(): void {
  if (typeof window === 'undefined') return;
  window.localStorage.removeItem(STORAGE_TOKEN_KEY);
  window.localStorage.removeItem(STORAGE_USER_KEY);
}

let onUnauthorizedCallback: (() => void) | null = null;
export function registerUnauthorizedHandler(cb: (() => void) | null): void {
  onUnauthorizedCallback = cb;
}

async function apiRequest<T>(
  path: string,
  options: RequestInit = {},
  overrideBaseUrl?: string,
  requiresAuth = true,
): Promise<T> {
  const base = overrideBaseUrl ? normalizeBaseUrl(overrideBaseUrl) : getServerUrl();
  const url = `${base}/api${path.startsWith('/') ? path : `/${path}`}`;

  const headers = new Headers(options.headers || {});
  if (!(options.body instanceof FormData) && !headers.has('Content-Type')) {
    headers.set('Content-Type', 'application/json');
  }

  if (requiresAuth) {
    const token = getStoredToken();
    if (token) {
      headers.set('Authorization', `Bearer ${token}`);
    }
  }

  let response: Response;
  try {
    response = await fetch(url, { ...options, headers });
  } catch {
    throw new ApiError(
      `Impossible de joindre le serveur (${base}). Vérifiez l'URL serveur et votre connexion réseau.`,
      0,
    );
  }

  if (!response.ok) {
    let detail = `Erreur HTTP ${response.status}`;
    try {
      const errBody = await response.json();
      if (errBody?.detail) {
        detail = typeof errBody.detail === 'string' ? errBody.detail : JSON.stringify(errBody.detail);
      }
    } catch {
      const textBody = await response.text().catch(() => '');
      if (textBody) detail = textBody;
    }

    if (response.status === 401 && requiresAuth) {
      clearAuthSession();
      onUnauthorizedCallback?.();
    }
    throw new ApiError(detail, response.status);
  }

  return (await response.json()) as T;
}

export const api = {
  health(customBaseUrl?: string): Promise<HealthResponse> {
    return apiRequest<HealthResponse>('/health', { method: 'GET' }, customBaseUrl, false);
  },

  async login(identifiant: string, mot_de_passe: string): Promise<LoginResponse> {
    const data = await apiRequest<LoginResponse>(
      '/auth/login',
      {
        method: 'POST',
        body: JSON.stringify({ identifiant, mot_de_passe }),
      },
      undefined,
      false,
    );
    saveAuthSession(data.access_token, data.user);
    return data;
  },

  getFormations(): Promise<Formation[]> {
    return apiRequest<Formation[]>('/formations', { method: 'GET' });
  },

  getEntreprises(): Promise<Entreprise[]> {
    return apiRequest<Entreprise[]>('/entreprises', { method: 'GET' });
  },

  getDashboardSummary(idFormation?: number): Promise<DashboardSummary> {
    const qs = idFormation ? `?id_formation=${encodeURIComponent(String(idFormation))}` : '';
    return apiRequest<DashboardSummary>(`/dashboard/summary${qs}`, { method: 'GET' });
  },

  scanQr(token_qr: string): Promise<ScanQrResponse> {
    return apiRequest<ScanQrResponse>('/security/scan-qr', {
      method: 'POST',
      body: JSON.stringify({ token_qr }),
    });
  },

  checkinQr(payload: {
    token_qr?: string;
    id_participant?: number;
    id_formation?: number;
  }): Promise<CheckinQrResponse> {
    return apiRequest<CheckinQrResponse>('/security/checkin-qr', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  },

  scanBadge(fileBlob: Blob, filename = 'badge.jpg'): Promise<ScanBadgeResponse> {
    const form = new FormData();
    form.append('file', fileBlob, filename);
    return apiRequest<ScanBadgeResponse>('/security/scan-badge', {
      method: 'POST',
      body: form,
    });
  },

  confirmBadge(payload: ConfirmBadgePayload): Promise<ConfirmBadgeResponse> {
    return apiRequest<ConfirmBadgeResponse>('/security/confirm-badge', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  },

  scanSheet(
    fileBlob: Blob,
    idFormation: number,
    targetField: TargetField,
    filename = 'sheet.jpg',
  ): Promise<ScanSheetResponse> {
    const form = new FormData();
    form.append('file', fileBlob, filename);
    form.append('id_formation', String(idFormation));
    form.append('target_field', targetField);
    return apiRequest<ScanSheetResponse>('/pointages/scan-sheet', {
      method: 'POST',
      body: form,
    });
  },

  getVisionDecisions(payload: {
    scan_id: string;
    id_formation: number;
    target_field: TargetField;
  }): Promise<VisionDecisionsResponse> {
    return apiRequest<VisionDecisionsResponse>('/pointages/vision-decisions', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  },

  commitSheet(payload: {
    scan_id?: string;
    id_formation: number;
    target_field: TargetField;
    participant_ids: number[];
    force?: boolean;
  }): Promise<CommitSheetResponse> {
    return apiRequest<CommitSheetResponse>('/pointages/commit-sheet', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  },

  reportAgentMessage(payload: AgentMessageReportPayload): Promise<AgentMessageReportResponse> {
    return apiRequest<AgentMessageReportResponse>('/agent-vision/messages', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  },

  getAgentMessages(idFormation?: number): Promise<AgentReviewMessage[]> {
    const qs = idFormation ? `?id_formation=${encodeURIComponent(String(idFormation))}` : '';
    return apiRequest<AgentReviewMessage[]>(`/agent-vision/messages${qs}`, { method: 'GET' });
  },
};
