import { createContext, useContext } from 'react'
import type {
  AuthenticatedUserResponse,
  LoginPayload,
  UserRole,
} from '@/types/api'

export interface AuthContextValue {
  authData: AuthenticatedUserResponse | null
  isLoading: boolean
  isAuthenticated: boolean
  login: (payload: LoginPayload) => Promise<AuthenticatedUserResponse>
  logout: () => Promise<void>
  refreshProfile: () => Promise<void>
}

export const AuthContext = createContext<AuthContextValue | undefined>(undefined)

export function getDashboardPathForRole(role: UserRole): string {
  switch (role) {
    case 'HOD':
      return '/admin'
    case 'FACULTY':
      return '/faculty'
    case 'STUDENT':
      return '/student'
  }
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext)
  if (!ctx) {
    throw new Error('useAuth must be used within an AuthProvider')
  }
  return ctx
}
