import {useSyncExternalStore} from 'react'
import {subscribe, getSession} from '../api/client'
export function useAuth() { return useSyncExternalStore(subscribe, getSession) }
