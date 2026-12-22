import {
  Bell,
  CalendarCheck2,
  CalendarClock,
  CalendarPlus,
  FileText,
  History,
  LayoutDashboard,
  MessageSquare,
} from 'lucide-react'
import { PortalShell } from '@/components/common/PortalShell'
import type { SidebarNavItem } from '@/components/common/Sidebar'

const facultyNavItems: SidebarNavItem[] = [
  { label: 'My Profile & Overview', to: '/faculty', icon: LayoutDashboard },
  { label: 'Teaching Timetable', to: '/faculty/timetable', icon: CalendarClock },
  { label: 'Apply Leave', to: '/faculty/leaves/apply', icon: CalendarPlus },
  { label: 'My Leave Applications', to: '/faculty/leaves', icon: FileText },
  { label: 'Leave History', to: '/faculty/leaves/history', icon: History },
  { label: 'My Substitute Classes', to: '/faculty/substitutions', icon: CalendarCheck2 },
  { label: 'Class Reports', to: '/faculty/reports', icon: MessageSquare },
  { label: 'Notifications', to: '/faculty/notifications', icon: Bell },
  { label: 'Notification Settings', to: '/faculty/notifications/settings', icon: Bell },
]

export function FacultyLayout() {
  return (
    <PortalShell
      roleLabel="Faculty Portal"
      portalTitle="Faculty Workspace"
      navItems={facultyNavItems}
    />
  )
}
