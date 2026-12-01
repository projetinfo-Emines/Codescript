// ==============================================================================
// UM6P Attendance App - Client Controller
// ==============================================================================

const API_BASE = "/api";
let currentAuth = {
  token: localStorage.getItem("um6p_token") || null,
  role: localStorage.getItem("um6p_role") || null,
  user_id: localStorage.getItem("um6p_user_id") || null,
  identifiant: localStorage.getItem("um6p_identifiant") || null
};

let currentFormationId = 1;
let currentPointages = [];
let html5QrCode = null;
let currentScanMode = "QR"; // "QR" or "BADGE"
let currentSheetRows = [];

// Initialize Lucide icons on load
document.addEventListener("DOMContentLoaded", () => {
  lucide.createIcons();
  setupLoginForm();
  
  if (currentAuth.token) {
    onLoginSuccess(currentAuth);
  } else {
    navTo("screen-login");
  }
});

function setupLoginForm() {
  const form = document.getElementById("login-form");
  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    const identifiant = document.getElementById("login-identifiant").value.trim();
    const mot_de_passe = document.getElementById("login-password").value.trim();

    try {
      const resp = await fetch(`${API_BASE}/auth/login`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ identifiant, mot_de_passe })
      });

      if (!resp.ok) {
        const err = await resp.json();
        alert(err.detail || "Identifiant ou mot de passe incorrect");
        return;
      }

      const data = await resp.json();
      currentAuth = {
        token: data.access_token,
        role: data.role,
        user_id: data.user_id,
        identifiant: data.identifiant
      };

      localStorage.setItem("um6p_token", data.access_token);
      localStorage.setItem("um6p_role", data.role);
      localStorage.setItem("um6p_user_id", data.user_id);
      localStorage.setItem("um6p_identifiant", data.identifiant);

      onLoginSuccess(currentAuth);
    } catch (err) {
      alert("Erreur de connexion au serveur backend : " + err.message);
    }
  });

  document.getElementById("btn-toggle-password").addEventListener("click", () => {
    const input = document.getElementById("login-password");
    input.type = input.type === "password" ? "text" : "password";
  });

  document.getElementById("btn-logout").addEventListener("click", () => {
    logout();
  });
}

function setQuickLogin(username, password) {
  document.getElementById("login-identifiant").value = username;
  document.getElementById("login-password").value = password;
  
  document.querySelectorAll(".demo-role-pills .pill").forEach(p => p.classList.remove("active"));
  event.target.classList.add("active");
}

function onLoginSuccess(auth) {
  document.body.classList.add("logged-in");
  // Update header role badge and names
  const roleBadge = document.getElementById("user-role-badge");
  const greeting = document.getElementById("user-identifiant-txt");
  const fullname = document.getElementById("user-role-fullname");

  greeting.textContent = auth.identifiant;

  if (auth.role === "SECURITE") {
    roleBadge.textContent = "SEC";
    fullname.textContent = "Agent Contrôle Entrée (Campus / CCI)";
  } else if (auth.role === "FORMATEUR") {
    roleBadge.textContent = "FMT";
    fullname.textContent = "Formateur / Enseignant (Présence Salle)";
  } else if (auth.role === "RESTAU") {
    roleBadge.textContent = "RES";
    fullname.textContent = "Gestionnaire Restauration & Repas";
  }

  navTo("screen-dashboard");
  refreshDashboard();
}

function logout() {
  document.body.classList.remove("logged-in");
  localStorage.clear();
  currentAuth = { token: null, role: null, user_id: null, identifiant: null };
  if (html5QrCode) {
    try { html5QrCode.stop(); } catch (e) {}
  }
  navTo("screen-login");
}

function getAuthHeaders() {
  return {
    "Authorization": `Bearer ${currentAuth.token}`,
    "Content-Type": "application/json"
  };
}

// Navigation between screens
function navTo(screenId) {
  document.querySelectorAll(".screen").forEach(s => s.classList.remove("active"));
  const target = document.getElementById(screenId);
  if (target) {
    target.classList.add("active");
  }

  // Update bottom nav active state
  document.querySelectorAll(".bottom-nav .nav-item").forEach(item => {
    item.classList.remove("active");
  });

  if (screenId === "screen-dashboard") {
    document.querySelectorAll(".bottom-nav .nav-item")[0]?.classList.add("active");
    refreshDashboard();
  } else if (screenId === "screen-scanner") {
    document.querySelectorAll(".bottom-nav .nav-item")[1]?.classList.add("active");
    startCameraScanner();
  } else if (screenId === "screen-sheet-ocr") {
    document.querySelectorAll(".bottom-nav .nav-item")[2]?.classList.add("active");
  } else if (screenId === "screen-participants") {
    document.querySelectorAll(".bottom-nav .nav-item")[3]?.classList.add("active");
    loadParticipantsList();
  }

  // Stop camera if moving away from scanner
  if (screenId !== "screen-scanner" && html5QrCode) {
    try {
      html5QrCode.stop().catch(() => {});
    } catch (e) {}
  }

  // Refresh icons
  lucide.createIcons();
}

