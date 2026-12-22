import type { LucideIcon } from 'lucide-react'
import { GraduationCap, X } from 'lucide-react'
import { NavLink, useLocation } from 'react-router-dom'
import { cn } from '@/lib/utils'

export interface SidebarNavItem {
  label: string
  to?: string
  icon: LucideIcon
  upcomingBadge?: string
  section?: string
}

interface SidebarProps {
  roleLabel: string
  items: SidebarNavItem[]
  mobileOpen: boolean
  onMobileClose: () => void
}

export function Sidebar({ roleLabel, items, mobileOpen, onMobileClose }: SidebarProps) {
  const { pathname } = useLocation()

  // Single source of truth: pick the single most-specific (longest) matching route
  let activeTo: string | null = null
  for (const item of items) {
    if (!item.to || item.upcomingBadge) continue
    const normalizedTo = item.to.endsWith('/') && item.to.length > 1 ? item.to.slice(0, -1) : item.to
    const matches =
      pathname === normalizedTo || pathname.startsWith(`${normalizedTo}/`)
    if (matches && (activeTo === null || normalizedTo.length > activeTo.length)) {
      activeTo = normalizedTo
    }
  }

  const sections: { title: string | null; items: SidebarNavItem[] }[] = []
  for (const item of items) {
    const title = item.section ?? null
    const existing = sections.find((s) => s.title === title)
    if (existing) {
      existing.items.push(item)
    } else {
      sections.push({ title, items: [item] })
    }
  }

  const navContent = (
    <div className="flex h-full min-h-0 flex-col bg-[#142B4A] text-white">
      <div className="flex shrink-0 items-center justify-between border-b border-white/10 px-5 py-4">
        <div className="flex items-center gap-2.5">
          <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-[#2563EB] text-white shadow-xs">
            <GraduationCap className="h-5 w-5" />
          </div>
          <div>
            <p className="text-sm font-semibold tracking-tight text-white">StaffFlow</p>
            <p className="text-[11px] font-medium uppercase tracking-wider text-slate-300">
              {roleLabel}
            </p>
          </div>
        </div>
        <button
          type="button"
          onClick={onMobileClose}
          className="rounded-lg p-1 text-slate-300 hover:bg-white/10 hover:text-white lg:hidden cursor-pointer"
          aria-label="Close navigation menu"
        >
          <X className="h-5 w-5" />
        </button>
      </div>

      <nav className="min-h-0 flex-1 space-y-5 overflow-y-auto px-3 py-4">
        {sections.map((group, idx) => (
          <div key={group.title ?? `group-${idx}`} className="space-y-1">
            {group.title && (
              <p className="px-3 pb-1 text-[10px] font-semibold uppercase tracking-wider text-slate-400">
                {group.title}
              </p>
            )}
            {group.items.map((item) => {
              const Icon = item.icon
              if (!item.to || item.upcomingBadge) {
                return (
                  <div
                    key={item.label}
                    className="flex items-center justify-between rounded-lg px-3 py-2 text-sm text-slate-400"
                    title="Planned for upcoming phase"
                  >
                    <span className="flex items-center gap-3">
                      <Icon className="h-4 w-4 shrink-0 text-slate-400" />
                      <span>{item.label}</span>
                    </span>
                    {item.upcomingBadge && (
                      <span className="rounded bg-white/10 px-1.5 py-0.5 text-[10px] font-medium text-slate-300">
                        {item.upcomingBadge}
                      </span>
                    )}
                  </div>
                )
              }

              const normalizedTo =
                item.to.endsWith('/') && item.to.length > 1 ? item.to.slice(0, -1) : item.to
              const isActiveItem = normalizedTo === activeTo

              return (
                <NavLink
                  key={item.to}
                  to={item.to}
                  end
                  aria-current={isActiveItem ? 'page' : undefined}
                  onClick={onMobileClose}
                  className={cn(
                    'flex items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-white/70',
                    isActiveItem
                      ? 'bg-[#2563EB] text-white shadow-xs'
                      : 'text-slate-200 hover:bg-white/10 hover:text-white'
                  )}
                >
                  <Icon className="h-4 w-4 shrink-0" />
                  <span>{item.label}</span>
                </NavLink>
              )
            })}
          </div>
        ))}
      </nav>

      <div className="shrink-0 border-t border-white/10 px-5 py-3 text-[11px] text-slate-400">
        Phase 6 Communication &middot; v2.0
      </div>
    </div>
  )

  return (
    <>
      <aside className="hidden h-full w-64 shrink-0 overflow-hidden lg:flex lg:flex-col">
        {navContent}
      </aside>

      {mobileOpen && (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div className="fixed inset-0 bg-[#0F172A]/50" onClick={onMobileClose} />
          <aside className="relative z-10 flex h-full w-64 max-w-[80vw] flex-col overflow-hidden">
            {navContent}
          </aside>
        </div>
      )}
    </>
  )
}
