import axios from 'axios'
const baseURL = import.meta.env.VITE_API_URL || 'http://127.0.0.1:8000/api/'
const authHttp = axios.create({ baseURL, timeout: 15000 })
export const api = axios.create({ baseURL, timeout: 15000 })
const key = 'um6p.admin.session'
function read() { try { return JSON.parse(sessionStorage.getItem(key)) } catch { return null } }
let session = read()
let generation = 0
let refreshing = null
const listeners = new Set()
export function subscribe(fn) { listeners.add(fn); return () => listeners.delete(fn) }
export function getSession() { return session }
function update(value) { session = value; if (value) sessionStorage.setItem(key, JSON.stringify(value)); else sessionStorage.removeItem(key); listeners.forEach(fn => fn()) }
export async function login(username, password) {
  const {data} = await authHttp.post('token/', {username, password})
  generation++; update({...data, username})
}
export async function logout() {
  const pending = refreshing; generation++; const old = session; update(null)
  let token = old?.refresh
  if (pending) { try { token = (await pending)?.refresh || token } catch { /* already invalid */ } }
  if (token) await authHttp.post('token/logout/', {refresh: token})
}
api.interceptors.request.use(config => {
  if (session?.access) config.headers.Authorization = `Bearer ${session.access}`
  config._generation = generation
  return config
})
api.interceptors.response.use(r => r, async error => {
  const req = error.config
  if (error.response?.status !== 401 || !req || req._retried || !session?.refresh || req._generation !== generation) throw error
  req._retried = true
  const epoch = generation
  // Another request may already have rotated the token.
  if (req.headers.Authorization !== `Bearer ${session.access}`) return api(req)
  if (!refreshing) {
    const previous = session
    refreshing = authHttp.post('token/refresh/', {refresh: previous.refresh}).then(({data}) => {
      const next = {...previous, ...data}
      if (generation === epoch) update(next)
      return next
    }).catch(err => {
      if (generation === epoch && [400,401,403].includes(err.response?.status)) { generation++; update(null) }
      throw err
    }).finally(() => { refreshing = null })
  }
  await refreshing
  if (!session || generation !== epoch) throw error
  return api(req)
})
export function errorMessage(error) {
  const status = error.response?.status
  if (!error.response) return 'Serveur inaccessible. Vérifiez que Django est démarré.'
  if (status === 429) return 'Trop de tentatives. Réessayez dans un instant.'
  if (status === 401) return 'Identifiants incorrects ou session expirée.'
  if (status === 403) return 'Accès refusé. Un compte administrateur est nécessaire.'
  if (status >= 500) return 'Erreur du serveur Django.'
  const data = error.response.data
  return typeof data?.detail === 'string' ? data.detail : `Erreur HTTP ${status}.`
}
