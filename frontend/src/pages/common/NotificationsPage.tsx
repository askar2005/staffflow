import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import {
  ArrowRight,
  Bell,
  Check,
  CheckCheck,
  ChevronLeft,
  ChevronRight,
  Search,
  Settings,
} from 'lucide-react'
import { useNavigate } from 'react-router-dom'
import { PageHeader } from '@/components/common/PageHeader'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { useToast } from '@/components/ui/use-toast'
import { useAuth } from '@/context/auth-context'
import { leaveSubService } from '@/services/leaveSubService'
import { notificationService } from '@/services/notificationService'

const CATEGORIES = [
  { key: 'ALL', label: 'All Categories' },
  { key: 'REMINDER', label: '5-Min Reminders' },
  { key: 'TIMETABLE', label: 'Timetable Changes' },
  { key: 'SUBSTITUTE', label: 'Substitutes' },
  { key: 'LEAVE', label: 'Leave Status' },
]

const PAGE_SIZE = 20

export function NotificationsPage() {
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const { showToast } = useToast()
  const { authData } = useAuth()
  const [unreadOnly, setUnreadOnly] = useState(false)
  const [category, setCategory] = useState('ALL')
  const [search, setSearch] = useState('')
  const [page, setPage] = useState(0)

  const role = authData?.user.role
  const settingsPath =
    role === 'HOD'
      ? '/admin/notifications/settings'
      : role === 'FACULTY'
        ? '/faculty/notifications/settings'
        : '/student/notifications/settings'

  const { data: feed, isLoading } = useQuery({
    queryKey: ['notifications-feed', unreadOnly, category, search, page],
    queryFn: () =>
      notificationService.getFeed({
        unread_only: unreadOnly,
        category,
        search: search.trim() || undefined,
        limit: PAGE_SIZE,
        offset: page * PAGE_SIZE,
      }),
  })

  const notifications = feed?.items ?? []
  const total = feed?.total ?? 0
  const unreadCount = feed?.unread_count ?? 0
  const totalPages = Math.max(1, Math.ceil(total / PAGE_SIZE))

  const invalidateNotifs = () => {
    queryClient.invalidateQueries({ queryKey: ['notifications-feed'] })
    queryClient.invalidateQueries({ queryKey: ['notifications-list'] })
    queryClient.invalidateQueries({ queryKey: ['notifications-unread-count'] })
  }

  const markReadMutation = useMutation({
    mutationFn: (id: string) => leaveSubService.markRead(id),
    onSuccess: () => invalidateNotifs(),
  })

  const markAllMutation = useMutation({
    mutationFn: () => leaveSubService.markAllRead(),
    onSuccess: () => {
      invalidateNotifs()
      showToast({
        title: 'All Caught Up',
        description: 'All notifications marked as read.',
        variant: 'success',
      })
    },
  })

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <PageHeader
          title="Notification Centre"
          description="Real-time institutional updates for 5-minute class reminders, timetable changes, substitute allocations, and leave status."
        />
        <Button type="button" variant="outline" size="sm" onClick={() => navigate(settingsPath)}>
          <Settings className="mr-1.5 h-4 w-4" />
          Notification Preferences
        </Button>
      </div>

      <Card>
        <CardContent className="space-y-4 p-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex flex-wrap items-center gap-2">
              <Button
                type="button"
                size="sm"
                variant={!unreadOnly ? 'primary' : 'outline'}
                onClick={() => {
                  setUnreadOnly(false)
                  setPage(0)
                }}
              >
                All ({total})
              </Button>
              <Button
                type="button"
                size="sm"
                variant={unreadOnly ? 'primary' : 'outline'}
                onClick={() => {
                  setUnreadOnly(true)
                  setPage(0)
                }}
              >
                Unread ({unreadCount})
              </Button>
            </div>

            <div className="flex flex-wrap items-center gap-2">
              <div className="relative w-60">
                <Search className="pointer-events-none absolute left-2.5 top-2.5 h-4 w-4 text-[#94A3B8]" />
                <Input
                  value={search}
                  onChange={(e) => {
                    setSearch(e.target.value)
                    setPage(0)
                  }}
                  placeholder="Search notifications..."
                  className="pl-8"
                />
              </div>
              <Button
                type="button"
                size="sm"
                variant="outline"
                disabled={markAllMutation.isPending || unreadCount === 0}
                onClick={() => markAllMutation.mutate()}
              >
                <CheckCheck className="mr-1.5 h-4 w-4" />
                Mark All Read
              </Button>
            </div>
          </div>

          <div className="flex flex-wrap gap-2 border-t border-[#F1F5F9] pt-3">
            {CATEGORIES.map((cat) => (
              <button
                key={cat.key}
                type="button"
                onClick={() => {
                  setCategory(cat.key)
                  setPage(0)
                }}
                className={`rounded-full px-3 py-1 text-xs font-medium transition-colors cursor-pointer ${
                  category === cat.key
                    ? 'bg-[#142B4A] text-white'
                    : 'bg-[#F1F5F9] text-[#475569] hover:bg-[#E2E8F0]'
                }`}
              >
                {cat.label}
              </button>
            ))}
          </div>
        </CardContent>
      </Card>

      {isLoading ? (
        <div className="rounded-lg border border-[#E2E8F0] bg-white p-8 text-center text-sm text-[#64748B]">
          Loading notifications...
        </div>
      ) : notifications.length === 0 ? (
        <Card>
          <CardContent className="flex flex-col items-center gap-2 p-10 text-center text-sm text-[#64748B]">
            <Bell className="h-8 w-8 text-[#94A3B8]" />
            <span>No notifications match the current filters.</span>
          </CardContent>
        </Card>
      ) : (
        <div className="space-y-3">
          {notifications.map((n) => (
            <Card
              key={n.id}
              className={n.is_read ? 'bg-white' : 'border-[#BFDBFE] bg-[#EFF6FF]/40'}
            >
              <CardContent className="flex flex-wrap items-start justify-between gap-4 p-4">
                <div className="min-w-0 flex-1 space-y-1.5">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="text-sm font-semibold text-[#142B4A]">{n.title}</span>
                    {!n.is_read && <Badge variant="info">Unread</Badge>}
                    {n.priority === 'HIGH' && <Badge variant="warning">Priority</Badge>}
                    <Badge variant="neutral">{n.category}</Badge>
                    <span className="text-[11px] text-[#94A3B8]">{n.notification_type}</span>
                  </div>
                  <p className="text-xs text-[#334155]">{n.message}</p>
                  <div className="flex flex-wrap items-center gap-3 text-[11px] text-[#64748B]">
                    <span>{new Date(n.created_at).toLocaleString()}</span>
                    {n.deliveries && n.deliveries.length > 0 && (
                      <span className="flex flex-wrap items-center gap-1">
                        Channels:{' '}
                        {n.deliveries.map((d) => (
                          <span
                            key={d.id}
                            className="rounded bg-[#F1F5F9] px-1.5 py-0.5 text-[10px] font-medium text-[#475569]"
                          >
                            {d.channel}: {d.status}
                          </span>
                        ))}
                      </span>
                    )}
                  </div>
                </div>

                <div className="flex items-center gap-2">
                  {n.action_url && (
                    <Button
                      type="button"
                      size="sm"
                      variant="outline"
                      onClick={() => {
                        if (!n.is_read) markReadMutation.mutate(n.id)
                        navigate(n.action_url!)
                      }}
                    >
                      Open
                      <ArrowRight className="ml-1 h-3.5 w-3.5" />
                    </Button>
                  )}
                  {!n.is_read && (
                    <Button
                      type="button"
                      size="sm"
                      variant="outline"
                      onClick={() => markReadMutation.mutate(n.id)}
                    >
                      <Check className="mr-1 h-3.5 w-3.5" />
                      Mark Read
                    </Button>
                  )}
                </div>
              </CardContent>
            </Card>
          ))}

          {totalPages > 1 && (
            <div className="flex items-center justify-between pt-2">
              <span className="text-xs text-[#64748B]">
                Page {page + 1} of {totalPages} ({total} total)
              </span>
              <div className="flex items-center gap-2">
                <Button
                  type="button"
                  size="sm"
                  variant="outline"
                  disabled={page === 0}
                  onClick={() => setPage((p) => Math.max(0, p - 1))}
                >
                  <ChevronLeft className="h-4 w-4" />
                  Previous
                </Button>
                <Button
                  type="button"
                  size="sm"
                  variant="outline"
                  disabled={page + 1 >= totalPages}
                  onClick={() => setPage((p) => p + 1)}
                >
                  Next
                  <ChevronRight className="h-4 w-4" />
                </Button>
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  )
}
