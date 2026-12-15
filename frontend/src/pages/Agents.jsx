import {useCallback, useEffect, useMemo, useState} from 'react'
import {errorMessage} from '../api/client'
import {agentInbox,isAgentInboxPreview} from '../api/agentInbox'
import {Dialog,Pagination,usePagination} from '../components/Catalogue'
import {
  Mail, ScanLine, ArrowRight, Search, Archive, ArchiveRestore,
  AlertTriangle, CheckCircle2, Clock3, Send, RefreshCw,
  ShieldCheck, Inbox, Sparkles,
} from 'lucide-react'
import './agents.css'

const ACTIVE = ['nouveau', 'en_cours', 'reporte', 'erreur']
const STATUS_NAMES = {
  nouveau: 'Nouveau', en_cours: 'En cours', en_attente_execution: "À exécuter",
  en_cours_execution: "Exécution en cours", resolu: 'Résolu', refuse: 'Refusé',
  reporte: 'Reporté', erreur: 'Échec', archive: 'Archivé',
}
const CATEGORIES = {reclamation: 'Réclamation', planification: 'Planification', identite: 'Identité', pointage: 'Pointage', autre: 'Autre'}
const fmtDate = value => value ? new Date(value).toLocaleString('fr-FR', {dateStyle:'short', timeStyle:'short'}) : '—'
const shortDate = value => value ? new Date(value).toLocaleDateString('fr-FR', {day:'2-digit', month:'short', year:'numeric'}) : '—'

function StatusPill({status}) {
  return <span className={`ai-pill ai-pill-${status||'nouveau'}`}>{STATUS_NAMES[status]||status}</span>
}
function SectionTitle({index,children}) {
  return <h3 className="ai-section-title"><span>{index}</span>{children}</h3>
}
function AgentHealth({value}) {
  return <span className={`ai-health ${value?.connected?'is-connected':''}`}>
    <span aria-hidden="true" className="ai-health-dot"/>{value?.connected?'Connecté':'Connexion non confirmée'}
  </span>
}
function AgentCard({kind,connected,children,summary}) {
  const Vision = kind==='vision'
  const Icon = Vision ? ScanLine : Mail
  return <article className="card ai-agent-card">
    <div className="ai-card-leading"><span className="ai-agent-icon"><Icon size={24}/></span><div>
      <AgentHealth value={connected}/>
      <h2>Agent IA {Vision?'Vision':'de lecture'}</h2>
      <p>{Vision?'Lit les badges et les feuilles de présence, rapproche les identités.':'Analyse les e-mails, les fichiers Excel et les réclamations.'}</p>
    </div></div>
    <div className="ai-agent-card-body">{children}</div>
    <div className="ai-card-footer">{summary}</div>
  </article>
}
function CandidateList({message,selection,onChange,namePrefix,extraCandidates=[]}) {
  const suggested = Array.isArray(message?.context?.candidates) ? message.context.candidates : []
  const candidates = [...suggested, ...extraCandidates.filter(p=>!suggested.some(c=>c.id_participant===p.id_participant))]
  if (!candidates.length) return <p className="ai-support-note">Aucun candidat fourni par l’agent. Une clarification est nécessaire.</p>
  return <div className="ai-candidates" role="radiogroup" aria-label="Identités proposées">
    {candidates.map((c,i) => <label key={c.id_participant??i} className={`ai-candidate ${String(selection)===String(c.id_participant)?'selected':''}`}>
      <input type="radio" name={namePrefix} value={c.id_participant} checked={String(selection)===String(c.id_participant)} onChange={()=>onChange(String(c.id_participant))}/>
      <span><strong>{c.nom_complet||`Participant ${c.id_participant}`}</strong><small>{[c.matricule,c.entreprise].filter(Boolean).join(' · ')}</small></span>
      {typeof c.score==='number'&&<span className="ai-score">{Math.round(c.score*100)} %</span>}
    </label>)}
  </div>
}

