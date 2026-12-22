import { useEffect, useRef, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import {
  Bell,
  CalendarClock,
  CheckCheck,
  Clock,
  FileText,
  Settings,
  UserCheck,
} from 'lucide-react'
import { useNavigate } from 'react-router-dom'
import { useAuth } from '@/context/auth-context'
import { useNotificationSocket } from '@/context/notification-socket-context'
import { leaveSubService } from '@/services/leaveSubService'
import { notificationService } from '@/services/notificationService'

function typeIcon(category: string) {
  switch (category) {
    case 'REMINDER':
      return <Clock className="h-3.5 w-3.5 text-[#2563EB]" />
    case 'TIMETABLE':
      return <CalendarClock className="h-3.5 w-3.5 text-[#7C3AED]" />
    case 'SUBSTITUTE':
      return <UserCheck className="h-3.5 w-3.5 text-[#16A34A]" />
    case 'LEAVE':
      return <FileText className="h-3.5 w-3.5 text-[#D97706]" />
    default:
      return <Bell className="h-3.5 w-3.5 text-[#475569]" />
  }
}

export function NotificationBell() {
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const { authData } = useAuth()
  const { isConnected } = useNotificationSocket()
  const [open, setOpen] = useState(false)
  const containerRef = useRef<HTMLDivElement | null>(null)
  const role = authData?.user.role

  const { data: unreadCount = 0 } = useQuery({
    queryKey: ['notifications-unread-count'],
    queryFn: () => leaveSubService.getUnreadCount(),
    enabled: Boolean(role),
    refetchInterval: isConnected ? 60_000 : 20_000,
  })

  const { data: recentFeed } = useQuery({
    queryKey: ['notifications-feed', 'bell-preview'],
    queryFn: () => notificationService.getFeed({ limit: 6, offset: 0 }),
    enabled: Boolean(role) && open,
  })

  const markReadMutation = useMutation({
    mutationFn: (id: string) => leaveSubService.markRead(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['notifications-unread-count'] })
      queryClient.invalidateQueries({ queryKey: ['notifications-feed'] })
    },
  })

  const markAllMutation = useMutation({
    mutationFn: () => leaveSubService.markAllRead(),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['notifications-unread-count'] })
      queryClient.invalidateQueries({ queryKey: ['notifications-feed'] })
    },
  })

  useEffect(() => {
    const onDocClick = (e: MouseEvent) => {
      if (containerRef.current && !containerRef.current.contains(e.target as Node)) {
        setOpen(false)
      }
    }
    document.addEventListener('mousedown', onDocClick)
    return () => document.removeEventListener('mousedown', onDocClick)
  }, [])

  const centrePath =
    role === 'HOD'
      ? '/admin/notifications'
      : role === 'FACULTY'
        ? '/faculty/notifications'
        : '/student/notifications'

  const settingsPath = `${centrePath}/settings`
  const items = recentFeed?.items ?? []

  return (
    <div ref={containerRef} className="relative">
      <button
        type="button"
        onClick={() => setOpen((prev) => !prev)}
        className="relative rounded-lg border border-[#E2E8F0] bg-white p-2 text-[#475569] hover:bg-[#F8FAFC] hover:text-[#142B4A] cursor-pointer"
        aria-label="Notifications"
        title={isConnected ? 'Notifications (Live Connected)' : 'Notifications'}
      >
        <Bell className="h-4 w-4" />
        <span
          className={`absolute bottom-1 right-1 h-1.5 w-1.5 rounded-full ${
            isConnected ? 'bg-[#16A34A]' : 'bg-[#94A3B8]'
          }`}
        />
        {unreadCount > 0 && (
          <span className="absolute -right-1.5 -top-1.5 flex h-4 min-w-4 items-center justify-center rounded-full bg-[#DC2626] px-1 text-[10px] font-bold text-white">
            {unreadCount > 99 ? '99+' : unreadCount}
          </span>
        )}
      </button>

      {open && (
        <div className="absolute right-0 z-50 mt-2 w-80 sm:w-96 rounded-xl border border-[#E2E8F0] bg-white shadow-xl">
          <div className="flex items-center justify-between border-b border-[#E2E8F0] px-4 py-3">
            <div className="flex items-center gap-2">
              <span className="text-sm font-semibold text-[#142B4A]">Notifications</span>
              <span
                className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[10px] font-medium ${
                  isConnected
                    ? 'bg-[#DCFCE7] text-[#166534]'
                    : 'bg-[#F1F5F9] text-[#64748B]'
                }`}
              >
                {isConnected ? 'Live' : 'Sync'}
              </span>
            </div>
            <div className="flex items-center gap-2">
              {unreadCount > 0 && (
                <button
                  type="button"
                  onClick={() => markAllMutation.mutate()}
                  className="inline-flex items-center gap-1 text-[11px] font-medium text-[#2563EB] hover:underline cursor-pointer"
                >
                  <CheckCheck className="h-3.5 w-3.5" />
                  Mark all
                </button>
              )}
              <button
                type="button"
                onClick={() => {
                  setOpen(false)
                  navigate(settingsPath)
                }}
                className="rounded p-1 text-[#64748B] hover:bg-[#F1F5F9] hover:text-[#142B4A] cursor-pointer"
                title="Notification Settings"
              >
                <Settings className="h-3.5 w-3.5" />
              </button>
            </div>
          </div>

          <div className="max-h-80 divide-y divide-[#F1F5F9] overflow-y-auto">
            {items.length === 0 ? (
              <div className="px-4 py-8 text-center text-xs text-[#64748B]">
                No recent notifications.
              </div>
            ) : (
              items.map((n) => (
                <button
                  key={n.id}
                  type="button"
                  onClick={() => {
                    if (!n.is_read) {
                      markReadMutation.mutate(n.id)
                    }
                    setOpen(false)
                    navigate(n.action_url || centrePath)
                  }}
                  className={`flex w-full items-start gap-2.5 px-4 py-3 text-left transition-colors hover:bg-[#F8FAFC] cursor-pointer ${
                    n.is_read ? 'bg-white' : 'bg-[#EFF6FF]/50'
                  }`}
                >
                  <div className="mt-0.5 rounded-md bg-[#F1F5F9] p-1.5">
                    {typeIcon(n.category)}
                  </div>
                  <div className="min-w-0 flex-1 space-y-0.5">
                    <div className="flex items-center justify-between gap-2">
                      <p className="truncate text-xs font-semibold text-[#142B4A]">{n.title}</p>
                      {!n.is_read && (
                        <span className="h-2 w-2 shrink-0 rounded-full bg-[#2563EB]" />
                      )}
                    </div>
                    <p className="line-clamp-2 text-[11px] text-[#475569]">{n.message}</p>
                    <p className="text-[10px] text-[#94A3B8]">
                      {new Date(n.created_at).toLocaleString()}
                    </p>
                  </div>
                </button>
              ))
            )}
          </div>

          <div className="border-t border-[#E2E8F0] px-4 py-2.5 text-center">
            <button
              type="button"
              onClick={() => {
                setOpen(false)
                navigate(centrePath)
              }}
              className="text-xs font-semibold text-[#2563EB] hover:underline cursor-pointer"
            >
              Open Notification Centre
            </button>
          </div>
        </div>
      )}
    </div>
  )
}