// ==============================================================================
// DASHBOARD & STATS
// ==============================================================================
async function refreshDashboard() {
  try {
    const statsResp = await fetch(`${API_BASE}/pointages/stats?id_formation=${currentFormationId}`, {
      headers: getAuthHeaders()
    });
    if (statsResp.ok) {
      const stats = await statsResp.json();
      document.getElementById("stat-inscrits").textContent = stats.total_inscrits;
      document.getElementById("stat-cci").textContent = stats.total_entrees_cci;
      document.getElementById("stat-salle").textContent = stats.total_presences_session;
      document.getElementById("stat-repas").textContent = stats.total_repas_servis;
    }
  } catch (e) {
    console.error("Error refreshing stats", e);
  }
}

// ==============================================================================
// LIVE CAMERA SCANNER (QR & BADGE)
// ==============================================================================
function setScanMode(mode) {
  currentScanMode = mode;
  document.getElementById("btn-mode-qr").classList.toggle("active", mode === "QR");
  document.getElementById("btn-mode-badge").classList.toggle("active", mode === "BADGE");
  
  const instruction = document.getElementById("scanner-instruction-txt");
  if (mode === "QR") {
    instruction.textContent = "Placez le QR Code de l'invitation dans le cadre";
  } else {
    instruction.textContent = "Cadrez le matricule imprimé sur le badge physique";
  }
}

function startCameraScanner() {
  if (html5QrCode) {
    try { html5QrCode.stop().catch(() => {}); } catch(e){}
  }

  const qrContainer = document.getElementById("qr-reader");
  if (!qrContainer) return;

  html5QrCode = new Html5Qrcode("qr-reader");
  const config = { fps: 10, qrbox: { width: 220, height: 220 } };

  html5QrCode.start(
    { facingMode: "environment" },
    config,
    (decodedText) => {
      // Detected QR
      onCodeScanned(decodedText);
    },
    (errorMessage) => {
      // Ignore frame errors
    }
  ).catch(err => {
    console.warn("Camera not available on this device:", err);
    document.getElementById("scanner-instruction-txt").textContent = "Caméra non accessible. Utilisez les boutons de simulation ci-dessous.";
  });
}

function toggleTorch() {
  const btn = document.getElementById("btn-toggle-torch");
  btn.classList.toggle("active");
}

async function onCodeScanned(token) {
  if (currentScanMode === "QR") {
    await submitQRCheckin(token);
  } else {
    await submitBadgeCheckin(token);
  }
}

async function submitQRCheckin(token_qr) {
  try {
    const resp = await fetch(`${API_BASE}/pointages/checkin-qr`, {
      method: "POST",
      headers: getAuthHeaders(),
      body: JSON.stringify({ token_qr, id_formation: currentFormationId })
    });

    const data = await resp.json();
    if (!resp.ok) {
      showScanModal({
        success: false,
        title: "Scan Invalide",
        message: data.detail || "QR code non reconnu dans le système",
        alert_type: "error"
      });
      return;
    }

    showScanModal(data);
    refreshDashboard();
  } catch (err) {
    showScanModal({
      success: false,
      title: "Erreur Réseau",
      message: err.message,
      alert_type: "error"
    });
  }
}

async function submitBadgeCheckin(matricule) {
  try {
    const resp = await fetch(`${API_BASE}/pointages/checkin-badge`, {
      method: "POST",
      headers: getAuthHeaders(),
      body: JSON.stringify({ matricule, id_formation: currentFormationId })
    });

    const data = await resp.json();
    if (!resp.ok) {
      showScanModal({
        success: false,
        title: "Badge Non Reconnu",
        message: data.detail || "Matricule introuvable",
        alert_type: "error"
      });
      return;
    }

    showScanModal(data);
    refreshDashboard();
  } catch (err) {
    showScanModal({
      success: false,
      title: "Erreur Réseau",
      message: err.message,
      alert_type: "error"
    });
  }
}

