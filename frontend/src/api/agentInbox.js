/**
 * Adapter for the Agents IA page.
 *
 * The real agents WILL exchange messages through a database table, not with
 * React directly. Until that table/API is developed, `local` mode provides
 * a clearly identified browser-only visual preview; it never sends e-mails
 * and it never claims an operation has been executed.
 *
 * Later, set VITE_AGENT_INBOX_SOURCE=api and implement the matching Django
 * endpoints once the user requests the table. No schema is defined here.
 */
import {api} from './client'

export const AGENT_INBOX_SOURCE = import.meta.env.VITE_AGENT_INBOX_SOURCE === 'api' ? 'api' : 'local'
export const isAgentInboxPreview = AGENT_INBOX_SOURCE === 'local'
const STORE_KEY = 'um6p.agent_inbox.preview.v2'
const stamp = '2026-12-09'
const event = (id,detail) => ({id, actor:'agent', action:'reception', detail, created_at:`${stamp}T09:00:00`})
const sample = [
  {
    id:1,external_id:'preview-mail-1',agent:'lecture',agent_label:'Agent IA de lecture',sender:'amine.elfassi@example.test',
    subject:'Invitation non reçue',category:'reclamation',category_label:'Réclamation',status:'nouveau',
    body:'Bonjour, je suis inscrit à la formation Analyse de données avec Python mais je ne retrouve pas mon invitation. Pourriez-vous vérifier ?',
    analysis:"Le participant est identifié dans la liste des inscriptions. Le statut de l'invitation reste à contrôler auprès du service d'envoi.",
    proposed_action:"Vérifier le statut d'envoi puis, si l'inscription est valide et l'invitation non reçue, demander son renvoi.",
    action_code:'renvoyer_invitation',context:{},created_at:`${stamp}T09:37:00`,events:[event(1,'Réclamation transmise à la boîte de supervision.')],
  },
  {
    id:2,external_id:'preview-mail-2',agent:'lecture',agent_label:'Agent IA de lecture',sender:'nora.cherif@example.test',
    subject:'Import des participants',category:'planification',category_label:'Planification',status:'nouveau',
    body:"Bonjour, vous trouverez en pièce jointe la liste des personnes à inscrire à la prochaine formation.",
    analysis:'Deux lignes du fichier semblent correspondre à un participant déjà présent ; une validation est requise pour éviter les doublons.',
    proposed_action:'Soumettre les deux rapprochements à validation, puis traiter uniquement les inscriptions confirmées.',
    action_code:'verifier_inscription',context:{},created_at:`${stamp}T08:56:00`,events:[event(2,'Contrôle préliminaire du fichier Excel.')],
  },
  {
    id:3,external_id:'preview-mail-3',agent:'lecture',agent_label:'Agent IA de lecture',sender:'rida.elayachi@example.test',
    subject:'Demande de salle en conflit',category:'planification',category_label:'Planification',status:'nouveau',
    body:'Nous souhaitons programmer deux formations dans la même salle et sur le même créneau.',
    analysis:'Le créneau demandé entre en conflit avec une session déjà planifiée.',
    proposed_action:'Refuser le chevauchement et proposer à l’administrateur un autre créneau ou une autre salle disponible.',
    action_code:'examiner_conflit',context:{},created_at:`${stamp}T08:21:00`,events:[event(3,'Conflit de réservation détecté.')],
  },
  {
    id:4,external_id:'preview-vision-1',agent:'vision',agent_label:'Agent IA Vision',sender:'Fiche de présence numérisée',
    subject:'Correspondance d’identité ambiguë',category:'identite',category_label:'Identité',status:'nouveau',
    body:'Deux profils correspondent au nom extrait de la fiche de présence. Une confirmation est nécessaire.',
    analysis:'Le nom lu est « Salma Benani ». Deux participants ont des graphies proches et aucun rapprochement ne peut être effectué avec certitude.',
    proposed_action:'Vérifier le matricule et l’entreprise, puis confirmer le profil correspondant à la signature.',
    action_code:'confirmer_identite',context:{detected_name:'Salma Benani',candidates:[
      {id_participant:101,nom_complet:'Salma Bennani',matricule:'TEST-101',entreprise:'OCP',score:.91},
      {id_participant:102,nom_complet:'Salma Benani',matricule:'TEST-102',entreprise:'UM6P',score:.88},
    ]},created_at:`${stamp}T07:52:00`,events:[event(4,'Correspondances possibles extraites de la fiche.')],
  },
  {
    id:5,external_id:'preview-check-1',agent:'service',agent_label:'Service des pointages',sender:'Contrôle des présences',
    subject:'Pointage CCI manquant',category:'pointage',category_label:'Pointage',status:'nouveau',
    body:'Un participant a été détecté au restaurant mais aucun pointage d’entrée CCI n’est enregistré.',
    analysis:'Une incohérence existe entre le pointage du restaurant et celui de l’entrée.',
    proposed_action:'Faire vérifier le badge et le pointage CCI avant toute correction des présences.',
    action_code:'verifier_pointage',context:{},created_at:`${stamp}T07:31:00`,events:[event(5,'Incohérence remontée par le service de pointage.')],
  },
]
const clone = value => JSON.parse(JSON.stringify(value))
function read() {
  try {const raw=localStorage.getItem(STORE_KEY);return raw?JSON.parse(raw):clone(sample)}
  catch {return clone(sample)}
}
function write(value) { localStorage.setItem(STORE_KEY,JSON.stringify(value)) }
const wait = async value => value
function ensure(current,condition,message) {
  if(!current)throw new Error('Message introuvable.')
  if(!condition)throw new Error(message)
}
const ACTIVE = ['nouveau','en_cours','reporte','erreur']
function applyLocal(id,operation,payload={}) {
  const list=read(),index=list.findIndex(m=>String(m.id)===String(id))
  const m=list[index]
  ensure(m,true)
  const at = new Date().toISOString()
  let action=operation
  let detail=''
  if (operation==='start') {
    ensure(m,['nouveau','reporte','erreur'].includes(m.status),'Le message ne peut pas être pris en charge.')
    m.status='en_cours';detail='L’administrateur prend le message en charge.'
  } else if (operation==='decision') {
    const {decision,instruction='',selected_identity_id=null}=payload
    ensure(m,ACTIVE.includes(m.status),'La décision pour ce message est déjà prise.')
    ensure(m,['approuver','modifier','refuser','reporter'].includes(decision),'Décision invalide.')
    ensure(m,decision!=='modifier'||Boolean(instruction.trim()),'Précisez une instruction.')
    if(m.action_code==='confirmer_identite'&&['approuver','modifier'].includes(decision)) {
      const candidates=m.context?.candidates||[]
      ensure(m,candidates.some(c=>String(c.id_participant)===String(selected_identity_id)),'Sélectionnez une identité proposée.')
      m.selected_identity_id=Number(selected_identity_id)
    }
    m.decision=decision
    m.admin_instruction=decision==='approuver'?m.proposed_action:instruction
    m.decided_at=at
    m.status=decision==='refuser'?'refuse':decision==='reporter'?'reporte':'en_attente_execution'
    detail=decision==='reporter'?'Examen reporté.':decision==='refuser'?'Proposition refusée.':'Instruction enregistrée localement, sans transmission à un agent.'
  } else if(operation==='archive') {
    ensure(m,m.status!=='archive'&&!['en_attente_execution','en_cours_execution'].includes(m.status),'Ce message ne peut pas être archivé pour le moment.')
    m.previous_status=m.status;m.status='archive';detail='Message archivé.'
  } else if (operation==='restore') {
    ensure(m,m.status==='archive','Le message n’est pas archivé.')
    m.status=m.previous_status||'nouveau';m.previous_status='';detail='Message restauré.'
  } else throw new Error('Action inconnue.')
  m.updated_at=at
  m.events=[...(m.events||[]),{id:Date.now(),actor:'admin (prévisualisation)',action,detail,created_at:at}]
  list[index]=m;write(list)
  return clone(m)
}

/** Common interface for React, regardless of future storage implementation. */
export const agentInbox = {
  async visionParticipants(query) {
    if(isAgentInboxPreview)return []
    const {data}=await api.get('agent-inbox/vision/participants/', {params:{q:query}})
    return Array.isArray(data)?data:[]
  },
  async formations() {
    if(isAgentInboxPreview)return []
    const {data}=await api.get('agent-inbox/formations/')
    return Array.isArray(data)?data:[]
  },
  async messages() {
    if(isAgentInboxPreview)return wait(read())
    const {data}=await api.get('agent-inbox/messages/')
    return Array.isArray(data)?data:data.results||[]
  },
  async health() {
    if(isAgentInboxPreview){const list=read();return wait({lecture:{connected:false},vision:{connected:false},pending_messages:list.filter(m=>ACTIVE.includes(m.status)).length,pending_jobs:list.filter(m=>m.status==='en_attente_execution').length})}
    const {data}=await api.get('agent-inbox/health/');return data
  },
  async action(id,operation,payload={}) {
    if(isAgentInboxPreview)return wait(applyLocal(id,operation,payload))
    const {data}=await api.post(`agent-inbox/messages/${id}/${operation}/`,payload)
    return data
  },
}