export default function Agents() {
  const [messages,setMessages] = useState([])
  const [health,setHealth] = useState(null)
  const [loading,setLoading] = useState(true)
  const [error,setError] = useState('')
  const [query,setQuery] = useState('')
  const [statusFilter,setStatusFilter] = useState('tous')
  const [archived,setArchived] = useState(false)
  const [opened,setOpened] = useState(null)
  const [decision,setDecision] = useState('approuver')
  const [instruction,setInstruction] = useState('')
  const [identity,setIdentity] = useState('')
  const [formations,setFormations] = useState([])
  const [formationId,setFormationId] = useState('')
  const [visionIdentity,setVisionIdentity] = useState('')
  const [visionQuery,setVisionQuery] = useState('')
  const [visionMatches,setVisionMatches] = useState([])
  const [visionSearchError,setVisionSearchError] = useState('')
  const [busy,setBusy] = useState(false)
  const [formError,setFormError] = useState('')
  const [flash,setFlash] = useState('')

  const reload=useCallback(async({silent=false}={})=>{
    if(!silent)setLoading(true)
    try {
      const [messageList,healthResponse]=await Promise.all([agentInbox.messages(),agentInbox.health()])
      setMessages(messageList)
      setHealth(healthResponse)
      setError('')
    } catch (err) {
      if(!silent)setError(errorMessage(err))
    } finally {if(!silent)setLoading(false)}
  },[])

  useEffect(()=>{
    reload()
    if(isAgentInboxPreview)return undefined
    const timer=window.setInterval(()=>reload({silent:true}),30000)
    return ()=>window.clearInterval(timer)
  },[reload])
  const unread=messages.filter(m=>ACTIVE.includes(m.status)).length
  const lecture=messages.filter(m=>m.agent==='lecture')
  const vision=messages.filter(m=>m.agent==='vision')
  const ambiguous=vision.find(m=>m.category==='identite'&&ACTIVE.includes(m.status)&&m.action_code==='confirmer_identite'&&Array.isArray(m.context?.candidates))
  const filtered=useMemo(()=>messages.filter(m=>{
    if(archived !== (m.status==='archive'))return false
    if(!archived&&statusFilter!=='tous'&&m.status!==statusFilter)return false
    const q=query.toLocaleLowerCase('fr').trim()
    return !q||[m.sender,m.subject,m.category_label,m.body,m.agent_label].join(' ').toLocaleLowerCase('fr').includes(q)
  }),[messages,archived,statusFilter,query])

  const inboxPages=usePagination(filtered,{resetKey:query+'|'+statusFilter+'|'+archived})

  const current=messages.find(m=>m.id===opened) || null
  const actionable=Boolean(current && ACTIVE.includes(current.status))
  const needsIdentity=current?.action_code==='confirmer_identite'||(current?.agent==='vision'&&current?.category==='identite')
  const isVisionReview=current?.agent==='vision'&&current?.category==='identite'
  const needsExcelImport=current?.action_code==='preparer_invitations_excel'
  const canSend=actionable&&!busy&&(
    decision==='reporter'||decision==='refuser'||(decision==='ignorer'&&isVisionReview)||
    ((decision==='approuver'||(decision==='modifier'&&instruction.trim().length>0))&&(!needsIdentity||Boolean(identity))&&(!needsExcelImport||Boolean(formationId)))
  )

  function openMessage(message) {
    setOpened(message.id);setFormError('');setDecision('approuver');setInstruction('');setIdentity('');setFormationId('')
    setVisionQuery('');setVisionMatches([]);setVisionSearchError('')
    if(message.action_code==='preparer_invitations_excel' && !isAgentInboxPreview){
      agentInbox.formations().then(setFormations).catch(()=>setFormError('Impossible de charger les formations.'))
    }
  }
  function localUpdate(next) {
    setMessages(prev=>prev.map(m=>m.id===next.id?next:m))
    agentInbox.health().then(setHealth).catch(()=>{})
    window.dispatchEvent(new Event('um6p-agent-update'))
  }
  async function postAction(id,route,data={},success='Modification enregistrée.') {
    setBusy(true);setFormError('')
    try {
      const next=await agentInbox.action(id,route,data)
      localUpdate(next)
      setFlash(success)
      return next
    } catch(err){setFormError(err.response?.data?.detail||(isAgentInboxPreview?err.message:errorMessage(err)));return null}
    finally {setBusy(false)}
  }
  useEffect(()=>{
    if(!opened||!isVisionReview||isAgentInboxPreview||visionQuery.trim().length<2){
      setVisionMatches([]);setVisionSearchError('');return undefined
    }
    let active=true
    const timer=window.setTimeout(()=>{
      agentInbox.visionParticipants(visionQuery.trim()).then(rows=>{if(active)setVisionMatches(rows)})
        .catch(err=>{if(active)setVisionSearchError(errorMessage(err))})
    },250)
    return ()=>{active=false;window.clearTimeout(timer)}
  },[opened,isVisionReview,visionQuery])

  async function submitDecision(event) {
    event.preventDefault()
    if(!current||!canSend)return
    const payload={decision,instruction:instruction.trim()}
    if(needsIdentity&&['approuver','modifier'].includes(decision))payload.selected_identity_id=Number(identity)
    if(needsExcelImport&&['approuver','modifier'].includes(decision))payload.id_formation=Number(formationId)
    const next=await postAction(current.id,'decision',payload,
      decision==='ignorer'?'Ligne OCR ignorée (aucun pointage).':decision==='refuser'?'Proposition refusée.':decision==='reporter'?'Message reporté.':isAgentInboxPreview?'Décision conservée localement, sans transmission à un agent.':'Décision enregistrée dans la boîte des agents.')
    if(next)setOpened(null)
  }
  async function confirmVision() {
    if(!ambiguous || !visionIdentity)return
    const next=await postAction(ambiguous.id,'decision',{decision:'approuver',selected_identity_id:Number(visionIdentity)},
      isAgentInboxPreview?'Sélection conservée localement.':'Décision enregistrée pour prise en charge par l’agent Vision.')
    if(next)setVisionIdentity('')
  }
  async function stateAction(m,route,success) {
    const next=await postAction(m.id,route,{},success)
    if(next&&opened===m.id&&route!=='start')setOpened(null)
  }

  return <div className="ai-page">
    <header className="heading ai-heading"><div><h1>Centre de supervision IA</h1></div>
      <button className="btn" onClick={()=>reload()} disabled={loading}><RefreshCw size={16}/> Actualiser</button>
    </header>

    {error&&<div className="ai-error" role="alert"><AlertTriangle size={18}/><div><b>Impossible de charger la supervision.</b><p>{error} Vérifie que le service de messagerie est accessible.</p></div><button className="btn small" onClick={()=>reload()}>Réessayer</button></div>}
    {flash&&<div className="ai-flash" role="status"><CheckCircle2 size={17}/>{flash}<button onClick={()=>setFlash('')} aria-label="Fermer la notification">×</button></div>}

    <section className="ai-agent-grid" aria-label="Agents IA">
      <AgentCard kind="lecture" connected={health?.lecture} summary={<>
        <span><b>{lecture.length}</b> messages reçus</span><span><b>{lecture.filter(m=>ACTIVE.includes(m.status)).length}</b> à examiner</span>
      </>}>
        <div className="ai-feature"><span className="ai-feature-icon"><Inbox size={19}/></span><div><strong>Boîte de réception</strong><p>Réclamations, imports et demandes de planification.</p></div></div>
        <button className="ai-text-link" onClick={()=>document.getElementById('ai-inbox')?.scrollIntoView({behavior:'smooth'})}>Voir les messages <ArrowRight size={16}/></button>
      </AgentCard>
      <AgentCard kind="vision" connected={health?.vision} summary={<>
        <span><b>{vision.length}</b> analyses reçues</span><span><b>{vision.filter(m=>m.category==='identite'&&ACTIVE.includes(m.status)).length}</b> ambiguïtés à vérifier</span>
      </>}>
        {ambiguous?<div className="ai-vision-case">
          <div className="ai-vision-case-title"><AlertTriangle size={16}/><strong>Confirmation d’identité requise</strong></div>
          <p><b>Nom lu sur la fiche :</b> {ambiguous.context?.detected_name||ambiguous.subject}</p>
          <CandidateList message={ambiguous} selection={visionIdentity} onChange={setVisionIdentity} namePrefix="vision-card-identity"/>
          <div className="ai-row-buttons"><button type="button" className="btn primary" disabled={!visionIdentity||busy} onClick={confirmVision}>Confirmer l’identité</button>
            <button type="button" className="btn" onClick={()=>openMessage(ambiguous)}>Examiner le cas</button></div>
        </div>:<div className="ai-vision-empty"><ShieldCheck size={22}/><p>Aucune identité ambiguë à confirmer actuellement.</p></div>}
      </AgentCard>
    </section>

    <section className="ai-inbox" id="ai-inbox" aria-label="Boîte de réception">
      <div className="ai-inbox-heading"><div><h2>Boîte de réception</h2><p>Messages des agents et demandes nécessitant votre décision.</p></div>
        <div className="ai-filter-controls">
          <label className="ai-search"><Search size={16}/><input value={query} onChange={e=>setQuery(e.target.value)} placeholder="Rechercher un message…" aria-label="Rechercher un message"/></label>
          {!archived&&<select className="control" value={statusFilter} onChange={e=>setStatusFilter(e.target.value)} aria-label="Filtrer par statut"><option value="tous">Tous les statuts</option>{Object.entries(STATUS_NAMES).filter(([s])=>s!=='archive').map(([key,label])=><option key={key} value={key}>{label}</option>)}</select>}
          <button className={`btn ${archived?'ai-active-filter':''}`} onClick={()=>{setArchived(v=>!v);setStatusFilter('tous')}}>{archived?<ArchiveRestore size={15}/>:<Archive size={15}/>} {archived?'Revenir aux messages':'Voir les archives'}</button>
        </div>
      </div>
      <div className="card ai-inbox-card"><div className="ai-scroll"><table className="ai-table"><thead><tr><th>Expéditeur</th><th>Objet</th><th>Type</th><th>Statut</th><th>Actions</th></tr></thead><tbody>
        {inboxPages.items.map(m=><tr key={m.id}>
          <td><strong>{m.sender||m.agent_label}</strong><small>{fmtDate(m.created_at)} · {m.agent_label}</small></td>
          <td><strong>{m.subject}</strong><small>{m.analysis?.slice(0,95)}{m.analysis?.length>95?'…':''}</small></td>
          <td>{CATEGORIES[m.category]||m.category_label}</td>
          <td><StatusPill status={m.status}/></td>
          <td><div className="ai-table-actions"><button className="btn small primary" onClick={()=>openMessage(m)}>Ouvrir</button>
            <button className="btn small" disabled={busy||['en_attente_execution','en_cours_execution'].includes(m.status)} onClick={()=>stateAction(m,m.status==='archive'?'restore':'archive',m.status==='archive'?'Message restauré.':'Message archivé.')}>{m.status==='archive'?'Restaurer':'Archiver'}</button></div></td>
        </tr>)}
        {!filtered.length&&<tr><td colSpan={5} className="ai-empty-table">{loading?'Chargement des messages…':error?'Messages indisponibles.':archived?'Aucune archive.':'Aucun message pour ce filtre.'}</td></tr>}
      </tbody></table></div><div className="ai-table-foot">{filtered.length} message(s) affiché(s) · {unread} à examiner{health?.pending_jobs?` · ${health.pending_jobs} action(s) en attente d’exécution`:''}</div></div>
    </section>


    {current&&<Dialog title="Traitement d’un message IA" onClose={()=>!busy&&setOpened(null)}>
      <div className="ai-case-detail">
        <div className="ai-case-top"><div><h2>{current.subject}</h2><p>{current.agent_label} · {current.sender||'Source interne'} · {shortDate(current.created_at)}</p></div><StatusPill status={current.status}/></div>
        <div className="ai-case-sections">
          <section><SectionTitle index="1">Message reçu</SectionTitle><div className="ai-case-block">{current.body}</div></section>
          {Array.isArray(current.context?.documents_excel)&&current.context.documents_excel.length>0&&<section className="ai-documents-section">
            <h3 className="ai-documents-title">Fichiers Excel reçus — analyse sans import</h3>
            {current.context.documents_excel.map((doc,i)=><div className="ai-document-card" key={`${doc.fichier}-${i}`}>
              <strong>{doc.fichier}</strong>
              <p>{doc.lignes_examinees||0} ligne(s) examinée(s) · {doc.statut==='pret_pour_verification'?'Structure lisible, à vérifier':'Vérification requise'}</p>
              {Array.isArray(doc.colonnes_reconnues)&&<p>Colonnes reconnues : {doc.colonnes_reconnues.join(', ')||'aucune'}</p>}
              {Array.isArray(doc.erreurs)&&doc.erreurs.length>0&&<ul>{doc.erreurs.map((warning,j)=><li key={j}>{warning}</li>)}</ul>}
              {Array.isArray(doc.apercu)&&doc.apercu.length>0&&<details><summary>Aperçu des premières lignes ({doc.apercu.length})</summary>
                <div className="ai-document-table-wrap"><table className="ai-document-table"><thead><tr>{Object.keys(doc.apercu[0]).map(k=><th key={k}>{k}</th>)}</tr></thead>
                  <tbody>{doc.apercu.map((row,j)=><tr key={j}>{Object.keys(doc.apercu[0]).map(k=><td key={k}>{row[k]||'—'}</td>)}</tr>)}</tbody></table></div>
              </details>}
              <small>Lecture seule à cette étape. L’approbation ne constitue pas une preuve d’envoi.</small>
            </div>)}
          </section>}
          <section><SectionTitle index="2">Analyse de l’agent IA</SectionTitle><p className="ai-analysis">{current.analysis||'L’agent n’a pas fourni d’analyse.'}</p></section>
          <section><SectionTitle index="3">Action proposée par l’agent IA</SectionTitle><div className="ai-proposal"><div className="ai-proposal-head"><Sparkles size={18}/><strong>Proposition de l’agent</strong></div><p>{current.proposed_action}</p>
            {needsIdentity&&<><p className="ai-secondary-label">Identité à confirmer</p>
              {isVisionReview&&<label className="ai-instruction-label">Rechercher dans tous les participants
                <input className="control" value={visionQuery} onChange={e=>setVisionQuery(e.target.value)} placeholder="Nom ou matricule (2 caractères min.)"/>
                {visionSearchError&&<small role="alert">{visionSearchError}</small>}
              </label>}
              <CandidateList message={current} selection={identity} onChange={setIdentity} namePrefix="message-candidates" extraCandidates={visionMatches}/>
              <small>La correspondance OCR est indicative : vérifiez le nom sur la fiche avant de confirmer.</small>
            </>}
          </div></section>
          <section><SectionTitle index="4">Décision de l’administrateur</SectionTitle>
            {actionable?<form id="ai-decision-form" onSubmit={submitDecision}>
              <div className="ai-decisions" role="radiogroup" aria-label="Décision de l’administrateur">
                {[['approuver','Approuver l’action proposée'],['modifier','Modifier l’instruction'],['refuser','Refuser la proposition'],...(isVisionReview?[['ignorer','Ignorer cette fausse ligne OCR']]:[])].map(([value,label])=><label key={value} className={`ai-decision-option ${decision===value?'selected':''}`}><input type="radio" name="ai-decision" checked={decision===value} onChange={()=>{setDecision(value);if(value==='modifier'&&!instruction)setInstruction(current.proposed_action)}}/>{label}</label>)}
              </div>
              {current.action_code==='verifier_document' && Array.isArray(current.context?.documents_excel) && current.context.documents_excel.length>0 && <p className="ai-form-error">
                Ce fichier ne peut pas être importé automatiquement (anomalies ou ancien message). Renvoyez un nouvel e-mail avec un Excel corrigé pour activer la validation des inscriptions.
              </p>}
              {needsExcelImport && ['approuver','modifier'].includes(decision) && <label className="ai-instruction-label">
                Formation destinataire des inscriptions (validation obligatoire) *
                <select className="control" value={formationId} onChange={e=>setFormationId(e.target.value)} required>
                  <option value="">Sélectionner une formation existante</option>
                  {formations.map(f=><option key={f.id_formation} value={f.id_formation}>{f.nom_formation} (n° {f.id_formation})</option>)}
                </select>
                <small>Les dates et créneaux de chaque ligne doivent correspondre aux sessions de cette formation. L'approbation met le travail en attente ; l'envoi exige un service d'exécution distinct.</small>
              </label>}
              {['modifier','refuser'].includes(decision)&&<label className="ai-instruction-label">{decision==='modifier'?'Nouvelle instruction pour l’agent *':'Motif du refus (facultatif)'}
                <textarea className="control" value={instruction} onChange={e=>setInstruction(e.target.value)} rows={3} maxLength={4000} placeholder={decision==='modifier'?'Décris précisément l’action souhaitée…':'Motif du refus…'}/>
              </label>}
              {formError&&<p className="ai-form-error" role="alert">{formError}</p>}
              <div className="ai-footer-actions"><button type="button" className="btn" disabled={busy} onClick={()=>setOpened(null)}>Fermer</button>
                <button type="button" className="btn" disabled={busy} onClick={()=>{setDecision('reporter');postAction(current.id,'decision',{decision:'reporter'},'Message reporté.').then(next=>{if(next)setOpened(null)})}}><Clock3 size={15}/> Reporter</button>
                <button className="btn primary" disabled={!canSend} type="submit"><Send size={15}/>{busy?'Enregistrement…':decision==='ignorer'?'Ignorer cette ligne':decision==='refuser'?'Confirmer le refus':isAgentInboxPreview?'Enregistrer la décision':'Envoyer à l’agent'}</button>
              </div>
              <p className="ai-queue-explainer">{isAgentInboxPreview?'Décision conservée sur cet appareil, sans transmission à l’agent.':'La décision est enregistrée dans la boîte des agents. Le résultat sera affiché après confirmation de l’action réellement exécutée.'}</p>
            </form>:<div className="ai-decision-result"><StatusPill status={current.status}/>
                {current.admin_instruction&&<p><b>Instruction :</b> {current.admin_instruction}</p>}
                {current.result_summary&&<p><b>Résultat déclaré par l’agent :</b> {current.result_summary}</p>}
                {current.status==='en_attente_execution'&&<p>{isAgentInboxPreview?'Instruction conservée sur cet appareil, en attente de connexion.':'La décision attend sa prise en charge par l’agent.'}</p>}
                {current.status==='en_cours_execution'&&<p>L’agent a pris en charge l’action ; son résultat n’est pas encore disponible.</p>}
                {current.status==='archive'&&<button className="btn" disabled={busy} onClick={()=>stateAction(current,'restore','Message restauré.')}>Restaurer le message</button>}
              </div>}
          </section>
        </div>
        {current.events?.length>0&&<details className="ai-history"><summary>Historique des opérations ({current.events.length})</summary><ol>{current.events.map(e=><li key={e.id}><small>{fmtDate(e.created_at)}</small> · <b>{e.action.replaceAll('_',' ')}</b>{e.detail&&<p>{e.detail}</p>}</li>)}</ol></details>}
        {actionable&&current.status!=='en_cours'&&<button className="btn small" disabled={busy} onClick={()=>stateAction(current,'start','Message pris en charge.')}>Marquer en cours de traitement</button>}
      </div>
    </Dialog>}
  </div>
}