function simulateScanQR(token) {
  submitQRCheckin(token);
}

function simulateScanBadge(mat) {
  submitBadgeCheckin(mat);
}

async function handleBadgeFileUpload(e) {
  const file = e.target.files[0];
  if (!file) return;

  const formData = new FormData();
  formData.append("file", file);
  formData.append("id_formation", currentFormationId);

  try {
    const resp = await fetch(`${API_BASE}/vision/badge-scan`, {
      method: "POST",
      headers: { "Authorization": `Bearer ${currentAuth.token}` },
      body: formData
    });

    const data = await resp.json();
    if (data.found && data.matched_participant) {
      submitBadgeCheckin(data.matched_participant.matricule);
    } else {
      showScanModal({
        success: false,
        title: "Badge Non Reconnu",
        message: `OCR a extrait: ${data.extracted?.matricule || "N/A"}. Aucun participant correspondant.`,
        alert_type: "warning"
      });
    }
  } catch (err) {
    alert("Erreur lors de l'analyse du badge : " + err.message);
  }
}

function showScanModal(result) {
  const modal = document.getElementById("modal-scan-result");
  const iconBox = document.getElementById("modal-status-icon");
  const title = document.getElementById("modal-status-title");
  const msg = document.getElementById("modal-status-msg");
  const partCard = document.getElementById("modal-participant-card");

  iconBox.className = "modal-status-icon " + (result.alert_type || (result.success ? "success" : "error"));
  title.textContent = result.success ? (result.alert_type === "warning" ? "Attention !" : "Pointage Validé") : "Échec du pointage";
  msg.textContent = result.message || "";

  if (result.participant) {
    partCard.style.display = "block";
    document.getElementById("modal-part-name").textContent = result.participant.nom_complet;
    document.getElementById("modal-part-ent").textContent = result.participant.nom_entreprise || "Indépendant / Non affilié";
    document.getElementById("modal-part-mat").textContent = result.participant.matricule || "N/A";
    document.getElementById("modal-part-type").textContent = result.pointage?.type_inscription || "Inscrit";
  } else {
    partCard.style.display = "none";
  }

  modal.style.display = "flex";
  lucide.createIcons();
}

function closeScanModal() {
  document.getElementById("modal-scan-result").style.display = "none";
}

// ==============================================================================
// FEUILLE D'ÉMARGEMENT OCR IA
// ==============================================================================
async function handleSheetUpload(e) {
  const file = e.target.files[0];
  if (!file) return;
  await processSheetFile(file);
}

async function simulateSheetScan() {
  // Use simulated demo sheet
  const canvas = document.createElement("canvas");
  canvas.width = 400;
  canvas.height = 400;
  const ctx = canvas.getContext("2d");
  ctx.fillStyle = "#fff";
  ctx.fillRect(0, 0, 400, 400);
  ctx.fillStyle = "#000";
  ctx.fillText("Feuille d'émargement UM6P", 20, 20);

  canvas.toBlob(async (blob) => {
    const file = new File([blob], "demo_sheet.png", { type: "image/png" });
    await processSheetFile(file);
  });
}

async function processSheetFile(file) {
  const spinner = document.getElementById("sheet-loading-spinner");
  const results = document.getElementById("sheet-results-container");

  spinner.style.display = "block";
  results.style.display = "none";

  const formData = new FormData();
  formData.append("file", file);
  formData.append("id_formation", currentFormationId);

  try {
    const resp = await fetch(`${API_BASE}/vision/sheet-scan`, {
      method: "POST",
      headers: { "Authorization": `Bearer ${currentAuth.token}` },
      body: formData
    });

    if (!resp.ok) {
      const err = await resp.json();
      throw new Error(err.detail || "Erreur analyse feuille");
    }

    const data = await resp.json();
    currentSheetRows = data.rows || [];
    renderSheetTable(data);
  } catch (err) {
    alert("Erreur lors de l'extraction OCR : " + err.message);
  } finally {
    spinner.style.display = "none";
  }
}

