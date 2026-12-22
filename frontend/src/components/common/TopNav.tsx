import { LogOut, Menu } from 'lucide-react'
import { NotificationBell } from '@/components/notifications/NotificationBell'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { useAuth } from '@/context/auth-context'

interface TopNavProps {
  portalTitle: string
  onOpenMobileMenu: () => void
}

export function TopNav({ portalTitle, onOpenMobileMenu }: TopNavProps) {
  const { authData, logout } = useAuth()
  const user = authData?.user

  return (
    <header className="z-30 flex h-16 shrink-0 items-center justify-between border-b border-[#E2E8F0] bg-white px-4 sm:px-6">
      <div className="flex items-center gap-3">
        <button
          type="button"
          onClick={onOpenMobileMenu}
          className="rounded-lg p-2 text-[#475569] hover:bg-[#F1F5F9] lg:hidden cursor-pointer"
          aria-label="Open navigation menu"
        >
          <Menu className="h-5 w-5" />
        </button>
        <div>
          <p className="text-sm font-semibold text-[#172033]">{portalTitle}</p>
          <p className="hidden text-xs text-[#64748B] sm:block">
            Institutional Academic Administration
          </p>
        </div>
      </div>

      {user && (
        <div className="flex items-center gap-3">
          <NotificationBell />
          <div className="hidden text-right sm:block">
            <p className="text-sm font-medium text-[#172033]">{user.full_name}</p>
            <p className="text-xs text-[#64748B]">{user.email}</p>
          </div>
          <Badge variant="navy">{user.role}</Badge>
          <Button variant="outline" size="sm" onClick={() => void logout()}>
            <LogOut className="h-3.5 w-3.5" />
            <span className="hidden sm:inline">Sign out</span>
          </Button>
        </div>
      )}
    </header>
  )
}
