import {useState} from 'react'
import {NavLink,Outlet,Navigate,useLocation} from 'react-router-dom'
import {useAuth} from '../auth/useAuth'
import {logout,errorMessage} from '../api/client'
import { NAV } from './navigation'
export default function AdminLayout(){
 const session=useAuth();const location=useLocation();const [open,setOpen]=useState(false)
 if(!session)return <Navigate to="/" replace/>
 const title=NAV.find(n=>location.pathname===`/${n[0]}`)?.[1]||'Administration'
 const initials=session.username?.slice(0,2).toUpperCase()||'AD'
 async function signOut(){try{await logout()}catch(err){window.alert('Déconnexion locale effectuée. Révocation serveur non confirmée : '+errorMessage(err))}}
 return <div className="shell"><aside className={`sidebar ${open?'open':''}`}><div className="brand"><img className="official-logo" src="/assets/logo-um6p.png" alt="UM6P"/><b>Formation continue</b><small>ESPACE ADMINISTRATION</small></div><p className="navlabel">PILOTAGE DES FORMATIONS</p><nav className="links">{NAV.map(([id,label,icon])=><NavLink key={id} to={`/${id}`} onClick={()=>setOpen(false)}><span className="nav-icon">{icon}</span>{label}</NavLink>)}</nav><div className="sidefoot"><div className="helpbox"><b>Besoin d’accompagnement ?</b><p>Contactez votre administrateur.</p></div><div className="identity"><span className="avatar">{initials}</span><div style={{flex:1,overflowWrap:'anywhere'}}><b>{session.username}</b><small>Espace administrateur</small></div><button className="iconbtn" title="Déconnexion" aria-label="Déconnexion" onClick={signOut}>↪</button></div></div></aside><div className="workspace"><header className="topbar"><div className="breadcrumbs"><button className="iconbtn mobilemenu" onClick={()=>setOpen(v=>!v)} aria-label="Menu">☰</button> Administration &nbsp; › <b>{title}</b></div><div className="topright"><span>Campus de Benguerir</span><span>FR</span><span className="avatar">{initials}</span></div></header><main className="main"><Outlet/></main></div></div>
}
