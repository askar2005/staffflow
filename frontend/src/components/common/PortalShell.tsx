import { useState } from 'react'
import { Outlet } from 'react-router-dom'
import { Sidebar, type SidebarNavItem } from '@/components/common/Sidebar'
import { TopNav } from '@/components/common/TopNav'

interface PortalShellProps {
  roleLabel: string
  portalTitle: string
  navItems: SidebarNavItem[]
}

export function PortalShell({ roleLabel, portalTitle, navItems }: PortalShellProps) {
  const [mobileOpen, setMobileOpen] = useState(false)

  return (
    <div className="flex h-dvh overflow-hidden bg-[#F5F7FA] text-[#172033]">
      <Sidebar
        roleLabel={roleLabel}
        items={navItems}
        mobileOpen={mobileOpen}
        onMobileClose={() => setMobileOpen(false)}
      />
      <div className="flex min-h-0 min-w-0 flex-1 flex-col overflow-hidden">
        <TopNav
          portalTitle={portalTitle}
          onOpenMobileMenu={() => setMobileOpen(true)}
        />
        <div className="min-h-0 flex-1 overflow-y-auto">
          <main className="mx-auto w-full max-w-7xl px-4 py-6 sm:px-6 lg:px-8">
            <Outlet />
          </main>
        </div>
      </div>
    </div>
  )
}
