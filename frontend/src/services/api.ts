import axios, { AxiosError } from 'axios'
import type { ApiErrorPayload } from '@/types/api'

const TOKEN_STORAGE_KEY = 'staffflow_access_token'

function resolveApiBaseUrl(): string {
  const raw = import.meta.env.VITE_API_BASE_URL?.trim().replace(/\/+$/, '')
  if (!raw) {
    return 'http://localhost:8000/api/v1'
  }
  return raw.endsWith('/api/v1') ? raw : `${raw}/api/v1`
}

export const API_BASE_URL = resolveApiBaseUrl()

export function getStoredToken(): string | null {
  return localStorage.getItem(TOKEN_STORAGE_KEY)
}

export function setStoredToken(token: string): void {
  localStorage.setItem(TOKEN_STORAGE_KEY, token)
}

export function clearStoredToken(): void {
  localStorage.removeItem(TOKEN_STORAGE_KEY)
}

export const apiClient = axios.create({
  baseURL: API_BASE_URL,
  headers: {
    'Content-Type': 'application/json',
  },
  timeout: 15000,
})

apiClient.interceptors.request.use((config) => {
  const token = getStoredToken()
  if (token) {
    config.headers.Authorization = `Bearer ${token}`
  }
  return config
})

apiClient.interceptors.response.use(
  (response) => response,
  (error: AxiosError<ApiErrorPayload>) => {
    const requestUrl = error.config?.url || ''
    if (error.response?.status === 401 && !requestUrl.includes('/auth/login')) {
      clearStoredToken()
      window.dispatchEvent(new CustomEvent('staffflow:unauthorized'))
    }
    return Promise.reject(error)
  }
)

export function extractApiErrorMessage(
  error: unknown,
  fallback = 'An unexpected error occurred. Please try again.'
): string {
  if (axios.isAxiosError<ApiErrorPayload>(error)) {
    const payload = error.response?.data
    if (payload?.error?.message) {
      if (Array.isArray(payload.error.details) && payload.error.details.length > 0) {
        const firstDetail = payload.error.details[0]
        if (firstDetail?.field) {
          return `${payload.error.message}: ${firstDetail.field} — ${firstDetail.message}`
        }
        if (firstDetail?.message) {
          return `${payload.error.message}: ${firstDetail.message}`
        }
      }
      return payload.error.message
    }
    if (error.message) {
      return error.message
    }
  }
  if (error instanceof Error && error.message) {
    return error.message
  }
  return fallback
}