function renderSheetTable(data) {
  const results = document.getElementById("sheet-results-container");
  const tbody = document.getElementById("sheet-table-body");
  const countBadge = document.getElementById("sheet-match-count");

  countBadge.textContent = `${data.total_matched} / ${data.total_detected} détectés`;
  tbody.innerHTML = "";

  data.rows.forEach((r, idx) => {
    const tr = document.createElement("tr");

    let scoreClass = "low";
    if (r.similarity_score >= 90) scoreClass = "high";
    else if (r.similarity_score >= 60) scoreClass = "mid";

    const isChecked = r.selected_for_commit ? "checked" : "";
    const isDisabled = (!r.is_matched || r.deja_present) ? "disabled" : "";

    tr.innerHTML = `
      <td>
        <input type="checkbox" data-idx="${idx}" ${isChecked} ${isDisabled} onchange="toggleSheetRowSelection(${idx}, this.checked)">
      </td>
      <td><strong>${escapeHtml(r.nom_detecte)}</strong></td>
      <td>
        ${r.is_matched ? `<span style="color:#10B981;font-weight:600">${escapeHtml(r.nom_complet_db)}</span>` : `<span style="color:#EF4444">Non trouvé</span>`}
        ${r.deja_present ? `<span style="font-size:10px;color:#6B7280;display:block">(Déjà présent)</span>` : ""}
      </td>
      <td>${r.a_signe ? `<span style="color:#10B981;font-weight:700">✓ Oui</span>` : `<span style="color:#9CA3AF">Non</span>`}</td>
      <td><span class="score-badge ${scoreClass}">${r.similarity_score}%</span></td>
    `;
    tbody.appendChild(tr);
  });

  results.style.display = "block";
  updateCommitButtonText();
}

function toggleSheetRowSelection(idx, checked) {
  if (currentSheetRows[idx]) {
    currentSheetRows[idx].selected_for_commit = checked;
    updateCommitButtonText();
  }
}

function updateCommitButtonText() {
  const selectedCount = currentSheetRows.filter(r => r.selected_for_commit && r.id_participant).length;
  document.getElementById("btn-commit-text").textContent = `Valider les ${selectedCount} présences`;
  document.getElementById("btn-commit-sheet").disabled = (selectedCount === 0);
}

async function commitSelectedSheetRows() {
  const ids = currentSheetRows
    .filter(r => r.selected_for_commit && r.id_participant)
    .map(r => r.id_participant);

  if (ids.length === 0) {
    alert("Aucun participant sélectionné");
    return;
  }

  try {
    const resp = await fetch(`${API_BASE}/vision/sheet-commit`, {
      method: "POST",
      headers: getAuthHeaders(),
      body: JSON.stringify({
        id_formation: currentFormationId,
        participant_ids: ids
      })
    });

    const data = await resp.json();
    alert(`Succès : ${data.message}`);
    navTo("screen-dashboard");
    refreshDashboard();
  } catch (err) {
    alert("Erreur lors de la validation : " + err.message);
  }
}

// ==============================================================================
// PARTICIPANTS LIST & MANUAL TOGGLES
// ==============================================================================
async function loadParticipantsList() {
  try {
    const resp = await fetch(`${API_BASE}/pointages/list?id_formation=${currentFormationId}`, {
      headers: getAuthHeaders()
    });

    if (resp.ok) {
      currentPointages = await resp.json();
      renderParticipants(currentPointages);
      updateCounts(currentPointages);
    }
  } catch (err) {
    console.error("Error loading participants list", err);
  }
}

function updateCounts(list) {
  document.getElementById("count-all").textContent = list.length;
  document.getElementById("count-cci").textContent = list.filter(p => p.entree_cci).length;
  document.getElementById("count-session").textContent = list.filter(p => p.session).length;
  document.getElementById("count-resto").textContent = list.filter(p => p.resto).length;
}

function filterPointages(filter, el) {
  document.querySelectorAll(".filters-pills-row .filter-pill").forEach(p => p.classList.remove("active"));
  el.classList.add("active");

  if (filter === "all") {
    renderParticipants(currentPointages);
  } else if (filter === "cci") {
    renderParticipants(currentPointages.filter(p => p.entree_cci));
  } else if (filter === "session") {
    renderParticipants(currentPointages.filter(p => p.session));
  } else if (filter === "resto") {
    renderParticipants(currentPointages.filter(p => p.resto));
  }
}

async function handleParticipantSearch(e) {
  const query = e.target.value.trim();
  if (query.length === 0) {
    renderParticipants(currentPointages);
    return;
  }

  try {
    const resp = await fetch(`${API_BASE}/participants/search?q=${encodeURIComponent(query)}&id_formation=${currentFormationId}`, {
      headers: getAuthHeaders()
    });
    if (resp.ok) {
      const searchResults = await resp.json();
      const matchedIds = new Set(searchResults.map(r => r.id_participant));
      const filtered = currentPointages.filter(p => matchedIds.has(p.id_participant));
      renderParticipants(filtered);
    }
  } catch (err) {
    console.error("Search error", err);
  }
}

