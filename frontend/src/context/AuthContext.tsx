import {
  useCallback,
  useEffect,
  useState,
  type ReactNode,
} from 'react'
import { useQueryClient } from '@tanstack/react-query'
import { AuthContext } from '@/context/auth-context'
import {
  clearStoredToken,
  getStoredToken,
  setStoredToken,
} from '@/services/api'
import { authService } from '@/services/authService'
import type { AuthenticatedUserResponse, LoginPayload } from '@/types/api'

export function AuthProvider({ children }: { children: ReactNode }) {
  const queryClient = useQueryClient()
  const [authData, setAuthData] = useState<AuthenticatedUserResponse | null>(null)
  const [isLoading, setIsLoading] = useState<boolean>(() => Boolean(getStoredToken()))

  const refreshProfile = useCallback(async () => {
    const token = getStoredToken()
    if (!token) {
      setAuthData(null)
      setIsLoading(false)
      return
    }
    try {
      const profile = await authService.me()
      setAuthData(profile)
    } catch {
      clearStoredToken()
      setAuthData(null)
    } finally {
      setIsLoading(false)
    }
  }, [])

  useEffect(() => {
    let cancelled = false
    const token = getStoredToken()
    if (!token) return

    authService
      .me()
      .then((profile) => {
        if (!cancelled) {
          setAuthData(profile)
          setIsLoading(false)
        }
      })
      .catch(() => {
        if (!cancelled) {
          clearStoredToken()
          setAuthData(null)
          setIsLoading(false)
        }
      })

    return () => {
      cancelled = true
    }
  }, [])

  useEffect(() => {
    const handleUnauthorized = () => {
      clearStoredToken()
      setAuthData(null)
      queryClient.clear()
    }
    const handleStorageChange = (event: StorageEvent) => {
      if (event.key !== 'staffflow_access_token') return
      queryClient.clear()
      void refreshProfile()
    }
    window.addEventListener('staffflow:unauthorized', handleUnauthorized)
    window.addEventListener('storage', handleStorageChange)
    return () => {
      window.removeEventListener('staffflow:unauthorized', handleUnauthorized)
      window.removeEventListener('storage', handleStorageChange)
    }
  }, [queryClient, refreshProfile])

  const login = useCallback(
    async (payload: LoginPayload): Promise<AuthenticatedUserResponse> => {
      const tokenResponse = await authService.login(payload)
      setStoredToken(tokenResponse.access_token)
      const profile = await authService.me()
      setAuthData(profile)
      return profile
    },
    []
  )

  const logout = useCallback(async () => {
    try {
      if (getStoredToken()) {
        await authService.logout()
      }
    } catch {
      // Best-effort audit call; client session still clears deterministically.
    } finally {
      clearStoredToken()
      setAuthData(null)
      queryClient.clear()
    }
  }, [queryClient])

  return (
    <AuthContext.Provider
      value={{
        authData,
        isLoading,
        isAuthenticated: Boolean(authData),
        login,
        logout,
        refreshProfile,
      }}
    >
      {children}
    </AuthContext.Provider>
  )
}
