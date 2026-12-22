import {
  Bell,
  CalendarDays,
  FilePlus2,
  History,
  LayoutDashboard,
  MessageSquare,
} from 'lucide-react'
import { PortalShell } from '@/components/common/PortalShell'
import type { SidebarNavItem } from '@/components/common/Sidebar'

const studentNavItems: SidebarNavItem[] = [
  { label: 'Academic Profile', to: '/student', icon: LayoutDashboard },
  { label: 'Class Timetable', to: '/student/timetable', icon: CalendarDays },
  { label: 'Report Class Issue', to: '/student/reports/new', icon: FilePlus2 },
  { label: 'My Reports', to: '/student/reports', icon: MessageSquare },
  { label: 'Report History', to: '/student/reports/history', icon: History },
  { label: 'Notifications', to: '/student/notifications', icon: Bell },
  { label: 'Notification Settings', to: '/student/notifications/settings', icon: CalendarDays },
]

export function StudentLayout() {
  return (
    <PortalShell
      roleLabel="Student Portal"
      portalTitle="Student Academic Portal"
      navItems={studentNavItems}
    />
  )
}
