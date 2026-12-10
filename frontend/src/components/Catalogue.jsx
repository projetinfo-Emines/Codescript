import {Children, useState} from 'react'
import {api,errorMessage} from '../api/client'
export function Head({title,children}){return <div className="heading"><div><h1 style={{marginBottom:0}}>{title}</h1></div><div className="buttons">{children}</div></div>}
export function Status({state}){return <div className="card pad" role="status">{state.error||'Chargement…'} {state.error&&<button className="btn" onClick={state.reload}>Réessayer</button>}</div>}
export function Search({value,onChange,placeholder}){return <input className="control" aria-label={placeholder} placeholder={placeholder} value={value} onChange={e=>onChange(e.target.value)}/>}
// Pagination locale sur les résultats déjà chargés par l’API Django.
// Les exports restent effectués sur la sélection complète, et non sur la page visible.
export function usePagination(items,{initialSize=10,resetKey=''}={}){
  const [pageSize,setSize]=useState(initialSize)
  const [navigation,setNavigation]=useState({key:resetKey,page:1})
  const total=items.length
  const totalPages=Math.max(1,Math.ceil(total/pageSize))
  const page=navigation.key===resetKey?Math.min(Math.max(navigation.page,1),totalPages):1
  const setPage=value=>setNavigation({key:resetKey,page:Math.min(Math.max(Number(value)||1,1),totalPages)})
  const setPageSize=value=>{const size=Number(value);if([10,20,50].includes(size)){setSize(size);setNavigation({key:resetKey,page:1})}}
  return {items:items.slice((page-1)*pageSize,page*pageSize),page,pageSize,total,totalPages,setPage,setPageSize}
}
export function Pagination({pagination}){
  const {page,pageSize,total,totalPages,setPage,setPageSize}=pagination
  if(total<=10)return null
  const start=(page-1)*pageSize+1,end=Math.min(page*pageSize,total)
  const from=Math.max(1,Math.min(page-2,totalPages-4)),to=Math.min(totalPages,from+4)
  const pages=Array.from({length:to-from+1},(_,i)=>from+i)
  return <nav className="um-pagination" aria-label="Pagination des résultats">
    <span className="um-pagination-summary">{start}–{end} sur {total} résultats</span>
    <label className="um-pagination-size">Afficher <select aria-label="Résultats par page" value={pageSize} onChange={e=>setPageSize(e.target.value)}><option value={10}>10</option><option value={20}>20</option><option value={50}>50</option></select> par page</label>
    <div className="um-pagination-controls">
      <button type="button" disabled={page===1} onClick={()=>setPage(1)} aria-label="Première page" title="Première page">«</button>
      <button type="button" disabled={page===1} onClick={()=>setPage(page-1)} aria-label="Page précédente" title="Page précédente">‹</button>
      {from>1&&<span aria-hidden="true">…</span>}
      {pages.map(number=><button type="button" key={number} className={page===number?'current':''} aria-label={`Page ${number}`} aria-current={page===number?'page':undefined} onClick={()=>setPage(number)}>{number}</button>)}
      {to<totalPages&&<span aria-hidden="true">…</span>}
      <button type="button" disabled={page===totalPages} onClick={()=>setPage(page+1)} aria-label="Page suivante" title="Page suivante">›</button>
      <button type="button" disabled={page===totalPages} onClick={()=>setPage(totalPages)} aria-label="Dernière page" title="Dernière page">»</button>
    </div>
  </nav>
}
export function Table({headers,children,empty,resetKey='',paginate=true}){
  const rows=Children.toArray(children)
  const pagination=usePagination(rows,{resetKey})
  return <div className="card um-data-table">
    <div className="um-table-scroll"><table><thead><tr>{headers.map(h=><th key={h}>{h}</th>)}</tr></thead><tbody>{empty||!rows.length?<tr><td colSpan={headers.length}>Aucun résultat.</td></tr>:paginate?pagination.items:children}</tbody></table></div>
    {paginate&&<Pagination pagination={pagination}/>}
  </div>
}
export function Actions({edit,remove}){return <div className="f-rowbuttons"><button className="btn small" onClick={edit}>Modifier</button><button className="btn small danger" onClick={remove}>Supprimer</button></div>}
export function Dialog({title,onClose,children}){return <div className="modal-wrap" style={{display:'flex'}}><section className="modal wide" role="dialog" aria-modal="true" aria-label={title}><div className="modal-header"><h2>{title}</h2><button className="btn small" onClick={onClose} aria-label="Fermer">×</button></div><div className="modal-body">{children}</div></section></div>}
export function Editor({endpoint,pk,record,fields,onClose,onSaved}){const [busy,setBusy]=useState(false);const [error,setError]=useState('');async function submit(e){e.preventDefault();const fd=new FormData(e.currentTarget);const payload=Object.fromEntries(fields.map(f=>{const v=String(fd.get(f.name)||'').trim();return [f.name,v?(f.options?Number(v):v):null]}));setBusy(true);setError('');try{if(record?.[pk])await api.patch(`${endpoint}/${record[pk]}/`,payload);else await api.post(`${endpoint}/`,payload);onSaved()}catch(e){setError(detail(e))}finally{setBusy(false)}}return <Dialog title={`${record?.[pk]?'Modifier':'Ajouter'} ${{formations:'une formation',participants:'un participant',formateurs:'un formateur',entreprises:'un organisme',salles:'une salle'}[endpoint]||'une fiche'}`} onClose={()=>{if(!busy)onClose()}}><form onSubmit={submit}>{fields.map(f=><label key={f.name} className="editor-field"><span>{f.label}{f.required?' *':''}</span>{f.options?<select className="control" name={f.name} defaultValue={record?.[f.name]??''} required={f.required}><option value="">Non renseigné</option>{f.options.map(o=><option key={o.value} value={o.value}>{o.label}</option>)}</select>:f.multiline?<textarea className="control" name={f.name} defaultValue={record?.[f.name]??''} rows={4}/>:<input className="control" name={f.name} type={f.type||'text'} maxLength={f.max} required={f.required} defaultValue={record?.[f.name]??''}/>}</label>)}{error&&<p role="alert" style={{color:'#b42318'}}>{error}</p>}<div className="modal-foot"><button type="button" className="btn" disabled={busy} onClick={onClose}>Annuler</button><button className="btn primary" disabled={busy}>{busy?'Enregistrement…':'Enregistrer'}</button></div></form></Dialog>}
export function DeleteDialog({endpoint,id,label,onClose,onSaved}){const [busy,setBusy]=useState(false);const [error,setError]=useState('');async function remove(){setBusy(true);try{await api.delete(`${endpoint}/${id}/`);onSaved()}catch(e){setError(detail(e))}finally{setBusy(false)}}return <Dialog title="Confirmer la suppression" onClose={()=>{if(!busy)onClose()}}><p>Supprimer « {label} » ? Cette opération est définitive et peut affecter les données associées.</p>{error&&<p role="alert" style={{color:'#b42318'}}>{error}</p>}<div className="modal-foot"><button className="btn" disabled={busy} onClick={onClose}>Annuler</button><button className="btn danger" disabled={busy} onClick={remove}>Supprimer</button></div></Dialog>}
function detail(e){const d=e.response?.data;return d&&typeof d==='object'?Object.entries(d).map(([k,v])=>`${k}: ${Array.isArray(v)?v.join(', '):String(v)}`).join(' · '):errorMessage(e)}
