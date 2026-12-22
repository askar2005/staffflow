import { Navigate, Outlet } from 'react-router-dom'
import { Skeleton } from '@/components/ui/skeleton'
import { getDashboardPathForRole, useAuth } from '@/context/auth-context'
import type { UserRole } from '@/types/api'

interface ProtectedRouteProps {
  allowedRoles?: UserRole[]
}

export function ProtectedRoute({ allowedRoles }: ProtectedRouteProps) {
  const { authData, isLoading, isAuthenticated } = useAuth()

  if (isLoading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-[#F5F7FA] p-6">
        <div className="w-full max-w-sm space-y-3 rounded-xl border border-[#E2E8F0] bg-white p-6">
          <Skeleton className="h-5 w-32" />
          <Skeleton className="h-4 w-full" />
          <Skeleton className="h-4 w-2/3" />
        </div>
      </div>
    )
  }

  if (!isAuthenticated || !authData) {
    return <Navigate to="/login" replace />
  }

  if (allowedRoles && !allowedRoles.includes(authData.user.role)) {
    return <Navigate to={getDashboardPathForRole(authData.user.role)} replace />
  }

  return <Outlet />
}
