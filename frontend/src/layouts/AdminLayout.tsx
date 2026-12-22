import {
  AlertTriangle,
  Award,
  Bell,
  BookOpen,
  Building2,
  CalendarCheck2,
  CalendarClock,
  CalendarDays,
  CalendarRange,
  CheckSquare,
  ClipboardCheck,
  Clock,
  Cpu,
  DoorOpen,
  FileText,
  FlaskConical,
  Gauge,
  GraduationCap,
  History,
  Layers,
  LayoutDashboard,
  ListChecks,
  ShieldAlert,
  Sparkles,
  UserCheck,
  Users,
} from 'lucide-react'
import { PortalShell } from '@/components/common/PortalShell'
import type { SidebarNavItem } from '@/components/common/Sidebar'

const adminNavItems: SidebarNavItem[] = [
  { section: 'Administration', label: 'Dashboard', to: '/admin', icon: LayoutDashboard },
  { section: 'Administration', label: 'Departments', to: '/admin/departments', icon: Building2 },
  { section: 'Administration', label: 'Faculty', to: '/admin/faculty', icon: Users },
  { section: 'Administration', label: 'Students', to: '/admin/students', icon: GraduationCap },
  {
    section: 'Academic Configuration',
    label: 'Academic Years',
    to: '/admin/academic-years',
    icon: CalendarRange,
  },
  {
    section: 'Academic Configuration',
    label: 'Semesters',
    to: '/admin/semesters',
    icon: ListChecks,
  },
  {
    section: 'Academic Configuration',
    label: 'Sections',
    to: '/admin/sections',
    icon: Layers,
  },
  {
    section: 'Academic Configuration',
    label: 'Working Days & Periods',
    to: '/admin/working-days',
    icon: CalendarClock,
  },
  {
    section: 'Academic Configuration',
    label: 'Subjects',
    to: '/admin/subjects',
    icon: BookOpen,
  },
  {
    section: 'Academic Configuration',
    label: 'Staff Qualifications',
    to: '/admin/staff-qualifications',
    icon: Award,
  },
  {
    section: 'Academic Configuration',
    label: 'Staff Eligibility',
    to: '/admin/staff-eligibility',
    icon: CheckSquare,
  },
  {
    section: 'Academic Configuration',
    label: 'Staff Workload',
    to: '/admin/staff-workload',
    icon: Gauge,
  },
  {
    section: 'Academic Configuration',
    label: 'Classrooms',
    to: '/admin/classrooms',
    icon: DoorOpen,
  },
  {
    section: 'Academic Configuration',
    label: 'Laboratories',
    to: '/admin/laboratories',
    icon: FlaskConical,
  },
  {
    section: 'Timetable Management',
    label: 'Generate Timetable',
    to: '/admin/timetables/generate',
    icon: Cpu,
  },
  {
    section: 'Timetable Management',
    label: 'Section Timetables',
    to: '/admin/timetables/sections',
    icon: CalendarDays,
  },
  {
    section: 'Timetable Management',
    label: 'Staff Timetables',
    to: '/admin/timetables/staff',
    icon: UserCheck,
  },
  {
    section: 'Timetable Management',
    label: 'Lab Timetables',
    to: '/admin/timetables/labs',
    icon: FlaskConical,
  },
  {
    section: 'Timetable Management',
    label: 'Room Timetables',
    to: '/admin/timetables/rooms',
    icon: DoorOpen,
  },
  {
    section: 'Timetable Management',
    label: 'Conflict Report',
    to: '/admin/timetables/conflicts',
    icon: AlertTriangle,
  },
  {
    section: 'Timetable Management',
    label: 'Timetable Versions',
    to: '/admin/timetables/versions',
    icon: History,
  },
  {
    section: 'LeaveSub',
    label: 'Leave Dashboard',
    to: '/admin/leaves',
    icon: ClipboardCheck,
  },
  {
    section: 'LeaveSub',
    label: 'Leave Applications',
    to: '/admin/leaves/applications',
    icon: FileText,
  },
  {
    section: 'LeaveSub',
    label: 'Pending Approvals',
    to: '/admin/leaves/pending',
    icon: Clock,
  },
  {
    section: 'LeaveSub',
    label: 'Substitute Recommendations',
    to: '/admin/leaves/recommendations',
    icon: Sparkles,
  },
  {
    section: 'LeaveSub',
    label: 'Substitution Management',
    to: '/admin/leaves/substitutions',
    icon: CalendarCheck2,
  },
  {
    section: 'LeaveSub',
    label: 'Unresolved Classes',
    to: '/admin/leaves/unresolved',
    icon: ShieldAlert,
  },
  {
    section: 'LeaveSub',
    label: 'Notifications',
    to: '/admin/notifications',
    icon: Bell,
  },
  {
    section: 'Notifications',
    label: 'Notification Monitor',
    to: '/admin/notifications/dashboard',
    icon: ShieldAlert,
  },
  {
    section: 'Notifications',
    label: 'Notification Settings',
    to: '/admin/notifications/settings',
    icon: Bell,
  },
  {
    section: 'Student-HOD Communication',
    label: 'Complaint Dashboard',
    to: '/admin/communication',
    icon: ShieldAlert,
  },
  {
    section: 'Student-HOD Communication',
    label: 'All Reports',
    to: '/admin/communication/reports',
    icon: FileText,
  },
  {
    section: 'Student-HOD Communication',
    label: 'Session Incidents',
    to: '/admin/communication/incidents',
    icon: Layers,
  },
  {
    section: 'Student-HOD Communication',
    label: 'Pending Verification',
    to: '/admin/communication/pending',
    icon: Clock,
  },
  {
    section: 'Student-HOD Communication',
    label: 'Under Investigation',
    to: '/admin/communication/investigating',
    icon: AlertTriangle,
  },
  {
    section: 'Student-HOD Communication',
    label: 'Resolved Reports',
    to: '/admin/communication/resolved',
    icon: CheckSquare,
  },
  {
    section: 'Student-HOD Communication',
    label: 'Complaint History',
    to: '/admin/communication/history',
    icon: History,
  },
  {
    section: 'Student-HOD Communication',
    label: 'Analytics',
    to: '/admin/communication/analytics',
    icon: Gauge,
  },
]

export function AdminLayout() {
  return (
    <PortalShell
      roleLabel="HOD / Admin"
      portalTitle="HOD & Administration Portal"
      navItems={adminNavItems}
    />
  )
}
