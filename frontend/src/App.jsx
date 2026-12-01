import {BrowserRouter,Routes,Route,Navigate} from 'react-router-dom'
import AdminLayout from './layouts/AdminLayout'
import {Agents,Parametres} from './pages/Administration'
import {Modules,Participants,Formateurs} from './pages/Catalogues'
import {Planification,Inscriptions} from './pages/Planning'
import {Presences,Statistiques} from './pages/Attendance'
import Login from './pages/Login'
import Dashboard from './pages/Dashboard'
export default function App(){return <BrowserRouter><Routes><Route path="/" element={<Login/>}/><Route element={<AdminLayout/>}><Route path="dashboard" element={<Dashboard/>}/><Route path="modules" element={<Modules/>}/><Route path="participants" element={<Participants/>}/><Route path="formateurs" element={<Formateurs/>}/><Route path="planification" element={<Planification/>}/><Route path="inscriptions" element={<Inscriptions/>}/><Route path="presences" element={<Presences/>}/><Route path="statistiques" element={<Statistiques/>}/><Route path="agents" element={<Agents/>}/><Route path="parametres" element={<Parametres/>}/></Route><Route path="*" element={<Navigate to="/" replace/>}/></Routes></BrowserRouter>}
