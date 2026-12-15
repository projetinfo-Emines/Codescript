import { useCallback, useEffect, useMemo, useState, type ReactNode } from 'react';
import {
  api,
  ApiError,
  clearAuthSession,
  getAllowedTargetFieldForRole,
  getServerUrl,
  getStoredToken,
  getStoredUser,
  registerUnauthorizedHandler,
  setServerUrl,
  type AgentCandidateInfo,
  type CheckinQrResponse,
  type ConfirmBadgeResponse,
  type DashboardSummary,
  type Formation,
  type HealthResponse,
  type ScanBadgeResponse,
  type ScanSheetResponse,
  type SheetRecognizedRow,
  type SheetUnmatchedRow,
  type TargetField,
  type VisionDecision,
  type UserInfo,
} from '@/api/client';
import {
  capturePhotoBlob,
  decodeQrFromImageBlob,
  isNativeMobile,
  pickImageFileInBrowser,
  scanNativeQrCode,
} from '@/native/scanner';

type Screen =
  | 'login'
  | 'dashboardQr'
  | 'dashboardList'
  | 'confirmed'
  | 'scanResults'
  | 'manual'
  | 'manual2'
  | 'registrationConfirmed';

type IconName =
  | 'shield'
  | 'person'
  | 'check'
  | 'mail'
  | 'eye'
  | 'face'
  | 'scan'
  | 'list'
  | 'chevron'
  | 'pin'
  | 'clock'
  | 'calendar'
  | 'cap'
  | 'alert'
  | 'close'
  | 'grid'
  | 'refresh';

function Icon({ name, size = 20 }: { name: IconName; size?: number }) {
  const paths: Record<IconName, ReactNode> = {
    shield: (
      <>
        <path d="M12 3 19 6v5c0 4.5-2.8 8-7 10-4.2-2-7-5.5-7-10V6l7-3Z" />
        <path d="m9 12 2 2 4-5" />
      </>
    ),
    person: (
      <>
        <circle cx="12" cy="8" r="3.5" />
        <path d="M5.5 20c.5-4 2.7-6 6.5-6s6 2 6.5 6" />
        <path d="M18 5h3v4" />
      </>
    ),
    check: <path d="m5 12 4.5 4.5L19 7" />,
    mail: (
      <>
        <rect x="3" y="5" width="18" height="14" rx="3" />
        <path d="m4 7 8 6 8-6" />
      </>
    ),
    eye: (
      <>
        <path d="M2.5 12s3.5-6 9.5-6 9.5 6 9.5 6-3.5 6-9.5 6-9.5-6-9.5-6Z" />
        <circle cx="12" cy="12" r="2.5" />
      </>
    ),
    face: (
      <>
        <path d="M8 3H6a3 3 0 0 0-3 3v2M16 3h2a3 3 0 0 1 3 3v2M8 21H6a3 3 0 0 1-3-3v-2M16 21h2a3 3 0 0 0 3-3v-2" />
        <path d="M8.5 10v1M15.5 10v1M9 16c2 1.5 4 1.5 6 0" />
      </>
    ),
    scan: (
      <>
        <path d="M4 9V6a2 2 0 0 1 2-2h3M15 4h3a2 2 0 0 1 2 2v3M20 15v3a2 2 0 0 1-2 2h-3M9 20H6a2 2 0 0 1-2-2v-3" />
        <path d="M8 12h8M12 8v8" />
      </>
    ),
    list: (
      <>
        <path d="M7 4h12a2 2 0 0 1 2 2v12a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2Z" />
        <path d="M9 9h8M9 13h8M9 17h5M3 8v8" />
      </>
    ),
    chevron: <path d="m15 18-6-6 6-6" />,
    pin: (
      <>
        <path d="M20 10c0 5-8 11-8 11S4 15 4 10a8 8 0 1 1 16 0Z" />
        <circle cx="12" cy="10" r="2.5" />
      </>
    ),
    clock: (
      <>
        <circle cx="12" cy="12" r="9" />
        <path d="M12 7v5l3 2" />
      </>
    ),
    calendar: (
      <>
        <rect x="3" y="5" width="18" height="16" rx="3" />
        <path d="M8 3v4M16 3v4M3 10h18" />
      </>
    ),
    cap: (
      <>
        <path d="m3 9 9-5 9 5-9 5-9-5Z" />
        <path d="M7 12v4c3 2 7 2 10 0v-4" />
      </>
    ),
    alert: (
      <>
        <path d="M12 4 2.8 20h18.4L12 4Z" />
        <path d="M12 9v5M12 17.5v.1" />
      </>
    ),
    close: <path d="m7 7 10 10M17 7 7 17" />,
    grid: (
      <>
        <rect x="4" y="4" width="6" height="6" rx="1" />
        <rect x="14" y="4" width="6" height="6" rx="1" />
        <rect x="4" y="14" width="6" height="6" rx="1" />
        <rect x="14" y="14" width="6" height="6" rx="1" />
      </>
    ),
    refresh: (
      <>
        <path d="M20 7v5h-5" />
        <path d="M18.5 16a8 8 0 1 1 .8-7.2L20 12" />
      </>
    ),
  };
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.8"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      {paths[name]}
    </svg>
  );
}

function getInitials(name: string): string {
  const parts = (name || '').trim().split(/\s+/).filter(Boolean);
  if (!parts.length) return 'UM';
  return parts
    .map((p) => p[0])
    .join('')
    .slice(0, 2)
    .toUpperCase();
}

function formatFrenchDateParts(isoDate?: string | null) {
  const dateObj = isoDate ? new Date(`${isoDate}T00:00:00`) : new Date();
  const day = String(dateObj.getDate()).padStart(2, '0');
  const months = ['JAN', 'FÉV', 'MAR', 'AVR', 'MAI', 'JUN', 'JUL', 'AOÛ', 'SEP', 'OCT', 'NOV', 'DÉC'];
  const monthShort = months[dateObj.getMonth()] || 'DÉC';
  const full = dateObj.toLocaleDateString('fr-FR', {
    weekday: 'long',
    day: 'numeric',
    month: 'long',
    year: 'numeric',
  });
  return {
    day,
    monthShort,
    full: full.charAt(0).toUpperCase() + full.slice(1),
  };
}

function targetFieldLabel(target: TargetField): string {
  if (target === 'session') return 'Salle (Session)';
  if (target === 'resto') return 'Restaurant';
  return 'Entrée CCI';
}

function Button({
  children,
  variant = 'primary',
  onClick,
  disabled = false,
  type = 'button',
}: {
  children: ReactNode;
  variant?: 'primary' | 'ghost' | 'secondary';
  onClick?: () => void;
  disabled?: boolean;
  type?: 'button' | 'submit';
}) {
  return (
    <button type={type} className={`btn ${variant}`} onClick={onClick} disabled={disabled}>
      {children}
    </button>
  );
}

function Logo({ compact = false }: { compact?: boolean }) {
  return (
    <img
      className={compact ? 'logo compact' : 'logo'}
      src="./um6p-wordmark.svg"
      alt="Université Mohammed VI Polytechnique"
    />
  );
}

function Back({ onClick }: { onClick: () => void }) {
  return (
    <button type="button" className="icon-btn back" onClick={onClick} aria-label="Retour">
      <Icon name="chevron" />
    </button>
  );
}

function StatusBar() {
  const now = new Date();
  const clock = `${now.getHours()}:${String(now.getMinutes()).padStart(2, '0')}`;
  return (
    <div className="status" aria-hidden="true">
      <strong>{clock}</strong>
      <span className="status-icons">● ◔ ▰</span>
    </div>
  );
}

