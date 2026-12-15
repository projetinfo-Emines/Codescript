import { useCallback, useEffect, useMemo, useState, type ReactNode } from 'react';
import {
  api,
  ApiError,
  clearAuthSession,
  getServerUrl,
  getStoredToken,
  getStoredUser,
  registerUnauthorizedHandler,
  setServerUrl,
  type CheckinQrResponse,
  type ConfirmBadgeResponse,
  type DashboardSummary,
  type Formation,
  type HealthResponse,
  type ScanBadgeResponse,
  type ScanSheetResponse,
  type SheetRecognizedRow,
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

function Icon({ name, size = 22 }: { name: IconName; size?: number }) {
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

function Button({
  children,
  variant = 'primary',
  onClick,
  disabled = false,
  type = 'button',
}: {
  children: ReactNode;
  variant?: 'primary' | 'ghost';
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
    <div className="status">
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
          style={{ justifySelf: 'end' }}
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
          Administrateur
        </h1>
        <p className="lead">Entrez vos identifiants institutionnels</p>

        <form className="form" onSubmit={handleSubmit}>
          {errorMsg && (
            <div className="error-banner" role="alert">
              <Icon name="alert" size={16} />
              <span>{errorMsg}</span>
            </div>
          )}

          <label className="field">
            <span>Identifiant</span>
            <input
              placeholder="securite / formateur / restau"
              value={identifiant}
              onChange={(e) => setIdentifiant(e.target.value)}
              autoCapitalize="none"
              autoCorrect="off"
            />
            <i>
              <Icon name="mail" size={20} />
            </i>
          </label>

          <label className="field">
            <span>Mot de passe</span>
            <input
              type={showPassword ? 'text' : 'password'}
              placeholder="••••••••"
              value={motDePasse}
              onChange={(e) => setMotDePasse(e.target.value)}
            />
            <i
              role="button"
              tabIndex={0}
              aria-label="Afficher ou masquer le mot de passe"
              style={{ cursor: 'pointer' }}
              onClick={(e) => {
                e.preventDefault();
                setShowPassword((v) => !v);
              }}
            >
              <Icon name="eye" size={20} />
            </i>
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
          <div className="modal-card">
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
            <p className="lead" style={{ fontSize: 12 }}>
              Indiquez l’IP locale Wi-Fi de votre PC (ex : http://192.168.1.25:8000) pour connecter le téléphone sans recompiler l’APK.
            </p>
            <label className="field">
              <span>URL du Backend FastAPI</span>
              <input
                value={serverDraft}
                onChange={(e) => setServerDraft(e.target.value)}
                placeholder="http://192.168.1.25:8000"
                autoCapitalize="none"
              />
            </label>

            {healthState === 'ok' && healthDetail && (
              <div
                style={{
                  background: '#EAF4EB',
                  color: '#1B5E20',
                  borderRadius: 12,
                  padding: '9px 11px',
                  fontSize: 11,
                }}
              >
                <strong>Connexion OK</strong> · BDD : {healthDetail.database} · Ollama :{' '}
                {healthDetail.ollama} ({healthDetail.ollama_model})
              </div>
            )}

            {healthState === 'err' && (
              <div className="error-banner" style={{ fontSize: 11 }}>
                <span>{healthError || 'Serveur inaccessible.'}</span>
              </div>
            )}

            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 8 }}>
              <Button
                variant="ghost"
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
  mode,
  user,
  formations,
  selectedFormationId,
  onSelectFormation,
  summary,
  targetField,
  onChangeTargetField,
  onRefresh,
  onScanQr,
  onScanBadge,
  onScanSheet,
  onLogout,
}: {
  mode: 'qr' | 'list';
  user: UserInfo;
  formations: Formation[];
  selectedFormationId: number | null;
  onSelectFormation: (id: number) => void;
  summary: DashboardSummary | null;
  targetField: TargetField;
  onChangeTargetField: (t: TargetField) => void;
  onRefresh: () => void;
  onScanQr: () => void;
  onScanBadge: () => void;
  onScanSheet: () => void;
  onLogout: () => void;
}) {
  const qr = mode === 'qr';
  const active = summary?.active_formation || formations.find((f) => f.id_formation === selectedFormationId) || formations[0] || null;
  const dateParts = formatFrenchDateParts(active?.prochaine_session_date);

  const totalEmarges = summary?.total_emarges ?? 0;
  const denom = Math.max(summary?.total_inscrits ?? 0, active?.capacite ?? 0, 1);
  const pct = Math.min(100, Math.round((totalEmarges / denom) * 100));

  const roleSubtitle =
    user.type_utilisateur === 'SECURITE'
      ? 'Sécurité CCI'
      : user.type_utilisateur === 'FORMATEUR'
        ? 'Formateur'
        : 'Restauration';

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
        <span className="session-dot">
          {active?.prochaine_session_debut ? `${active.prochaine_session_debut.slice(0, 5)}` : 'En ligne'}
        </span>
        <button type="button" className="logout-btn" onClick={onLogout}>
          Quitter
        </button>
      </header>

      <section className="scroll">
        <div className="section-heading">
          <div>
            <div className="eyebrow">Aujourd’hui</div>
            <h1>Bonjour, {firstName}</h1>
          </div>
          <span className="date-badge">
            {dateParts.day}
            <br />
            <small>{dateParts.monthShort}</small>
          </span>
        </div>

        <article className="summary">
          {formations.length > 0 && (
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
          )}
          <div className="summary-meta">
            <span>
              <Icon name="calendar" size={16} /> {dateParts.full}
            </span>
            <span>
              <Icon name="pin" size={16} /> EMINES · {active?.salle_nom || 'Campus Benguerir'}
            </span>
          </div>
          <div className="counter">
            <strong>
              {totalEmarges} <em>/ {summary?.total_inscrits ?? 0}</em>
            </strong>
            <span>Émargés</span>
          </div>
          <div className="progress">
            <i style={{ width: `${pct}%` }} />
          </div>
        </article>

        <h2>Action principale</h2>

        {!qr && (
          <div className="target-pills" role="group" aria-label="Type de pointage">
            <button
              type="button"
              className={targetField === 'session' ? 'active' : ''}
              onClick={() => onChangeTargetField('session')}
            >
              Salle (Session)
            </button>
            <button
              type="button"
              className={targetField === 'resto' ? 'active' : ''}
              onClick={() => onChangeTargetField('resto')}
            >
              Restauration
            </button>
            <button
              type="button"
              className={targetField === 'entree_cci' ? 'active' : ''}
              onClick={() => onChangeTargetField('entree_cci')}
            >
              Entrée CCI
            </button>
          </div>
        )}

        <div className="actions">
          {qr ? (
            <>
              <button type="button" className="action-card primary-card" onClick={onScanQr}>
                <span className="action-icon">
                  <Icon name="scan" size={30} />
                </span>
                <span>
                  <strong>Scanner un QR Code</strong>
                  <small>Pointez vers l’invitation digitale ou papier</small>
                </span>
                <b>›</b>
              </button>
              <button type="button" className="action-card" onClick={onScanBadge}>
                <span className="action-icon pale">
                  <Icon name="face" size={28} />
                </span>
                <span>
                  <strong>Scanner un Badge (OCR)</strong>
                  <small>Sans invitation · Vérification & inscription sur place</small>
                </span>
                <b>›</b>
              </button>
            </>
          ) : (
            <button type="button" className="action-card primary-card" onClick={onScanSheet}>
              <span className="action-icon">
                <Icon name="list" size={28} />
              </span>
              <span>
                <strong>Scanner une Liste de Noms</strong>
                <small>Feuille d’émargement manuscrite · OCR IA local</small>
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
              const badgeStatus = qr
                ? pt.entree_cci
                  ? 'Entrée CCI'
                  : 'En attente'
                : targetField === 'resto'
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
                      <Icon name="check" size={13} />
                    </i>
                    {badgeStatus}
                  </span>
                </div>
              );
            })
          ) : (
            <div className="person-row" style={{ justifyContent: 'center', color: 'var(--muted)', fontSize: 12 }}>
              Aucun pointage enregistré pour le moment.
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
          <Icon name="check" size={42} />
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
              <Icon name="check" size={16} />
            </span>
          </div>
          <div className="info-row">
            <small>ENTREPRISE / ORGANISME</small>
            <strong>{result.entreprise_nom || 'Participant externe / UM6P'}</strong>
          </div>
          <div className="course">
            <Icon name="cap" />
            <div>
              <small>FORMATION & SALLE</small>
              <strong>{result.nom_formation}</strong>
              <span>
                <Icon name="pin" size={14} /> {result.salle_nom || 'Centre CCI EMINES'}
              </span>
            </div>
          </div>
          <div className="time-badge">
            <Icon name="clock" size={17} />
            Enregistré à <strong>{timeStr}</strong>
          </div>
        </article>
      </section>
      <div className="bottom-action result-actions">
        <Button onClick={onScanNext}>
          <Icon name="scan" size={19} /> Scanner le suivant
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
            <strong>Aucune réservation trouvée</strong>
            <small>Badge reconnu en base — inscription sur place requise</small>
          </span>
        </div>

        {errorMsg && (
          <div className="error-banner" style={{ marginTop: 10 }}>
            <span>{errorMsg}</span>
          </div>
        )}

        <div className="section-label">INFORMATIONS PARTICIPANT</div>
        <article className="user-card">
          <div className="user-card-head">
            <div className="profile-avatar small">{getInitials(participant.nom_complet)}</div>
            <div>
              <h2>{participant.nom_complet}</h2>
              <p>Données vérifiées dans l’annuaire</p>
            </div>
            <span className="verified">
              <Icon name="check" size={13} />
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
          </dl>
        </article>

        <div className="section-label">ASSIGNER À UNE FORMATION</div>
        <label className="select-field">
          <span>Formation</span>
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
          <b>⌄</b>
        </label>

        <button type="button" className="checkbox-row" onClick={() => setChecked(!checked)}>
          <i className={checked ? 'checked' : ''}>{checked && <Icon name="check" size={13} />}</i>
          <span>
            <strong>Valider la présence immédiatement</strong>
            <small>Enregistrer l’entrée CCI après l’inscription sur place</small>
          </span>
        </button>
      </section>

      <div className="bottom-action manual-actions">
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
  onConfirmed,
}: {
  scanData: ScanBadgeResponse;
  onCancel: () => void;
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
        <strong>Inscription manuelle</strong>
        <button type="button" className="icon-btn" onClick={onCancel} aria-label="Fermer">
          <Icon name="close" />
        </button>
      </nav>

      <section className="manual-scroll">
        <div className="warning">
          <Icon name="alert" size={19} />
          <span>
            <strong>Nouveau participant détecté</strong>
            <small>Badge absent de la base — complétez l’email pour l’inscrire</small>
          </span>
        </div>

        {errorMsg && (
          <div className="error-banner" style={{ marginTop: 10 }}>
            <span>{errorMsg}</span>
          </div>
        )}

        <div className="section-label">INFORMATIONS PARTICIPANT (OCR)</div>
        <article className="user-card">
          <div className="user-card-head">
            <div className="profile-avatar small">{getInitials(nomComplet)}</div>
            <div>
              <h2>{nomComplet || 'Participant inconnu'}</h2>
              <p>Extrait du badge ({Math.round((scanData.ocr.confidence || 0) * 100)}% confiance)</p>
            </div>
            <span className="verified">
              <Icon name="check" size={13} />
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

        <label className="field manual-email">
          <span>Nom complet</span>
          <input
            value={nomComplet}
            onChange={(e) => setNomComplet(e.target.value)}
            placeholder="Prénom Nom"
          />
          <i>
            <Icon name="person" size={18} />
          </i>
        </label>

        <label className="field manual-email">
          <span>Matricule Badge</span>
          <input
            value={matricule}
            onChange={(e) => setMatricule(e.target.value)}
            placeholder="ex: NEW-9901"
          />
          <i>
            <Icon name="face" size={18} />
          </i>
        </label>

        <label className="field manual-email">
          <span>Email *</span>
          <input
            type="email"
            placeholder="prenom.nom@ocpgroup.ma"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
          />
          <i>
            <Icon name="mail" size={20} />
          </i>
        </label>

        <div className="section-label">ORGANISME & FORMATION</div>
        <label className="select-field" style={{ marginBottom: 10 }}>
          <span>Entreprise / Organisme</span>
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
          <b>⌄</b>
        </label>

        <label className="select-field">
          <span>Formation</span>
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
          <b>⌄</b>
        </label>

        <button type="button" className="checkbox-row" onClick={() => setChecked(!checked)}>
          <i className={checked ? 'checked' : ''}>{checked && <Icon name="check" size={13} />}</i>
          <span>
            <strong>Valider la présence immédiatement</strong>
            <small>Enregistrer l’émargement après l’inscription</small>
          </span>
        </button>
      </section>

      <div className="bottom-action manual-actions">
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
      <section className="confirm-simple">
        <div className="success-mark">
          <Icon name="check" size={42} />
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
            <Icon name="mail" size={22} />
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
}: {
  initialScan: ScanSheetResponse;
  onBack: () => void;
  onRescan: () => void;
  onCommitted: (msg: string) => void;
}) {
  const [filter, setFilter] = useState<'all' | 'recognized' | 'review'>('all');
  const [recognizedRows, setRecognizedRows] = useState<SheetRecognizedRow[]>(
    initialScan.recognized,
  );
  const [unmatchedRows, setUnmatchedRows] = useState(initialScan.unmatched);
  const [verifiedSignatureIds, setVerifiedSignatureIds] = useState<Set<number>>(
    () => new Set(initialScan.recognized.filter((r) => r.is_signed).map((r) => r.id_participant)),
  );
  const [ignoredRowsCount, setIgnoredRowsCount] = useState(0);
  const [waitingVision, setWaitingVision] = useState(initialScan.vision_pending_count);
  const [selectedIds, setSelectedIds] = useState<Set<number>>(
    () => new Set(initialScan.recognized.filter((r) => r.is_signed && !r.uncertain).map((r) => r.id_participant)),
  );
  const [showAllRecognized, setShowAllRecognized] = useState(false);

  const [assocIndex, setAssocIndex] = useState<number | null>(null);
  const [searchParticipant, setSearchParticipant] = useState('');

  const [committing, setCommitting] = useState(false);
  const [cooldownBlocked, setCooldownBlocked] = useState(false);
  const [loadingVision, setLoadingVision] = useState(false);
  const [visionMessage, setVisionMessage] = useState<string | null>(null);
  const [appliedVisionIds, setAppliedVisionIds] = useState<Set<number>>(new Set());
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const visibleRecognized = showAllRecognized ? recognizedRows : recognizedRows.slice(0, 6);
  const totalCount = recognizedRows.length + unmatchedRows.length;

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
        const acceptedIds = new Set<number>();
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
          if (decision.is_signed) {
            acceptedIds.add(candidate.id_participant);
            setVerifiedSignatureIds((prev) => new Set([...prev, candidate.id_participant]));
          }
        }
        setAppliedVisionIds(updatedIds);
        setSelectedIds((previous) => new Set([...previous, ...acceptedIds]));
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

  function associateUnmatched(participantId: number) {
    if (initialScan.vision_pending_count > 0) {
      setVisionMessage('La confirmation de cette identité doit venir de la page Agents IA.');
      setAssocIndex(null);
      return;
    }
    if (assocIndex === null) return;
    const candidate = initialScan.all_participants.find((p) => p.id_participant === participantId);
    const row = unmatchedRows[assocIndex];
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
          uncertain: false,
          inscribed_in_formation: true,
          already_marked: false,
          recently_marked: false,
        },
      ];
    });
    if (row.is_signed) {
      setVerifiedSignatureIds((prev) => new Set(prev).add(candidate.id_participant));
      setSelectedIds((prev) => new Set(prev).add(candidate.id_participant));
    }
    setUnmatchedRows((prev) => prev.filter((_, idx) => idx !== assocIndex));
    setAssocIndex(null);
    setSearchParticipant('');
  }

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
          <Icon name="refresh" size={21} />
        </button>
      </nav>

      <section className="scan-scroll">
        <article className="analysis-card">
          <div className="analysis-title">
            <span>
              <Icon name="list" size={20} />
            </span>
            <div>
              <small>ANALYSE TERMINÉE ({initialScan.target_field.toUpperCase()})</small>
              <strong>{initialScan.nom_formation}</strong>
            </div>
          </div>
          <div className="stat-total">
            <strong>{totalCount}</strong>
            <span>
              noms
              <br />
              détectés
            </span>
          </div>
          <div className="scan-stats">
            <span className="recognized-stat">
              <Icon name="check" size={14} />
              <b>{recognizedRows.length}</b> Reconnus en base
            </span>
            <span className="unmatched-stat">
              <Icon name="alert" size={14} />
              <b>{unmatchedRows.length}</b> Non reconnus
            </span>
          </div>
          {ignoredRowsCount > 0 && <small>{ignoredRowsCount} fausse(s) ligne(s) OCR ignorée(s) après décision administrateur.</small>}
        </article>

        {errorMsg && (
          <div className="warning" style={{ marginTop: 12, flexDirection: 'column', alignItems: 'stretch' }}>
            <div style={{ display: 'flex', gap: 8, alignItems: 'center' }}>
              <Icon name="alert" size={17} />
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
            À vérifier ({unmatchedRows.length})
          </button>
        </div>

        {filter !== 'review' && (
          <section className="scan-section">
            <div className="scan-section-title">
              <div>
                <h2>Participants Reconnus</h2>
                <p>Touchez une ligne pour cocher / décocher avant validation</p>
              </div>
              <span>{selectedIds.size}</span>
            </div>
            <div className="recognized-list">
              {visibleRecognized.length > 0 ? (
                visibleRecognized.map((row) => {
                  const isChecked = selectedIds.has(row.id_participant);
                  return (
                    <div className="review-person-row" key={row.id_participant}>
                      <button
                        type="button"
                        className="recognized-row"
                        onClick={() => toggleParticipant(row.id_participant)}
                        disabled={row.uncertain}
                        aria-pressed={isChecked}
                      >
                        <span className="scan-avatar">{getInitials(row.nom_complet)}</span>
                        <div className="scan-person">
                          <strong>{row.nom_complet}</strong>
                          <small>
                            {row.matricule || 'Sans matricule'}
                            {row.entreprise_nom ? ` • ${row.entreprise_nom}` : ''} ·{' '}
                            {Math.round(row.match_score)}%
                            {row.uncertain ? ' · Validation administrateur requise' : ''}
                            {row.recently_marked ? ' · Récent' : ''}
                          </small>
                        </div>
                        <div className="registered">
                          <span className={verifiedSignatureIds.has(row.id_participant) ? '' : 'unsigned'}>
                            {verifiedSignatureIds.has(row.id_participant) ? 'Signature vérifiée' : 'Signature à vérifier'}
                          </span>
                          <i className={isChecked ? '' : 'off'}><Icon name="check" size={13} /></i>
                        </div>
                      </button>
                      <label className="review-signature-check">
                        <input
                          type="checkbox"
                          checked={verifiedSignatureIds.has(row.id_participant)}
                          onChange={() => confirmSignature(row.id_participant)}
                        />
                        Signature présente (vérifiée sur la fiche)
                      </label>
                    </div>
                  );
                })
              ) : (
                <div style={{ padding: 14, fontSize: 12, color: 'var(--muted)', textAlign: 'center' }}>
                  Aucun participant reconnu sur cette feuille.
                </div>
              )}
            </div>
            {recognizedRows.length > 6 && (
              <button
                type="button"
                className="more-row"
                onClick={() => setShowAllRecognized((v) => !v)}
              >
                {showAllRecognized
                  ? 'Réduire la liste'
                  : `Afficher les ${recognizedRows.length - 6} autres participants`}{' '}
                <span>⌄</span>
              </button>
            )}
          </section>
        )}

        {filter !== 'recognized' && unmatchedRows.length > 0 && (
          <section className="scan-section anomaly-section">
            <div className="action-alert">
              <Icon name="alert" size={17} />
              <div>
                <strong>Nécessite une action</strong>
                <small>À faire confirmer par l’administrateur. Une fausse lecture peut être ignorée depuis Agents IA.</small>
              </div>
              <span>{unmatchedRows.length}</span>
            </div>
            <div className="anomaly-list">
              {unmatchedRows.map((item, index) => (
                <div className="anomaly-row" key={`${item.extracted_text}-${index}`}>
                  <span className="alert-avatar">!</span>
                  <div>
                    <strong>{item.extracted_text}</strong>
                    <small>{item.reason}</small>
                    <em>
                      {item.best_candidate_name
                        ? `Suggestion : ${item.best_candidate_name} (${Math.round(item.match_score)}%)`
                        : 'Aucune suggestion proche'}
                    </em>
                  </div>
                  <button type="button" disabled={initialScan.vision_pending_count > 0}
                    onClick={() => setAssocIndex(index)}>
                    Associer
                    <br />/ Lier
                  </button>
                </div>
              ))}
            </div>
          </section>
        )}
      </section>

      <div className="scan-bottom">
        <Button onClick={() => void handleCommit(false)} disabled={committing || selectedIds.size === 0}>
          {committing
            ? 'Validation en cours...'
            : `Valider le pointage des ${selectedIds.size} participants`}
        </Button>
        <button type="button" className="skip-link" onClick={onBack} disabled={committing}>
          Retour sans valider
        </button>
      </div>

      {assocIndex !== null && (
        <div className="modal-backdrop">
          <div className="modal-card">
            <div className="modal-head">
              <strong>Associer « {unmatchedRows[assocIndex]?.extracted_text} »</strong>
              <button
                type="button"
                className="icon-btn"
                onClick={() => {
                  setAssocIndex(null);
                  setSearchParticipant('');
                }}
              >
                <Icon name="close" size={18} />
              </button>
            </div>
            <label className="field">
              <span>Rechercher un participant</span>
              <input
                value={searchParticipant}
                onChange={(e) => setSearchParticipant(e.target.value)}
                placeholder="Nom ou matricule..."
              />
            </label>
            <div style={{ display: 'grid', gap: 6, maxHeight: 230, overflow: 'auto' }}>
              {filteredCandidates.map((p) => (
                <button
                  type="button"
                  key={p.id_participant}
                  onClick={() => associateUnmatched(p.id_participant)}
                  style={{
                    border: '1px solid var(--line)',
                    borderRadius: 12,
                    padding: '9px 11px',
                    background: 'white',
                    textAlign: 'left',
                    display: 'flex',
                    justifyContent: 'space-between',
                    alignItems: 'center',
                  }}
                >
                  <div>
                    <strong style={{ fontSize: 12, display: 'block' }}>{p.nom_complet}</strong>
                    <small style={{ fontSize: 10, color: 'var(--muted)' }}>
                      {p.matricule || 'Sans matricule'}
                      {p.entreprise_nom ? ` · ${p.entreprise_nom}` : ''}
                    </small>
                  </div>
                  <span style={{ color: 'var(--accent)', fontSize: 11, fontWeight: 700 }}>
                    Choisir
                  </span>
                </button>
              ))}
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
  const [targetField, setTargetField] = useState<TargetField>(() => {
    const u = getStoredUser();
    return u?.type_utilisateur === 'RESTAU' ? 'resto' : 'session';
  });

  const [checkinResult, setCheckinResult] = useState<CheckinQrResponse | null>(null);
  const [badgeScan, setBadgeScan] = useState<ScanBadgeResponse | null>(null);
  const [confirmBadgeResult, setConfirmBadgeResult] = useState<ConfirmBadgeResponse | null>(null);
  const [sheetScanResult, setSheetScanResult] = useState<ScanSheetResponse | null>(null);

  const [busyMessage, setBusyMessage] = useState<string | null>(null);
  const [toast, setToast] = useState<{ text: string; kind: 'success' | 'error' } | null>(null);
  const [qrModalOpen, setQrModalOpen] = useState(false);
  const [qrInputToken, setQrInputToken] = useState('');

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
    setTargetField(loggedUser.type_utilisateur === 'RESTAU' ? 'resto' : 'session');
    setScreen(loggedUser.type_utilisateur === 'SECURITE' ? 'dashboardQr' : 'dashboardList');
  }

  async function processQrToken(token: string) {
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
    if (isNativeMobile()) {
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
    try {
      const captured = await capturePhotoBlob();
      if (!captured) return;
      setBusyMessage('Analyse du badge par l’agent OCR local (Qwen3-VL)...');
      const res = await api.scanBadge(captured.blob, captured.filename);
      setBadgeScan(res);
      setScreen(res.exists_in_db ? 'manual' : 'manual2');
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Erreur OCR badge.', 'error');
    } finally {
      setBusyMessage(null);
    }
  }

  async function handleScanSheet() {
    const formationId = selectedFormationId ?? formations[0]?.id_formation;
    if (!formationId) {
      showToast('Aucune formation disponible.', 'error');
      return;
    }
    try {
      const captured = await capturePhotoBlob();
      if (!captured) return;
      setBusyMessage('Analyse multi-bandes de la feuille par l’OCR IA local...');
      const res = await api.scanSheet(captured.blob, formationId, targetField, captured.filename);
      setSheetScanResult(res);
      setScreen('scanResults');
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Erreur OCR feuille.', 'error');
    } finally {
      setBusyMessage(null);
    }
  }

  return (
    <div className="app-shell">
      <div className="phone">
        {toast && (
          <div className={`toast-banner ${toast.kind}`} role="status">
            <span>{toast.text}</span>
            <button
              type="button"
              onClick={() => setToast(null)}
              style={{ border: 0, background: 'transparent', color: 'inherit', padding: 2 }}
              aria-label="Fermer"
            >
              <Icon name="close" size={14} />
            </button>
          </div>
        )}

        {screen === 'login' && <LoginScreen onLoginSuccess={handleLoginSuccess} />}

        {screen === 'dashboardQr' && user && (
          <Dashboard
            mode="qr"
            user={user}
            formations={formations}
            selectedFormationId={selectedFormationId}
            onSelectFormation={(id) => setSelectedFormationId(id)}
            summary={summary}
            targetField="entree_cci"
            onChangeTargetField={setTargetField}
            onRefresh={() => void loadDashboardData(selectedFormationId)}
            onScanQr={() => void handleStartQrScan()}
            onScanBadge={() => void handleScanBadge()}
            onScanSheet={() => void handleScanSheet()}
            onLogout={handleLogout}
          />
        )}

        {screen === 'dashboardList' && user && (
          <Dashboard
            mode="list"
            user={user}
            formations={formations}
            selectedFormationId={selectedFormationId}
            onSelectFormation={(id) => setSelectedFormationId(id)}
            summary={summary}
            targetField={targetField}
            onChangeTargetField={setTargetField}
            onRefresh={() => void loadDashboardData(selectedFormationId)}
            onScanQr={() => void handleStartQrScan()}
            onScanBadge={() => void handleScanBadge()}
            onScanSheet={() => void handleScanSheet()}
            onLogout={handleLogout}
          />
        )}

        {screen === 'confirmed' && checkinResult && (
          <Confirmed
            result={checkinResult}
            onBack={() => {
              setScreen('dashboardQr');
              void loadDashboardData(selectedFormationId);
            }}
            onScanNext={() => void handleStartQrScan()}
          />
        )}

        {screen === 'manual' && badgeScan && (
          <Manual
            scanData={badgeScan}
            onCancel={() => setScreen('dashboardQr')}
            onConfirmed={(res) => {
              setConfirmBadgeResult(res);
              setScreen('registrationConfirmed');
            }}
          />
        )}

        {screen === 'manual2' && badgeScan && (
          <Manual2
            scanData={badgeScan}
            onCancel={() => setScreen('dashboardQr')}
            onConfirmed={(res) => {
              setConfirmBadgeResult(res);
              setScreen('registrationConfirmed');
            }}
          />
        )}

        {screen === 'registrationConfirmed' && confirmBadgeResult && (
          <RegistrationConfirmed
            result={confirmBadgeResult}
            onDone={() => {
              setScreen('dashboardQr');
              void loadDashboardData(selectedFormationId);
            }}
          />
        )}

        {screen === 'scanResults' && sheetScanResult && (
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
          />
        )}

        {qrModalOpen && (
          <div className="modal-backdrop">
            <div className="modal-card">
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
              <p className="lead" style={{ fontSize: 12 }}>
                Importez une image QR PNG ou saisissez manuellement le jeton d’invitation.
              </p>
              <Button variant="ghost" onClick={() => void handleQrImageUpload()}>
                <Icon name="scan" size={18} /> Importer une image QR (.png)
              </Button>
              <label className="field">
                <span>Jeton QR (ex: QR-UM6P-OCP9482-F1)</span>
                <input
                  value={qrInputToken}
                  onChange={(e) => setQrInputToken(e.target.value)}
                  placeholder="QR-UM6P-..."
                />
              </label>
              <Button onClick={() => void processQrToken(qrInputToken)}>
                Valider l’invitation QR
              </Button>
            </div>
          </div>
        )}

        {busyMessage && (
          <div className="loading-overlay">
            <div>
              <div className="spinner" />
              <strong style={{ display: 'block', fontSize: 15, marginBottom: 6 }}>
                Traitement en cours
              </strong>
              <p className="lead" style={{ fontSize: 12 }}>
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
