import {useEffect,useState} from 'react'
import {NavLink,Outlet,Navigate,useLocation} from 'react-router-dom'
import {useAuth} from '../auth/useAuth'
import {logout,errorMessage} from '../api/client'
import {agentInbox} from '../api/agentInbox'
import {NAV} from './navigation'
import {LayoutDashboard,BookOpen,CalendarDays,Users,GraduationCap,ClipboardList,ClipboardCheck,Bot,ChartBar,Settings,LogOut,Menu} from 'lucide-react'
const icons={LayoutDashboard,BookOpen,CalendarDays,Users,GraduationCap,ClipboardList,ClipboardCheck,Bot,ChartBar,Settings}
export default function AdminLayout(){
 const session=useAuth();const location=useLocation();const [open,setOpen]=useState(false);const [collapsed,setCollapsed]=useState(false);const [pendingCount,setPendingCount]=useState(null)
 useEffect(()=>{
  if(!session)return undefined
  let active=true
  const refresh=async()=>{try{const data=await agentInbox.health();if(active)setPendingCount(data.pending_messages)}catch{if(active)setPendingCount(null)}}
  refresh()
  const interval=window.setInterval(refresh,30000)
  window.addEventListener('um6p-agent-update',refresh)
  return ()=>{active=false;window.clearInterval(interval);window.removeEventListener('um6p-agent-update',refresh)}
 },[session?.username])
 if(!session)return <Navigate to="/" replace/>
 const title=NAV.find(n=>location.pathname===`/${n[0]}`)?.[1]||'Administration'
 const initials=session.username?.slice(0,2).toUpperCase()||'AD'
 async function signOut(){try{await logout()}catch(err){window.alert('Déconnexion locale effectuée. Révocation serveur non confirmée : '+errorMessage(err))}}
 return <div className={`shell ${collapsed?'sidebar-collapsed':''}`}><aside id="admin-sidebar" className={`sidebar ${open?'open':''}`}><button className="btn sidebar-close" onClick={()=>setOpen(false)} aria-label="Fermer le menu">Fermer ×</button><div className="brand"><img className="official-logo" src="/assets/logo-um6p.png" alt="UM6P"/><b>Formation continue</b><small>ESPACE ADMINISTRATION</small></div><p className="navlabel">PILOTAGE DES FORMATIONS</p><nav className="links">{NAV.map(([id,label,icon])=>{const Icon=icons[icon];return <NavLink key={id} to={`/${id}`} onClick={()=>setOpen(false)}><span className="nav-icon"><Icon size={18} aria-hidden="true"/></span>{label}{id==='agents'&&pendingCount>0&&<span className="nav-count">{pendingCount}</span>}</NavLink>})}</nav><div className="sidefoot"><div className="helpbox"><b>Besoin d’accompagnement ?</b><p>Contactez votre administrateur.</p></div><div className="identity"><span className="avatar">{initials}</span><div style={{flex:1,overflowWrap:'anywhere'}}><b>{session.username}</b><small>Espace administrateur</small></div><button className="iconbtn" title="Déconnexion" aria-label="Déconnexion" onClick={signOut}><LogOut size={18}/></button></div></div></aside><div className="workspace"><header className="topbar"><div className="breadcrumbs"><button className="iconbtn mobilemenu" onClick={()=>{if(window.matchMedia('(max-width: 900px)').matches)setOpen(v=>!v);else setCollapsed(v=>!v)}} aria-label="Afficher ou masquer le menu" aria-controls="admin-sidebar"><Menu size={20}/></button> Administration &nbsp; › <b>{title}</b></div><div className="topright"><span>Campus de Benguerir</span><span>FR</span><span className="avatar">{initials}</span></div></header><main className="main"><Outlet/></main></div></div>
}