function renderParticipants(list) {
  const container = document.getElementById("participants-list-container");
  container.innerHTML = "";

  if (list.length === 0) {
    container.innerHTML = `<div style="text-align:center;padding:30px;color:#9CA3AF">Aucun participant trouvé</div>`;
    return;
  }

  list.forEach(p => {
    const card = document.createElement("div");
    card.className = "participant-item-card";
    card.innerHTML = `
      <div class="part-header">
        <div>
          <div class="part-name">${escapeHtml(p.nom_participant)}</div>
          <div class="part-ent">${escapeHtml(p.nom_entreprise || "Non affilié")}</div>
        </div>
        <span class="part-mat">${escapeHtml(p.matricule || "N/A")}</span>
      </div>
      <div class="part-toggles">
        <button class="toggle-chip ${p.entree_cci ? 'active-cci' : ''}" onclick="togglePresence(${p.id_participant}, 'ENTREE_CCI')">
          Entrée CCI ${p.entree_cci ? '✓' : ''}
        </button>
        <button class="toggle-chip ${p.session ? 'active-session' : ''}" onclick="togglePresence(${p.id_participant}, 'SESSION_SALLE')">
          Salle ${p.session ? `(${p.nb_presences_salle})` : ''}
        </button>
        <button class="toggle-chip ${p.resto ? 'active-resto' : ''}" onclick="togglePresence(${p.id_participant}, 'RESTAURATION')">
          Resto ${p.resto ? `(${p.nb_passages_resto})` : ''}
        </button>
      </div>
    `;
    container.appendChild(card);
  });
}

async function togglePresence(id_participant, scan_type) {
  try {
    const resp = await fetch(`${API_BASE}/pointages/manual-toggle`, {
      method: "POST",
      headers: getAuthHeaders(),
      body: JSON.stringify({
        id_participant,
        id_formation: currentFormationId,
        scan_type
      })
    });
    if (resp.ok) {
      await loadParticipantsList();
      refreshDashboard();
    }
  } catch (err) {
    alert("Erreur lors du changement de présence : " + err.message);
  }
}

// Inscription Sur Place Modal
function openSurPlaceModal() {
  document.getElementById("modal-surplace").style.display = "flex";
}

function closeSurPlaceModal() {
  document.getElementById("modal-surplace").style.display = "none";
}

async function handleSurPlaceSubmit(e) {
  e.preventDefault();
  const nom_complet = document.getElementById("sp-nom").value.trim();
  const email = document.getElementById("sp-email").value.trim();
  const nom_entreprise = document.getElementById("sp-entreprise").value.trim();
  const matricule = document.getElementById("sp-matricule").value.trim();

  try {
    const resp = await fetch(`${API_BASE}/participants/sur-place`, {
      method: "POST",
      headers: getAuthHeaders(),
      body: JSON.stringify({
        id_formation: currentFormationId,
        nom_complet,
        email: email || null,
        nom_entreprise: nom_entreprise || null,
        matricule: matricule || null
      })
    });

    const data = await resp.json();
    if (!resp.ok) {
      alert("Erreur : " + (data.detail || "Impossible d'inscrire le participant"));
      return;
    }

    closeSurPlaceModal();
    document.getElementById("form-surplace").reset();
    showScanModal(data);
    await loadParticipantsList();
    refreshDashboard();
  } catch (err) {
    alert("Erreur réseau : " + err.message);
  }
}

// Floating quick role switcher menu
function toggleRoleSwitcher() {
  const roles = [
    { u: "securite", r: "SECURITE", label: "🛡️ Sécurité (Entrée CCI)" },
    { u: "formateur", r: "FORMATEUR", label: "👨‍🏫 Formateur (Salle)" },
    { u: "restau", r: "RESTAU", label: "🍽️ Restauration" }
  ];

  const nextIndex = (roles.findIndex(r => r.r === currentAuth.role) + 1) % roles.length;
  const target = roles[nextIndex];
  
  if (confirm(`Passer au rôle : ${target.label} ?`)) {
    setQuickLogin(target.u, "um6p2026!");
    document.getElementById("btn-submit-login").click();
  }
}

function escapeHtml(str) {
  if (!str) return "";
  return str.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
}
function toggleRoleModal() {
  const modal = document.getElementById('modal-role-select');
  if (!modal) return;
  modal.style.display = modal.style.display === 'none' ? 'flex' : 'none';
}
window.toggleRoleModal = toggleRoleModal;