function LoginScreen({
  onLoginSuccess,
}: {
  onLoginSuccess: (user: UserInfo) => void;
}) {
  const [identifiant, setIdentifiant] = useState('');
  const [motDePasse, setMotDePasse] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [loading, setLoading] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const [serverModalOpen, setServerModalOpen] = useState(false);
  const [serverDraft, setServerDraft] = useState(() => getServerUrl());
  const [healthState, setHealthState] = useState<'idle' | 'checking' | 'ok' | 'err'>('idle');
  const [healthDetail, setHealthDetail] = useState<HealthResponse | null>(null);
  const [healthError, setHealthError] = useState<string | null>(null);

  const runHealthTest = useCallback(async (urlToTest: string) => {
    setHealthState('checking');
    setHealthError(null);
    try {
      const res = await api.health(urlToTest);
      setHealthDetail(res);
      setHealthState(res.database === 'ok' ? 'ok' : 'err');
    } catch (err) {
      setHealthDetail(null);
      setHealthState('err');
      setHealthError(err instanceof Error ? err.message : 'Connexion échouée');
    }
  }, []);

  useEffect(() => {
    void runHealthTest(getServerUrl());
  }, [runHealthTest]);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!identifiant.trim() || !motDePasse) {
      setErrorMsg('Veuillez saisir votre identifiant et mot de passe.');
      return;
    }
    setLoading(true);
    setErrorMsg(null);
    try {
      const resp = await api.login(identifiant.trim(), motDePasse);
      onLoginSuccess(resp.user);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : 'Échec de connexion.');
    } finally {
      setLoading(false);
    }
  }

  return (
    <main className="screen login-screen">
      <StatusBar />
      <nav className="nav">
        <span className="nav-space" />
        <Logo compact />
        <button
          type="button"
          className="server-pill"
          onClick={() => {
            setServerDraft(getServerUrl());
            setServerModalOpen(true);
          }}
          title="Configurer l'adresse du serveur API"
        >
          <i className={healthState === 'ok' ? 'ok' : healthState === 'err' ? 'err' : ''} />
          Serveur
        </button>
      </nav>

      <section className="login-content">
        <div className="eyebrow">Espace sécurisé</div>
        <h1>
          Connexion
          <br />
          Opérateur
        </h1>
        <p className="lead">Entrez vos identifiants institutionnels (Sécurité, Formateur ou Restauration)</p>

        <form className="form" onSubmit={handleSubmit}>
          {errorMsg && (
            <div className="error-banner" role="alert">
              <Icon name="alert" size={18} />
              <span>{errorMsg}</span>
            </div>
          )}

          <label className="field">
            <span className="field-label">Identifiant</span>
            <div className="field-input-row">
              <input
                placeholder="securite / formateur / restau"
                value={identifiant}
                onChange={(e) => setIdentifiant(e.target.value)}
                autoCapitalize="none"
                autoCorrect="off"
                autoComplete="username"
              />
              <span className="field-icon" aria-hidden="true">
                <Icon name="mail" size={19} />
              </span>
            </div>
          </label>

          <label className="field">
            <span className="field-label">Mot de passe</span>
            <div className="field-input-row">
              <input
                type={showPassword ? 'text' : 'password'}
                placeholder="••••••••"
                value={motDePasse}
                onChange={(e) => setMotDePasse(e.target.value)}
                autoComplete="current-password"
              />
              <button
                type="button"
                className="field-icon"
                aria-label={showPassword ? 'Masquer le mot de passe' : 'Afficher le mot de passe'}
                onClick={() => setShowPassword((v) => !v)}
              >
                <Icon name="eye" size={19} />
              </button>
            </div>
          </label>

          <button
            type="button"
            className="forgot"
            onClick={() => {
              setServerDraft(getServerUrl());
              setServerModalOpen(true);
            }}
          >
            Serveur API : {getServerUrl().replace(/^https?:\/\//, '')}
          </button>

          <Button type="submit" disabled={loading}>
            {loading ? 'Connexion en cours...' : 'Se connecter'}
          </Button>
        </form>
      </section>

      {serverModalOpen && (
        <div className="modal-backdrop">
          <div className="modal-card" role="dialog" aria-modal="true" aria-label="Configuration Serveur API">
            <div className="modal-head">
              <strong>Configuration Serveur API</strong>
              <button
                type="button"
                className="icon-btn"
                onClick={() => setServerModalOpen(false)}
                aria-label="Fermer"
              >
                <Icon name="close" size={18} />
              </button>
            </div>
            <p className="lead" style={{ fontSize: 13 }}>
              Utilisez l’IP Wi-Fi du PC (ex : http://192.168.1.25:8001) ou{' '}
              <strong>http://localhost:8001</strong> en USB avec{' '}
              <code>adb reverse tcp:8001 tcp:8001</code>.
            </p>
            <div className="preset-chips">
              <button
                type="button"
                className="preset-chip"
                onClick={() => setServerDraft('http://localhost:8001')}
              >
                USB adb (8001)
              </button>
              <button
                type="button"
                className="preset-chip"
                onClick={() => setServerDraft('http://localhost:8000')}
              >
                Local (8000)
              </button>
            </div>
            <label className="field">
              <span className="field-label">URL du Backend FastAPI</span>
              <div className="field-input-row">
                <input
                  value={serverDraft}
                  onChange={(e) => setServerDraft(e.target.value)}
                  placeholder="http://localhost:8001"
                  autoCapitalize="none"
                  autoCorrect="off"
                />
              </div>
            </label>

            {healthState === 'ok' && healthDetail && (
              <div className="health-ok-box">
                <strong>Connexion OK</strong> · BDD : {healthDetail.database} · Ollama :{' '}
                {healthDetail.ollama} ({healthDetail.ollama_model})
              </div>
            )}

            {healthState === 'err' && (
              <div className="error-banner" role="alert">
                <Icon name="alert" size={16} />
                <span>{healthError || 'Serveur inaccessible.'}</span>
              </div>
            )}

            <div className="modal-actions-grid">
              <Button
                variant="secondary"
                onClick={() => void runHealthTest(serverDraft)}
                disabled={healthState === 'checking'}
              >
                {healthState === 'checking' ? 'Test...' : 'Tester'}
              </Button>
              <Button
                onClick={() => {
                  const saved = setServerUrl(serverDraft);
                  setServerDraft(saved);
                  void runHealthTest(saved);
                  setServerModalOpen(false);
                }}
              >
                Enregistrer
              </Button>
            </div>
          </div>
        </div>
      )}
    </main>
  );
}

function Dashboard({
  user,
  formations,
  selectedFormationId,
  onSelectFormation,
  summary,
  onRefresh,
  onScanQr,
  onScanBadge,
  onScanSheet,
  onLogout,
}: {
  user: UserInfo;
  formations: Formation[];
  selectedFormationId: number | null;
  onSelectFormation: (id: number) => void;
  summary: DashboardSummary | null;
  onRefresh: () => void;
  onScanQr: () => void;
  onScanBadge: () => void;
  onScanSheet: () => void;
  onLogout: () => void;
}) {
  const isSecurity = user.type_utilisateur === 'SECURITE';
  const isFormateur = user.type_utilisateur === 'FORMATEUR';
  const roleTarget = getAllowedTargetFieldForRole(user.type_utilisateur);

  const active =
    summary?.active_formation ||
    formations.find((f) => f.id_formation === selectedFormationId) ||
    formations[0] ||
    null;
  const dateParts = formatFrenchDateParts(active?.prochaine_session_date);

  const totalEmarges = summary?.total_emarges ?? 0;
  const totalInscrits = summary?.total_inscrits ?? 0;
  const denom = Math.max(totalInscrits, active?.capacite ?? 0, 1);
  const pct = Math.min(100, Math.round((totalEmarges / denom) * 100));

  const roleSubtitle = isSecurity
    ? 'Sécurité CCI'
    : isFormateur
      ? 'Formateur'
      : 'Restauration';

  const counterLabel = isSecurity
    ? 'Entrées CCI'
    : isFormateur
      ? 'En salle'
      : 'Restaurant';

  const scopeTitle = isSecurity
    ? 'Contrôle d’accès — Entrée CCI'
    : isFormateur
      ? 'Pointage en salle uniquement'
      : 'Pointage Restaurant uniquement';

  const scopeDesc = isSecurity
    ? 'QR codes d’invitation, badges professionnels (OCR) et inscriptions sur place.'
    : isFormateur
      ? 'Profil Formateur : scan des fiches de présence en salle et validation des présences salle.'
      : 'Profil Restauration : scan des fiches du restaurant et validation des passages restaurant.';

  const firstName = user.nom_affiche.split(' ')[0] || user.identifiant;

  return (
    <main className="screen dashboard">
      <StatusBar />
      <header className="dash-top">
        <div className="avatar">{getInitials(user.nom_affiche)}</div>
        <div className="admin">
          <small>{roleSubtitle}</small>
          <strong>EMINES / UM6P</strong>
        </div>
        <div className="dash-top-actions">
          <span className="session-dot">
            {active?.prochaine_session_debut
              ? active.prochaine_session_debut.slice(0, 5)
              : 'En ligne'}
          </span>
          <button type="button" className="logout-btn" onClick={onLogout}>
            Quitter
          </button>
        </div>
      </header>

      <section className="scroll">
        <div className="section-heading">
          <div>
            <div className="eyebrow">Aujourd’hui</div>
            <h1>Bonjour, {firstName}</h1>
          </div>
          <span className="date-badge" aria-label={dateParts.full}>
            <span>{dateParts.day}</span>
            <small>{dateParts.monthShort}</small>
          </span>
        </div>

        <article className="summary">
          {formations.length > 0 && (
            <div className="summary-select-wrap">
              <select
                className="summary-select"
                aria-label="Formation active"
                value={selectedFormationId ?? active?.id_formation ?? ''}
                onChange={(e) => onSelectFormation(Number(e.target.value))}
              >
                {formations.map((f) => (
                  <option key={f.id_formation} value={f.id_formation}>
                    {f.nom_formation}
                  </option>
                ))}
              </select>
              <span className="summary-select-arrow" aria-hidden="true">
                ⌄
              </span>
            </div>
          )}

          <div className="summary-body">
            <div className="summary-meta">
              <span>
                <Icon name="calendar" size={15} /> {dateParts.full}
              </span>
              <span>
                <Icon name="pin" size={15} /> EMINES · {active?.salle_nom || 'Campus Benguerir'}
              </span>
            </div>
            <div className="counter">
              <strong>
                {totalEmarges} <em>/ {totalInscrits}</em>
              </strong>
              <span>{counterLabel}</span>
            </div>
          </div>

          <div className="progress">
            <i style={{ width: `${pct}%` }} />
          </div>
        </article>

        <h2>Action principale</h2>

        <div className="role-scope-banner" role="note">
          <span className="role-scope-dot" aria-hidden="true" />
          <div>
            <strong>{scopeTitle}</strong>
            <small>{scopeDesc}</small>
          </div>
        </div>

        <div className="actions">
          {isSecurity ? (
            <>
              <button type="button" className="action-card primary-card" onClick={onScanQr}>
                <span className="action-icon">
                  <Icon name="scan" size={26} />
                </span>
                <span>
                  <strong>Scanner un QR Code</strong>
                  <small>Pointez vers l’invitation digitale ou papier pour valider l’Entrée CCI</small>
                </span>
                <b>›</b>
              </button>
              <button type="button" className="action-card" onClick={onScanBadge}>
                <span className="action-icon pale">
                  <Icon name="face" size={26} />
                </span>
                <span>
                  <strong>Scanner un Badge (OCR)</strong>
                  <small>Sans invitation · Vérification d’identité & inscription sur place</small>
                </span>
                <b>›</b>
              </button>
            </>
          ) : (
            <button type="button" className="action-card primary-card" onClick={onScanSheet}>
              <span className="action-icon">
                <Icon name="list" size={26} />
              </span>
              <span>
                <strong>
                  {isFormateur
                    ? 'Scanner une fiche de présence (Salle)'
                    : 'Scanner une fiche Restaurant'}
                </strong>
                <small>
                  Feuille manuscrite · Agent Vision OCR · Pointage{' '}
                  {targetFieldLabel(roleTarget)} uniquement
                </small>
              </span>
              <b>›</b>
            </button>
          )}
        </div>

        <div className="list-title">
          <h2>Derniers pointages</h2>
          <button type="button" onClick={onRefresh}>
            Actualiser
          </button>
        </div>

        <div className="people-list">
          {summary && summary.recent_pointages.length > 0 ? (
            summary.recent_pointages.map((pt) => {
              const badgeStatus = isSecurity
                ? pt.entree_cci
                  ? 'Entrée CCI'
                  : 'En attente'
                : roleTarget === 'resto'
                  ? `Resto ×${pt.nb_passages_resto}`
                  : `Salle ×${pt.nb_presences_salle}`;
              return (
                <div className="person-row" key={pt.id_pointage}>
                  <div className="mini-avatar">{getInitials(pt.nom_complet)}</div>
                  <div>
                    <strong>{pt.nom_complet}</strong>
                    <small>
                      {pt.matricule || 'Sans matricule'}
                      {pt.entreprise_nom ? ` · ${pt.entreprise_nom}` : ''}
                    </small>
                  </div>
                  <span className="time">
                    <i>
                      <Icon name="check" size={12} />
                    </i>
                    {badgeStatus}
                  </span>
                </div>
              );
            })
          ) : (
            <div className="person-row" style={{ justifyContent: 'center', color: 'var(--muted)', fontSize: 13 }}>
              Aucun pointage {counterLabel.toLowerCase()} enregistré pour le moment.
            </div>
          )}
        </div>
      </section>
    </main>
  );
}

function Confirmed({
  result,
  onBack,
  onScanNext,
}: {
  result: CheckinQrResponse;
  onBack: () => void;
  onScanNext: () => void;
}) {
  const timeStr = new Date(result.checked_in_at).toLocaleTimeString('fr-FR', {
    hour: '2-digit',
    minute: '2-digit',
  });

  return (
    <main className="screen result-screen">
      <StatusBar />
      <nav className="nav simple">
        <Back onClick={onBack} />
        <strong>Résultat du scan</strong>
        <span className="nav-space" />
      </nav>
      <section className="result-scroll">
        <div className="success-mark">
          <Icon name="check" size={38} />
        </div>
        <div className="status-label">VALIDATION IMMÉDIATE</div>
        <h1>Pointage Confirmé</h1>
        <p className="lead">La présence (Entrée CCI) a été enregistrée avec succès.</p>

        <article className="profile-card">
          <div className="profile-top">
            <div className="profile-avatar">{getInitials(result.nom_complet)}</div>
            <div>
              <h2>{result.nom_complet}</h2>
              <p>{result.matricule || 'Badge participant'}</p>
            </div>
            <span>
              <Icon name="check" size={15} />
            </span>
          </div>
          <div className="info-row">
            <small>ENTREPRISE / ORGANISME</small>
            <strong>{result.entreprise_nom || 'Participant externe / UM6P'}</strong>
          </div>
          <div className="course">
            <Icon name="cap" size={20} />
            <div>
              <small>FORMATION & SALLE</small>
              <strong>{result.nom_formation}</strong>
              <span>
                <Icon name="pin" size={14} /> {result.salle_nom || 'Centre CCI EMINES'}
              </span>
            </div>
          </div>
          <div className="time-badge">
            <Icon name="clock" size={16} />
            Enregistré à <strong>{timeStr}</strong>
          </div>
        </article>
      </section>
      <div className="bottom-action">
        <Button onClick={onScanNext}>
          <Icon name="scan" size={18} /> Scanner le suivant
        </Button>
        <Button variant="ghost" onClick={onBack}>
          Retour au dashboard
        </Button>
      </div>
    </main>
  );
}

function Manual({
  scanData,
  onCancel,
  onConfirmed,
}: {
  scanData: ScanBadgeResponse;
  onCancel: () => void;
  onConfirmed: (res: ConfirmBadgeResponse) => void;
}) {
  const participant = scanData.participant!;
  const [selectedFormationId, setSelectedFormationId] = useState<number>(
    scanData.formations[0]?.id_formation ?? 1,
  );
  const [checked, setChecked] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const isUncertain = Boolean(scanData.ocr_uncertain);

  async function handleConfirm() {
    setSubmitting(true);
    setErrorMsg(null);
    try {
      const res = await api.confirmBadge({
        exists_in_db: true,
        id_participant: participant.id_participant,
        id_formation: selectedFormationId,
        validate_attendance: checked,
      });
      onConfirmed(res);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : 'Erreur lors de la validation.');
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <main className="screen manual-screen">
      <StatusBar />
      <nav className="nav simple">
        <Back onClick={onCancel} />
        <strong>Inscription manuelle</strong>
        <button type="button" className="icon-btn" onClick={onCancel} aria-label="Fermer">
          <Icon name="close" />
        </button>
      </nav>

      <section className="manual-scroll">
        <div className="warning">
          <Icon name="alert" size={19} />
          <span>
            <strong>
              {isUncertain ? 'Vérification requise (OCR incertain)' : 'Aucune réservation trouvée'}
            </strong>
            <small>
              {isUncertain && scanData.uncertainty_reason
                ? scanData.uncertainty_reason
                : 'Badge reconnu en base — confirmez l’identité puis inscrivez sur place'}
            </small>
          </span>
        </div>

        {errorMsg && (
          <div className="error-banner" style={{ marginTop: 10 }} role="alert">
            <Icon name="alert" size={16} />
            <span>{errorMsg}</span>
          </div>
        )}

        <div className="section-label">INFORMATIONS PARTICIPANT</div>
        <article className="user-card">
          <div className="user-card-head">
            <div className="profile-avatar small">{getInitials(participant.nom_complet)}</div>
            <div>
              <h2>{participant.nom_complet}</h2>
              <p>
                {isUncertain
                  ? `Correspondance à confirmer (${Math.round((scanData.ocr.confidence || 0) * 100)}% OCR)`
                  : 'Données vérifiées dans l’annuaire'}
              </p>
            </div>
            <span className={isUncertain ? 'verified uncertain' : 'verified'}>
              <Icon name={isUncertain ? 'alert' : 'check'} size={14} />
            </span>
          </div>
          <dl>
            <div>
              <dt>Matricule</dt>
              <dd>{participant.matricule || 'N/A'}</dd>
            </div>
            <div>
              <dt>Direction / Entité</dt>
              <dd>{participant.entreprise_nom || 'Non renseignée'}</dd>
            </div>
            {scanData.ocr.nom_complet && (
              <div>
                <dt>Lu sur badge (OCR)</dt>
                <dd>{scanData.ocr.nom_complet}</dd>
              </div>
            )}
          </dl>
        </article>

        <div className="section-label">ASSIGNER À UNE FORMATION</div>
        <label className="select-field">
          <span className="field-label">Formation</span>
          <div className="field-input-row">
            <select
              value={selectedFormationId}
              onChange={(e) => setSelectedFormationId(Number(e.target.value))}
            >
              {scanData.formations.map((f) => (
                <option key={f.id_formation} value={f.id_formation}>
                  {f.nom_formation}
                </option>
              ))}
            </select>
            <span className="field-chevron" aria-hidden="true">
              ⌄
            </span>
          </div>
        </label>

        <button type="button" className="checkbox-row" onClick={() => setChecked(!checked)}>
          <i className={checked ? 'checked' : ''}>{checked && <Icon name="check" size={14} />}</i>
          <span>
            <strong>Valider la présence immédiatement</strong>
            <small>Enregistrer l’entrée CCI après l’inscription sur place</small>
          </span>
        </button>
      </section>

      <div className="bottom-action">
        <Button onClick={handleConfirm} disabled={submitting}>
          {submitting ? 'Enregistrement...' : 'Inscrire et Valider l’Émargement'}
        </Button>
        <Button variant="ghost" onClick={onCancel} disabled={submitting}>
          Annuler le scan
        </Button>
      </div>
    </main>
  );
}

function Manual2({
  scanData,
  onCancel,
  onSelectExisting,
  onConfirmed,
}: {
  scanData: ScanBadgeResponse;
  onCancel: () => void;
  onSelectExisting: (candidate: AgentCandidateInfo) => void;
  onConfirmed: (res: ConfirmBadgeResponse) => void;
}) {
  const [nomComplet, setNomComplet] = useState(scanData.ocr.nom_complet || '');
  const [matricule, setMatricule] = useState(scanData.ocr.matricule || '');
  const [email, setEmail] = useState('');
  const [selectedFormationId, setSelectedFormationId] = useState<number>(
    scanData.formations[0]?.id_formation ?? 1,
  );
  const [selectedEntrepriseId, setSelectedEntrepriseId] = useState<string>(() => {
    const ocrEnt = (scanData.ocr.entreprise || '').toLowerCase();
    const matched = scanData.entreprises.find(
      (e) => ocrEnt && e.nom.toLowerCase().includes(ocrEnt.split(' ')[0]),
    );
    return matched ? String(matched.id_entreprise) : '';
  });
  const [checked, setChecked] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const isUncertain = Boolean(scanData.ocr_uncertain);
  const possibleMatches = scanData.possible_matches ?? [];

  async function handleConfirm() {
    if (!nomComplet.trim()) {
      setErrorMsg('Le nom complet est obligatoire.');
      return;
    }
    if (!email.trim() || !email.includes('@')) {
      setErrorMsg('Veuillez saisir une adresse email valide.');
      return;
    }
    setSubmitting(true);
    setErrorMsg(null);
    try {
      const res = await api.confirmBadge({
        exists_in_db: false,
        nom_complet: nomComplet.trim(),
        matricule: matricule.trim() || null,
        email: email.trim(),
        id_entreprise: selectedEntrepriseId ? Number(selectedEntrepriseId) : null,
        entreprise_nom: scanData.ocr.entreprise,
        id_formation: selectedFormationId,
        validate_attendance: checked,
      });
      onConfirmed(res);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : 'Erreur lors de la création.');
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <main className="screen manual-screen">
      <StatusBar />
      <nav className="nav simple">
        <Back onClick={onCancel} />
        <strong>Nouveau participant</strong>
        <button type="button" className="icon-btn" onClick={onCancel} aria-label="Fermer">
          <Icon name="close" />
        </button>
      </nav>

      <section className="manual-scroll">
        <div className="warning">
          <Icon name="alert" size={19} />
          <span>
            <strong>
              {isUncertain ? 'Lecture OCR incertaine — vérifiez les champs' : 'Nouveau participant détecté'}
            </strong>
            <small>
              {scanData.uncertainty_reason
                ? scanData.uncertainty_reason
                : 'Badge absent de la base — vérifiez les champs et saisissez l’email pour l’inscrire'}
            </small>
          </span>
        </div>

        {possibleMatches.length > 0 && (
          <div className="possible-matches-card">
            <strong>Participant(s) similaire(s) trouvé(s) en base</strong>
            <small>
              Si ce badge appartient déjà à l’une de ces personnes, sélectionnez son profil pour
              éviter un doublon :
            </small>
            {possibleMatches.map((cand) => (
              <button
                type="button"
                key={cand.id_participant}
                className="possible-match-btn"
                onClick={() => onSelectExisting(cand)}
              >
                <div>
                  <strong>{cand.nom_complet}</strong>
                  <small>
                    {cand.matricule || 'Sans matricule'}
                    {cand.entreprise_nom ? ` · ${cand.entreprise_nom}` : ''} ·{' '}
                    {Math.round(cand.match_score)}%
                  </small>
                </div>
                <span>Choisir</span>
              </button>
            ))}
          </div>
        )}

        {errorMsg && (
          <div className="error-banner" style={{ marginTop: 10 }} role="alert">
            <Icon name="alert" size={16} />
            <span>{errorMsg}</span>
          </div>
        )}

        <div className="section-label">INFORMATIONS EXTRAITES (OCR)</div>
        <article className="user-card">
          <div className="user-card-head">
            <div className="profile-avatar small">{getInitials(nomComplet)}</div>
            <div>
              <h2>{nomComplet || 'Participant inconnu'}</h2>
              <p>Confiance OCR : {Math.round((scanData.ocr.confidence || 0) * 100)}%</p>
            </div>
            <span className="verified uncertain" aria-label="À vérifier">
              <Icon name="alert" size={14} />
            </span>
          </div>
          <dl>
            <div>
              <dt>Matricule extrait</dt>
              <dd>{matricule || 'Non détecté'}</dd>
            </div>
            <div>
              <dt>Direction / Entité</dt>
              <dd>{scanData.ocr.entreprise || 'Non précisée'}</dd>
            </div>
          </dl>
        </article>

        <label className="field manual-field">
          <span className="field-label">Nom complet *</span>
          <div className="field-input-row">
            <input
              value={nomComplet}
              onChange={(e) => setNomComplet(e.target.value)}
              placeholder="Prénom Nom"
            />
            <span className="field-icon" aria-hidden="true">
              <Icon name="person" size={18} />
            </span>
          </div>
        </label>

        <label className="field manual-field">
          <span className="field-label">Matricule Badge</span>
          <div className="field-input-row">
            <input
              value={matricule}
              onChange={(e) => setMatricule(e.target.value)}
              placeholder="ex: NEW-9901"
            />
            <span className="field-icon" aria-hidden="true">
              <Icon name="face" size={18} />
            </span>
          </div>
        </label>

        <label className="field manual-field">
          <span className="field-label">Email *</span>
          <div className="field-input-row">
            <input
              type="email"
              placeholder="prenom.nom@ocpgroup.ma"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              autoCapitalize="none"
            />
            <span className="field-icon" aria-hidden="true">
              <Icon name="mail" size={18} />
            </span>
          </div>
        </label>

        <div className="section-label">ORGANISME & FORMATION</div>
        <label className="select-field" style={{ marginBottom: 10 }}>
          <span className="field-label">Entreprise / Organisme</span>
          <div className="field-input-row">
            <select
              value={selectedEntrepriseId}
              onChange={(e) => setSelectedEntrepriseId(e.target.value)}
            >
              <option value="">Non spécifiée</option>
              {scanData.entreprises.map((ent) => (
                <option key={ent.id_entreprise} value={String(ent.id_entreprise)}>
                  {ent.nom} ({ent.type_organisme || 'Partenaire'})
                </option>
              ))}
            </select>
            <span className="field-chevron" aria-hidden="true">
              ⌄
            </span>
          </div>
        </label>

        <label className="select-field">
          <span className="field-label">Formation</span>
          <div className="field-input-row">
            <select
              value={selectedFormationId}
              onChange={(e) => setSelectedFormationId(Number(e.target.value))}
            >
              {scanData.formations.map((f) => (
                <option key={f.id_formation} value={f.id_formation}>
                  {f.nom_formation}
                </option>
              ))}
            </select>
            <span className="field-chevron" aria-hidden="true">
              ⌄
            </span>
          </div>
        </label>

        <button type="button" className="checkbox-row" onClick={() => setChecked(!checked)}>
          <i className={checked ? 'checked' : ''}>{checked && <Icon name="check" size={14} />}</i>
          <span>
            <strong>Valider la présence immédiatement</strong>
            <small>Enregistrer l’entrée CCI après l’inscription sur place</small>
          </span>
        </button>
      </section>

      <div className="bottom-action">
        <Button onClick={handleConfirm} disabled={submitting}>
          {submitting ? 'Enregistrement...' : 'Inscrire et Valider l’Émargement'}
        </Button>
        <Button variant="ghost" onClick={onCancel} disabled={submitting}>
          Annuler le scan
        </Button>
      </div>
    </main>
  );
}

function RegistrationConfirmed({
  result,
  onDone,
}: {
  result: ConfirmBadgeResponse;
  onDone: () => void;
}) {
  return (
    <main className="screen registration-confirmed">
      <StatusBar />
      <nav className="nav simple">
        <span className="nav-space" />
        <strong>Confirmation</strong>
        <span className="nav-space" />
      </nav>
      <section className="confirm-simple">
        <div className="success-mark">
          <Icon name="check" size={38} />
        </div>
        <div className="status-label">INSCRIPTION CONFIRMÉE</div>
        <h1>Inscription validée</h1>
        <p className="lead">
          L’inscription de <strong>{result.participant.nom_complet}</strong> à{' '}
          <strong>{result.nom_formation}</strong> a été confirmée
          {result.entree_cci ? ' et sa présence (Entrée CCI) a été enregistrée.' : '.'}
        </p>
        <article className="email-note">
          <span>
            <Icon name="mail" size={20} />
          </span>
          <div>
            <strong>Confirmation enregistrée</strong>
            <small>
              Type : {result.type_inscription}
              {result.participant.email ? ` · Email : ${result.participant.email}` : ''}
            </small>
          </div>
        </article>
      </section>
      <div className="bottom-action">
        <Button onClick={onDone}>Retour au dashboard</Button>
      </div>
    </main>
  );
}

function ScanResults({
  initialScan,
  onBack,
  onRescan,
  onCommitted,
  onToast,
}: {
  initialScan: ScanSheetResponse;
  onBack: () => void;
  onRescan: () => void;
  onCommitted: (msg: string) => void;
  onToast: (text: string, kind: 'success' | 'error') => void;
}) {
  const [filter, setFilter] = useState<'all' | 'recognized' | 'review'>('all');
  const [recognizedRows, setRecognizedRows] = useState<SheetRecognizedRow[]>(
    initialScan.recognized,
  );
  const [unmatchedRows, setUnmatchedRows] = useState<SheetUnmatchedRow[]>(initialScan.unmatched);
  // Toujours verifier les signatures manuellement, meme si l'OCR les detecte.
  const [verifiedSignatureIds, setVerifiedSignatureIds] = useState<Set<number>>(
    () => new Set<number>(),
  );
  const [ignoredRowsCount, setIgnoredRowsCount] = useState(0);
  const [waitingVision, setWaitingVision] = useState(initialScan.vision_pending_count);
  // Aucun pointage preselectionne : l'operateur doit verifier la signature
  // puis cocher explicitement la presence sur la fiche.
  const [selectedIds, setSelectedIds] = useState<Set<number>>(() => new Set());
  const [showAllRecognized, setShowAllRecognized] = useState(false);

  const [assocIndex, setAssocIndex] = useState<number | null>(null);
  const [searchParticipant, setSearchParticipant] = useState('');
  const [reportedKeys, setReportedKeys] = useState<Set<string>>(() => new Set());
  const [reportingKey, setReportingKey] = useState<string | null>(null);

  const [committing, setCommitting] = useState(false);
  const [cooldownBlocked, setCooldownBlocked] = useState(false);
  const [loadingVision, setLoadingVision] = useState(false);
  const [visionMessage, setVisionMessage] = useState<string | null>(null);
  const [appliedVisionIds, setAppliedVisionIds] = useState<Set<number>>(new Set());
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const uncertainRecognized = useMemo(
    () => recognizedRows.filter((r) => r.uncertain),
    [recognizedRows],
  );
  const reviewCount = unmatchedRows.length + uncertainRecognized.length;
  const totalCount = recognizedRows.length + unmatchedRows.length;

  const displayedRecognized = useMemo(() => {
    const base = filter === 'review' ? uncertainRecognized : recognizedRows;
    return showAllRecognized ? base : base.slice(0, 6);
  }, [filter, recognizedRows, uncertainRecognized, showAllRecognized]);

  function toggleParticipant(id: number) {
    // L'agent de terrain ne peut pas contourner la validation de l'administrateur.
    if (recognizedRows.some((row) => row.id_participant === id && row.uncertain)) {
      setVisionMessage('Cette identité doit d’abord être confirmée par l’administrateur.');
      return;
    }
    if (!verifiedSignatureIds.has(id)) {
      setErrorMsg('Vérifiez la signature sur la fiche et confirmez sa présence avant de cocher ce participant.');
      return;
    }
    setErrorMsg(null);
    setSelectedIds((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  }

  function confirmSignature(id: number) {
    setVerifiedSignatureIds((prev) => {
      const next = new Set(prev);
      if (next.has(id)) {
        next.delete(id);
        setSelectedIds((selected) => {const copy = new Set(selected); copy.delete(id); return copy;});
      } else {next.add(id);}
      return next;
    });
  }

  async function handleCommit(force = false) {
    const ids = Array.from(selectedIds).filter((id) =>
      verifiedSignatureIds.has(id) &&
      !recognizedRows.some((row) => row.id_participant === id && row.uncertain),
    );
    if (ids.length === 0) {
      setErrorMsg('Sélectionnez au moins un participant à valider.');
      return;
    }
    setCommitting(true);
    setErrorMsg(null);
    setCooldownBlocked(false);
    try {
      const res = await api.commitSheet({
        scan_id: initialScan.vision_pending_count > 0 ? initialScan.scan_id : undefined,
        id_formation: initialScan.id_formation,
        target_field: initialScan.target_field,
        participant_ids: ids,
        force,
      });
      onCommitted(res.message);
    } catch (err) {
      if (err instanceof ApiError && err.status === 409) {
        setCooldownBlocked(true);
        setErrorMsg(err.message);
      } else {
        setErrorMsg(err instanceof Error ? err.message : 'Erreur lors du pointage.');
      }
    } finally {
      setCommitting(false);
    }
  }

  async function refreshVisionDecisions() {
    if (!initialScan.scan_id) return;
    setLoadingVision(true);
    setVisionMessage(null);
    try {
      const response = await api.getVisionDecisions({
        scan_id: initialScan.scan_id,
        id_formation: initialScan.id_formation,
        target_field: initialScan.target_field,
      });
      const discarded = response.decisions.filter(
        (row) => row.ignored && !appliedVisionIds.has(row.message_id),
      );
      const approvals = response.decisions.filter(
        (row): row is VisionDecision & { selected_identity_id: number } =>
          row.selected_identity_id !== null && !appliedVisionIds.has(row.message_id),
      );
      if (approvals.length || discarded.length) {
        const originalUncertain = initialScan.recognized.filter((row) => row.uncertain);
        const updatedIds = new Set(appliedVisionIds);
        for (const decision of discarded) {
          const original = decision.source_type === 'recognized'
            ? originalUncertain[decision.row_index]
            : initialScan.unmatched[decision.row_index];
          if (!original) continue;
          updatedIds.add(decision.message_id);
          if (decision.source_type === 'recognized') {
            setRecognizedRows((prev) => prev.filter((r) => r.extracted_text !== original.extracted_text));
            setSelectedIds((prev) => {const next=new Set(prev);next.delete((original as SheetRecognizedRow).id_participant);return next;});
          } else {
            setUnmatchedRows((prev) => prev.filter((r) => r.extracted_text !== original.extracted_text));
          }
        }
        setIgnoredRowsCount((n) => n + discarded.length);
        for (const decision of approvals) {
          const candidate = initialScan.all_participants.find(
            (person) => person.id_participant === decision.selected_identity_id,
          );
          const original = decision.source_type === 'recognized'
            ? originalUncertain[decision.row_index]
            : initialScan.unmatched[decision.row_index];
          if (!candidate || !original) continue;
          updatedIds.add(decision.message_id);
          const scannedName = original.extracted_text;
          setRecognizedRows((previous) => {
            const index = previous.findIndex(
              (row) => row.uncertain && row.extracted_text === scannedName,
            );
            const previousScore = index >= 0 ? previous[index].match_score : original.match_score;
            const remaining = index < 0 ? previous : previous.filter((_, i) => i !== index);
            if (remaining.some((row) => row.id_participant === candidate.id_participant)) {
              return remaining;
            }
            return [...remaining, {
              id_participant: candidate.id_participant,
              nom_complet: candidate.nom_complet,
              matricule: candidate.matricule,
              entreprise_nom: candidate.entreprise_nom,
              extracted_text: scannedName,
              is_signed: decision.is_signed,
              match_score: previousScore,
              uncertain: false,
              inscribed_in_formation: false,
              already_marked: false,
              recently_marked: false,
            }];
          });
          setUnmatchedRows((previous) => {
            const index = previous.findIndex((row) => row.extracted_text === scannedName);
            return index < 0 ? previous : previous.filter((_, i) => i !== index);
          });
        }
        setAppliedVisionIds(updatedIds);
      }
      setWaitingVision(response.waiting);
      setVisionMessage(
        `${approvals.length} confirmation(s) récupérée(s), ${discarded.length} ligne(s) ignorée(s) · ${response.waiting} cas encore en attente. ` +
        'Vérifiez les noms cochés avant le pointage.',
      );
    } catch (error) {
      setVisionMessage(error instanceof Error ? error.message : 'Liaison administrateur indisponible.');
    } finally {
      setLoadingVision(false);
    }
  }

  const filteredCandidates = useMemo(() => {
    const q = searchParticipant.trim().toLowerCase();
    return initialScan.all_participants.filter(
      (p) =>
        !q ||
        p.nom_complet.toLowerCase().includes(q) ||
        (p.matricule || '').toLowerCase().includes(q),
    );
  }, [initialScan.all_participants, searchParticipant]);

  function associateUnmatchedRow(rowIndex: number, participantId: number) {
    // Tant que cette analyse est geree par le pont Django, seul l'administrateur
    // peut confirmer l'identite. Ne pas permettre une association locale parallele.
    if (initialScan.vision_pending_count > 0) {
      setVisionMessage('La confirmation de cette identité doit venir de la page Agents IA.');
      setAssocIndex(null);
      return;
    }
    const candidate = initialScan.all_participants.find((p) => p.id_participant === participantId);
    const row = unmatchedRows[rowIndex];
    if (!candidate || !row) return;

    setRecognizedRows((prev) => {
      if (prev.some((r) => r.id_participant === candidate.id_participant)) return prev;
      return [
        ...prev,
        {
          id_participant: candidate.id_participant,
          nom_complet: candidate.nom_complet,
          matricule: candidate.matricule,
          entreprise_nom: candidate.entreprise_nom,
          extracted_text: row.extracted_text,
          is_signed: row.is_signed,
          match_score: 100,
          ocr_confidence: 1,
          uncertain: false,
          uncertainty_reason: null,
          auto_selectable: true,
          inscribed_in_formation: true,
          already_marked: false,
          recently_marked: false,
        },
      ];
    });
    // Une association manuelle ne suffit jamais a verifier une signature.
    setUnmatchedRows((prev) => prev.filter((_, idx) => idx !== rowIndex));
    setAssocIndex(null);
    setSearchParticipant('');
  }

  async function handleEscalateToAdmin(item: SheetUnmatchedRow, key: string) {
    setReportingKey(key);
    try {
      const resp = await api.reportAgentMessage({
        issue_type: item.issue_type || 'unmatched_participant',
        summary: `Vérification demandée (${targetFieldLabel(initialScan.target_field)}) : « ${item.extracted_text} »`,
        details: item.reason,
        id_formation: initialScan.id_formation,
        nom_formation: initialScan.nom_formation,
        target_field: initialScan.target_field,
        extracted_data: {
          extracted_text: item.extracted_text,
          is_signed: item.is_signed,
          ocr_confidence: item.ocr_confidence ?? 0,
          match_score: item.match_score,
        },
        candidates: item.candidates ?? [],
        recommended_action:
          item.issue_type === 'ambiguous_name' ? 'select_candidate' : 'manual_match_or_register',
        suggested_candidate_id: item.best_candidate_id,
      });
      setReportedKeys((prev) => new Set(prev).add(key));
      onToast(resp.message, 'success');
    } catch (err) {
      onToast(err instanceof Error ? err.message : 'Erreur transmission Agents IA.', 'error');
    } finally {
      setReportingKey(null);
    }
  }

  const issueLabel = (issueType?: string) => {
    if (issueType === 'ambiguous_name') return 'Nom ambigu';
    if (issueType === 'low_confidence_ocr') return 'Score incertain';
    return 'Non reconnu';
  };

  return (
    <main className="screen scan-results">
      <StatusBar />
      <nav className="scan-nav">
        <button type="button" className="scan-back" onClick={onBack}>
          <Icon name="chevron" size={20} />
          Retour
        </button>
        <strong>Résultat du Scan</strong>
        <button
          type="button"
          className="rescan"
          onClick={onRescan}
          aria-label="Scanner à nouveau"
        >
          <Icon name="refresh" size={20} />
        </button>
      </nav>

      <section className="scan-scroll">
        <article className="analysis-card">
          <div className="analysis-header">
            <div className="analysis-title">
              <span>
                <Icon name="list" size={20} />
              </span>
              <div>
                <small>POINTAGE {targetFieldLabel(initialScan.target_field).toUpperCase()}</small>
                <strong>{initialScan.nom_formation}</strong>
              </div>
            </div>
            <div className="stat-total">
              <strong>{totalCount}</strong>
              <span>
                lignes
                <br />
                lues
              </span>
            </div>
          </div>

          <div className="scan-stats">
            <span className="recognized-stat">
              <Icon name="check" size={14} />
              <b>{recognizedRows.length}</b> Reconnus
            </span>
            <span className="unmatched-stat">
              <Icon name="alert" size={14} />
              <b>{reviewCount}</b> À vérifier
            </span>
          </div>
          {ignoredRowsCount > 0 && <small>{ignoredRowsCount} fausse(s) ligne(s) OCR ignorée(s) après décision administrateur.</small>}
        </article>

        {reviewCount > 0 && (
          <div className="warning" style={{ marginTop: 12 }}>
            <Icon name="alert" size={18} />
            <span>
              <strong>Vérification humaine requise ({reviewCount})</strong>
              <small>
                Les lectures OCR incertaines, non signées ou ambiguës ne sont jamais pré-cochées
                automatiquement. Vérifiez-les ou signalez-les à la page Agents IA.
              </small>
            </span>
          </div>
        )}

        {errorMsg && (
          <div
            className="warning"
            style={{ marginTop: 12, flexDirection: 'column', alignItems: 'stretch' }}
          >
            <div style={{ display: 'flex', gap: 8, alignItems: 'flex-start' }}>
              <Icon name="alert" size={18} />
              <span>
                <strong>{cooldownBlocked ? 'Protection anti-doublon (5 min)' : 'Attention'}</strong>
                <small>{errorMsg}</small>
              </span>
            </div>
            {cooldownBlocked && (
              <Button onClick={() => void handleCommit(true)} disabled={committing}>
                Forcer le pointage malgré le délai
              </Button>
            )}
          </div>
        )}

        {initialScan.vision_pending_count > 0 && (
          <div className="warning" style={{ marginTop: 12, flexDirection: 'column', alignItems: 'stretch' }}>
            <strong>Agent Vision — {waitingVision} identité(s) encore à vérifier</strong>
            <small>
              {initialScan.vision_status === 'transmis'
                ? 'Demandes transmises à l’administrateur. Les identités incertaines ne sont pas cochées.'
                : `Liaison non confirmée : ${initialScan.vision_detail || initialScan.vision_status}`}
            </small>
            {initialScan.vision_status === 'transmis' && (
              <button
                type="button"
                className="btn"
                disabled={loadingVision}
                onClick={() => void refreshVisionDecisions()}
              >
                {loadingVision ? 'Vérification en cours...' : 'Récupérer les décisions de l’administrateur'}
              </button>
            )}
            {visionMessage && <small>{visionMessage}</small>}
          </div>
        )}

        <div className="scan-segments">
          <button
            type="button"
            className={filter === 'all' ? 'active' : ''}
            onClick={() => setFilter('all')}
          >
            Tous ({totalCount})
          </button>
          <button
            type="button"
            className={filter === 'recognized' ? 'active' : ''}
            onClick={() => setFilter('recognized')}
          >
            Reconnus ({recognizedRows.length})
          </button>
          <button
            type="button"
            className={filter === 'review' ? 'active' : ''}
            onClick={() => setFilter('review')}
          >
            À vérifier ({reviewCount})
          </button>
        </div>

        {(filter !== 'review' || uncertainRecognized.length > 0) && (
          <section className="scan-section">
            <div className="scan-section-title">
              <div>
                <h2>
                  {filter === 'review'
                    ? 'Lectures incertaines à confirmer'
                    : 'Participants Reconnus'}
                </h2>
                <p>Touchez une ligne pour cocher ou décocher avant validation</p>
              </div>
              <span>{selectedIds.size}</span>
            </div>
            <div className="recognized-list">
              {displayedRecognized.length > 0 ? (
                displayedRecognized.map((row) => {
                  const isChecked = selectedIds.has(row.id_participant);
                  return (
                    <div className="review-person-row" key={row.id_participant}>
                      <button
                        type="button"
                        className={row.uncertain ? 'recognized-row is-uncertain' : 'recognized-row'}
                        onClick={() => toggleParticipant(row.id_participant)}
                        disabled={row.uncertain}
                        aria-pressed={isChecked}
                      >
                        <span className="scan-avatar">{getInitials(row.nom_complet)}</span>
                        <div className="scan-person">
                          <strong>{row.nom_complet}</strong>
                          <small>
                            {row.matricule || 'Sans matricule'}
                            {row.entreprise_nom ? ` · ${row.entreprise_nom}` : ''} · Match{' '}
                            {Math.round(row.match_score)}%
                            {typeof row.ocr_confidence === 'number'
                              ? ` · OCR ${Math.round(row.ocr_confidence * 100)}%`
                              : ''}
                            {row.recently_marked ? ' · Récent' : ''}
                          </small>
                          {row.uncertain && (
                            <span className="uncertainty-note">
                              {row.uncertainty_reason || 'Validation administrateur requise'}
                            </span>
                          )}
                        </div>
                        <div className="registered">
                          <span className={verifiedSignatureIds.has(row.id_participant) ? '' : 'unsigned'}>
                            {verifiedSignatureIds.has(row.id_participant)
                              ? 'Signature vérifiée'
                              : 'Signature à vérifier'}
                          </span>
                          <i className={isChecked ? '' : 'off'}><Icon name="check" size={13} /></i>
                        </div>
                      </button>
                      <label className="review-signature-check">
                        <input
                          type="checkbox"
                          checked={verifiedSignatureIds.has(row.id_participant)}
                          onChange={() => confirmSignature(row.id_participant)}
                          disabled={row.uncertain}
                        />
                        Signature présente (vérifiée sur la fiche)
                      </label>
                    </div>
                  );
                })
              ) : (
                <div style={{ padding: 14, fontSize: 13, color: 'var(--muted)', textAlign: 'center' }}>
                  Aucun participant reconnu sur cette feuille.
                </div>
              )}
            </div>
            {(filter === 'review' ? uncertainRecognized.length : recognizedRows.length) > 6 && (
              <button
                type="button"
                className="more-row"
                onClick={() => setShowAllRecognized((v) => !v)}
              >
                {showAllRecognized
                  ? 'Réduire la liste'
                  : `Afficher tous les participants (${
                      filter === 'review' ? uncertainRecognized.length : recognizedRows.length
                    })`}{' '}
                ⌄
              </button>
            )}
          </section>
        )}

        {filter !== 'recognized' && unmatchedRows.length > 0 && (
          <section className="scan-section anomaly-section">
            <div className="action-alert">
              <Icon name="alert" size={18} />
              <div>
                <strong>Cas ambigus ou non reconnus</strong>
                <small>Les identités incertaines sont confirmées sur Agents IA. Une fausse ligne OCR peut y être ignorée.</small>
              </div>
              <span>{unmatchedRows.length}</span>
            </div>
            <div className="anomaly-list">
              {unmatchedRows.map((item, index) => {
                const rowKey = `${item.extracted_text}-${index}`;
                const isReported = reportedKeys.has(rowKey);
                const isSending = reportingKey === rowKey;
                const cands = item.candidates ?? [];

                return (
                  <div className="anomaly-row" key={rowKey}>
                    <div className="anomaly-top">
                      <span className="alert-avatar">!</span>
                      <div className="anomaly-info">
                        <div className="anomaly-head-line">
                          <strong>{item.extracted_text}</strong>
                          <span className="issue-pill">{issueLabel(item.issue_type)}</span>
                        </div>
                        <small>{item.reason}</small>
                        {item.best_candidate_name && cands.length === 0 && (
                          <em>
                            Suggestion : {item.best_candidate_name} ({Math.round(item.match_score)}%)
                          </em>
                        )}
                      </div>
                    </div>

                    {cands.length > 0 && (
                      <div className="candidate-chips">
                        {cands.map((cand) => (
                          <button
                            type="button"
                            key={cand.id_participant}
                            className="candidate-chip"
                            disabled={initialScan.vision_pending_count > 0}
                            onClick={() => associateUnmatchedRow(index, cand.id_participant)}
                          >
                            {cand.nom_complet} ({Math.round(cand.match_score)}%)
                          </button>
                        ))}
                      </div>
                    )}

                    <div className="anomaly-actions">
                      <button
                        type="button"
                        className="anomaly-btn"
                        disabled={initialScan.vision_pending_count > 0}
                        onClick={() => setAssocIndex(index)}
                      >
                        Associer / Chercher
                      </button>
                      <button
                        type="button"
                        className={`anomaly-btn ${isReported ? 'sent' : 'secondary'}`}
                        disabled={isSending || isReported || initialScan.vision_status === 'transmis'}
                        onClick={() => void handleEscalateToAdmin(item, rowKey)}
                      >
                        {isReported
                          ? 'Signalé Agents IA ✓'
                          : isSending
                            ? 'Envoi...'
                            : 'Signaler Agents IA'}
                      </button>
                    </div>
                  </div>
                );
              })}
            </div>
          </section>
        )}
      </section>

      <div className="scan-bottom">
        <Button onClick={() => void handleCommit(false)} disabled={committing || selectedIds.size === 0}>
          {committing
            ? 'Validation en cours...'
            : `Valider (${selectedIds.size}) — ${targetFieldLabel(initialScan.target_field)}`}
        </Button>
        <button type="button" className="skip-link" onClick={onBack} disabled={committing}>
          Retour sans valider
        </button>
      </div>

      {assocIndex !== null && (
        <div className="modal-backdrop">
          <div className="modal-card" role="dialog" aria-modal="true" aria-label="Associer un participant">
            <div className="modal-head">
              <strong>Associer « {unmatchedRows[assocIndex]?.extracted_text} »</strong>
              <button
                type="button"
                className="icon-btn"
                onClick={() => {
                  setAssocIndex(null);
                  setSearchParticipant('');
                }}
                aria-label="Fermer"
              >
                <Icon name="close" size={18} />
              </button>
            </div>
            <label className="field">
              <span className="field-label">Rechercher un participant</span>
              <div className="field-input-row">
                <input
                  value={searchParticipant}
                  onChange={(e) => setSearchParticipant(e.target.value)}
                  placeholder="Nom ou matricule..."
                />
              </div>
            </label>
            <div className="candidate-modal-list">
              {filteredCandidates.map((p) => (
                <button
                  type="button"
                  key={p.id_participant}
                  className="candidate-modal-item"
                  disabled={initialScan.vision_pending_count > 0}
                  onClick={() => associateUnmatchedRow(assocIndex, p.id_participant)}
                >
                  <div>
                    <strong>{p.nom_complet}</strong>
                    <small>
                      {p.matricule || 'Sans matricule'}
                      {p.entreprise_nom ? ` · ${p.entreprise_nom}` : ''}
                    </small>
                  </div>
                  <span>Choisir</span>
                </button>
              ))}
              {filteredCandidates.length === 0 && (
                <p className="lead" style={{ textAlign: 'center', fontSize: 13, padding: 12 }}>
                  Aucun participant trouvé.
                </p>
              )}
            </div>
          </div>
        </div>
      )}
    </main>
  );
}

export default function App() {
  const [user, setUser] = useState<UserInfo | null>(() =>
    getStoredToken() ? getStoredUser() : null,
  );
  const [screen, setScreen] = useState<Screen>(() => {
    const token = getStoredToken();
    const u = getStoredUser();
    if (!token || !u) return 'login';
    return u.type_utilisateur === 'SECURITE' ? 'dashboardQr' : 'dashboardList';
  });

  const [formations, setFormations] = useState<Formation[]>([]);
  const [selectedFormationId, setSelectedFormationId] = useState<number | null>(null);
  const [summary, setSummary] = useState<DashboardSummary | null>(null);

  const [checkinResult, setCheckinResult] = useState<CheckinQrResponse | null>(null);
  const [badgeScan, setBadgeScan] = useState<ScanBadgeResponse | null>(null);
  const [confirmBadgeResult, setConfirmBadgeResult] = useState<ConfirmBadgeResponse | null>(null);
  const [sheetScanResult, setSheetScanResult] = useState<ScanSheetResponse | null>(null);

  const [busyMessage, setBusyMessage] = useState<string | null>(null);
  const [toast, setToast] = useState<{ text: string; kind: 'success' | 'error' } | null>(null);
  const [qrModalOpen, setQrModalOpen] = useState(false);
  const [qrInputToken, setQrInputToken] = useState('');

  const nativeMode = isNativeMobile();

  const showToast = useCallback((text: string, kind: 'success' | 'error' = 'success') => {
    setToast({ text, kind });
  }, []);

  useEffect(() => {
    if (!toast) return;
    const t = setTimeout(() => setToast(null), 4500);
    return () => clearTimeout(t);
  }, [toast]);

  const handleLogout = useCallback(() => {
    clearAuthSession();
    setUser(null);
    setSummary(null);
    setFormations([]);
    setBadgeScan(null);
    setSheetScanResult(null);
    setCheckinResult(null);
    setConfirmBadgeResult(null);
    setScreen('login');
  }, []);

  useEffect(() => {
    registerUnauthorizedHandler(() => {
      setUser(null);
      setScreen('login');
      showToast('Session expirée. Veuillez vous reconnecter.', 'error');
    });
    return () => registerUnauthorizedHandler(null);
  }, [showToast]);

  const loadDashboardData = useCallback(
    async (formationOverride?: number | null) => {
      if (!user) return;
      try {
        const [fList, sum] = await Promise.all([
          api.getFormations(),
          api.getDashboardSummary(formationOverride ?? undefined),
        ]);
        setFormations(fList);
        setSummary(sum);
        if (!formationOverride && sum.active_formation) {
          setSelectedFormationId(sum.active_formation.id_formation);
        } else if (!formationOverride && fList[0]) {
          setSelectedFormationId(fList[0].id_formation);
        }
      } catch (err) {
        showToast(err instanceof Error ? err.message : 'Erreur chargement dashboard', 'error');
      }
    },
    [user, showToast],
  );

  useEffect(() => {
    if (user) {
      void loadDashboardData(selectedFormationId);
    }
  }, [user, selectedFormationId, loadDashboardData]);

  function handleLoginSuccess(loggedUser: UserInfo) {
    setUser(loggedUser);
    setScreen(loggedUser.type_utilisateur === 'SECURITE' ? 'dashboardQr' : 'dashboardList');
  }

  async function processQrToken(token: string) {
    if (!user || user.type_utilisateur !== 'SECURITE') {
      showToast('Le scan QR est réservé au profil Sécurité.', 'error');
      return;
    }
    const clean = token.trim();
    if (!clean) {
      showToast('QR code vide.', 'error');
      return;
    }
    setBusyMessage('Vérification de l’invitation QR...');
    try {
      await api.scanQr(clean);
      const checkedIn = await api.checkinQr({ token_qr: clean });
      setCheckinResult(checkedIn);
      setQrModalOpen(false);
      setQrInputToken('');
      setScreen('confirmed');
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'QR code non valide.', 'error');
    } finally {
      setBusyMessage(null);
    }
  }

  async function handleStartQrScan() {
    if (!user || user.type_utilisateur !== 'SECURITE') return;
    if (nativeMode) {
      try {
        const scanned = await scanNativeQrCode();
        if (scanned) {
          await processQrToken(scanned);
        }
      } catch (err) {
        showToast(err instanceof Error ? err.message : 'Erreur scanner QR.', 'error');
      }
      return;
    }
    setQrModalOpen(true);
  }

  async function handleQrImageUpload() {
    try {
      const picked = await pickImageFileInBrowser();
      if (!picked) return;
      setBusyMessage('Lecture de l’image QR...');
      const decoded = await decodeQrFromImageBlob(picked.blob);
      setBusyMessage(null);
      if (!decoded) {
        showToast('Aucun QR code détecté dans cette image.', 'error');
        return;
      }
      await processQrToken(decoded);
    } catch (err) {
      setBusyMessage(null);
      showToast(err instanceof Error ? err.message : 'Erreur lecture QR image.', 'error');
    }
  }

  async function handleScanBadge() {
    if (!user || user.type_utilisateur !== 'SECURITE') {
      showToast('Le scan de badge est réservé au profil Sécurité.', 'error');
      return;
    }
    try {
      const captured = await capturePhotoBlob();
      if (!captured) return;
      setBusyMessage('Analyse du badge par l’agent Vision OCR (Qwen3-VL)...');
      const res = await api.scanBadge(captured.blob, captured.filename);
      setBadgeScan(res);
      setScreen(res.exists_in_db && res.participant ? 'manual' : 'manual2');
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Erreur OCR badge.', 'error');
    } finally {
      setBusyMessage(null);
    }
  }

  async function handleScanSheet() {
    if (!user || (user.type_utilisateur !== 'FORMATEUR' && user.type_utilisateur !== 'RESTAU')) {
      showToast('Le scan de fiche est réservé aux profils Formateur et Restauration.', 'error');
      return;
    }
    const formationId = selectedFormationId ?? formations[0]?.id_formation;
    if (!formationId) {
      showToast('Aucune formation disponible.', 'error');
      return;
    }
    const lockedTarget = getAllowedTargetFieldForRole(user.type_utilisateur);
    try {
      const captured = await capturePhotoBlob();
      if (!captured) return;
      setBusyMessage('Analyse multi-bandes de la feuille par l’agent Vision OCR...');
      const res = await api.scanSheet(captured.blob, formationId, lockedTarget, captured.filename);
      setSheetScanResult(res);
      setScreen('scanResults');
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Erreur OCR feuille.', 'error');
    } finally {
      setBusyMessage(null);
    }
  }

  const isSecurityUser = user?.type_utilisateur === 'SECURITE';
  const isSheetUser =
    user?.type_utilisateur === 'FORMATEUR' || user?.type_utilisateur === 'RESTAU';

  return (
    <div className={`app-shell ${nativeMode ? 'is-native' : ''}`}>
      <div className="phone">
        {toast && (
          <div className={`toast-banner ${toast.kind}`} role="status">
            <span>{toast.text}</span>
            <button
              type="button"
              onClick={() => setToast(null)}
              style={{ border: 0, background: 'transparent', color: 'inherit', padding: 2, flex: 'none' }}
              aria-label="Fermer"
            >
              <Icon name="close" size={16} />
            </button>
          </div>
        )}

        {(screen === 'login' || !user) && <LoginScreen onLoginSuccess={handleLoginSuccess} />}

        {user && isSecurityUser && screen === 'dashboardQr' && (
          <Dashboard
            user={user}
            formations={formations}
            selectedFormationId={selectedFormationId}
            onSelectFormation={(id) => setSelectedFormationId(id)}
            summary={summary}
            onRefresh={() => void loadDashboardData(selectedFormationId)}
            onScanQr={() => void handleStartQrScan()}
            onScanBadge={() => void handleScanBadge()}
            onScanSheet={() => void handleScanSheet()}
            onLogout={handleLogout}
          />
        )}

        {user && isSheetUser && screen === 'dashboardList' && (
          <Dashboard
            user={user}
            formations={formations}
            selectedFormationId={selectedFormationId}
            onSelectFormation={(id) => setSelectedFormationId(id)}
            summary={summary}
            onRefresh={() => void loadDashboardData(selectedFormationId)}
            onScanQr={() => void handleStartQrScan()}
            onScanBadge={() => void handleScanBadge()}
            onScanSheet={() => void handleScanSheet()}
            onLogout={handleLogout}
          />
        )}

        {user && isSecurityUser && screen === 'confirmed' && checkinResult && (
          <Confirmed
            result={checkinResult}
            onBack={() => {
              setScreen('dashboardQr');
              void loadDashboardData(selectedFormationId);
            }}
            onScanNext={() => void handleStartQrScan()}
          />
        )}

        {user && isSecurityUser && screen === 'manual' && badgeScan && badgeScan.participant && (
          <Manual
            scanData={badgeScan}
            onCancel={() => setScreen('dashboardQr')}
            onConfirmed={(res) => {
              setConfirmBadgeResult(res);
              setScreen('registrationConfirmed');
            }}
          />
        )}

        {user && isSecurityUser && screen === 'manual2' && badgeScan && (
          <Manual2
            scanData={badgeScan}
            onCancel={() => setScreen('dashboardQr')}
            onSelectExisting={(cand) => {
              setBadgeScan({
                ...badgeScan,
                exists_in_db: true,
                participant: {
                  id_participant: cand.id_participant,
                  nom_complet: cand.nom_complet,
                  matricule: cand.matricule,
                  email: cand.email ?? null,
                  id_entreprise: null,
                  entreprise_nom: cand.entreprise_nom,
                },
              });
              setScreen('manual');
            }}
            onConfirmed={(res) => {
              setConfirmBadgeResult(res);
              setScreen('registrationConfirmed');
            }}
          />
        )}

        {user && isSecurityUser && screen === 'registrationConfirmed' && confirmBadgeResult && (
          <RegistrationConfirmed
            result={confirmBadgeResult}
            onDone={() => {
              setScreen('dashboardQr');
              void loadDashboardData(selectedFormationId);
            }}
          />
        )}

        {user && isSheetUser && screen === 'scanResults' && sheetScanResult && (
          <ScanResults
            initialScan={sheetScanResult}
            onBack={() => {
              setScreen('dashboardList');
              void loadDashboardData(selectedFormationId);
            }}
            onRescan={() => void handleScanSheet()}
            onCommitted={(msg) => {
              showToast(msg, 'success');
              setScreen('dashboardList');
              void loadDashboardData(selectedFormationId);
            }}
            onToast={showToast}
          />
        )}

        {qrModalOpen && isSecurityUser && (
          <div className="modal-backdrop">
            <div className="modal-card" role="dialog" aria-modal="true" aria-label="Scanner un QR Code">
              <div className="modal-head">
                <strong>Scanner un QR Code</strong>
                <button
                  type="button"
                  className="icon-btn"
                  onClick={() => setQrModalOpen(false)}
                  aria-label="Fermer"
                >
                  <Icon name="close" size={18} />
                </button>
              </div>
              <p className="lead" style={{ fontSize: 13 }}>
                Importez une image QR PNG ou saisissez manuellement le jeton d’invitation.
              </p>
              <Button variant="secondary" onClick={() => void handleQrImageUpload()}>
                <Icon name="scan" size={18} /> Importer une image QR (.png)
              </Button>
              <label className="field">
                <span className="field-label">Jeton QR (ex: QR-UM6P-OCP9482-F1 ou UUID)</span>
                <div className="field-input-row">
                  <input
                    value={qrInputToken}
                    onChange={(e) => setQrInputToken(e.target.value)}
                    placeholder="QR-UM6P-..."
                  />
                </div>
              </label>
              <Button onClick={() => void processQrToken(qrInputToken)}>
                Valider l’invitation QR
              </Button>
            </div>
          </div>
        )}

        {busyMessage && (
          <div className="loading-overlay" role="status" aria-live="polite">
            <div>
              <div className="spinner" />
              <strong style={{ display: 'block', fontSize: 16, marginBottom: 6 }}>
                Traitement en cours
              </strong>
              <p className="lead" style={{ fontSize: 13 }}>
                {busyMessage}
              </p>
            </div>
          </div>
        )}

        <div className="home-indicator" />
      </div>
    </div>
  );
}
