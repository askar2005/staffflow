import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import {
  AlertTriangle,
  Bell,
  Clock,
  RefreshCw,
  RotateCcw,
  Send,
  Server,
} from 'lucide-react'
import { PageHeader } from '@/components/common/PageHeader'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { useToast } from '@/components/ui/use-toast'
import { notificationService } from '@/services/notificationService'

export function HodNotificationDashboardPage() {
  const queryClient = useQueryClient()
  const { showToast } = useToast()

  const { data: dashboard, isLoading } = useQuery({
    queryKey: ['hod-notification-dashboard'],
    queryFn: () => notificationService.getHodDashboard(),
    refetchInterval: 25_000,
  })

  const reconcileMutation = useMutation({
    mutationFn: () => notificationService.reconcileReminders({ dispatch_due: true }),
    onSuccess: (res) => {
      queryClient.invalidateQueries({ queryKey: ['hod-notification-dashboard'] })
      showToast({
        title: 'Reminders Reconciled',
        description: `Created ${res.scheduled_created}, cancelled ${res.cancelled_obsolete}, dispatched ${res.dispatched_now}, skipped late ${res.skipped_late}.`,
        variant: 'success',
      })
    },
  })

  const retryMutation = useMutation({
    mutationFn: (deliveryId: string) => notificationService.retryDelivery(deliveryId),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['hod-notification-dashboard'] })
      showToast({
        title: 'Retry Attempted',
        description: 'Delivery retry executed.',
        variant: 'info',
      })
    },
  })

  if (isLoading || !dashboard) {
    return (
      <div className="rounded-lg border border-[#E2E8F0] bg-white p-8 text-center text-sm text-[#64748B]">
        Loading notification monitoring dashboard...
      </div>
    )
  }

  const { stats, reminder_summary: rem, recent_alerts, failed_deliveries, upcoming_reminders } =
    dashboard

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <PageHeader
          title="Notification & Reminder Monitor"
          description={`Live tracking for 5-minute class reminders (${rem.college_timezone}), outbox processing, and delivery retries.`}
        />
        <Button
          type="button"
          variant="primary"
          size="sm"
          disabled={reconcileMutation.isPending}
          onClick={() => reconcileMutation.mutate()}
        >
          <RefreshCw
            className={`mr-1.5 h-4 w-4 ${reconcileMutation.isPending ? 'animate-spin' : ''}`}
          />
          Reconcile Today's Reminders
        </Button>
      </div>

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Card>
          <CardContent className="flex items-center justify-between p-4">
            <div>
              <p className="text-xs text-[#64748B]">Pending 5-Min Reminders</p>
              <p className="mt-1 text-2xl font-bold text-[#142B4A]">{rem.pending_count}</p>
            </div>
            <Clock className="h-7 w-7 text-[#2563EB]" />
          </CardContent>
        </Card>
        <Card>
          <CardContent className="flex items-center justify-between p-4">
            <div>
              <p className="text-xs text-[#64748B]">Sent Reminders</p>
              <p className="mt-1 text-2xl font-bold text-[#16A34A]">{rem.sent_count}</p>
            </div>
            <Send className="h-7 w-7 text-[#16A34A]" />
          </CardContent>
        </Card>
        <Card>
          <CardContent className="flex items-center justify-between p-4">
            <div>
              <p className="text-xs text-[#64748B]">Total Persisted Alerts</p>
              <p className="mt-1 text-2xl font-bold text-[#142B4A]">{stats.total_notifications}</p>
            </div>
            <Bell className="h-7 w-7 text-[#7C3AED]" />
          </CardContent>
        </Card>
        <Card>
          <CardContent className="flex items-center justify-between p-4">
            <div>
              <p className="text-xs text-[#64748B]">Failed / Dead-Letter</p>
              <p className="mt-1 text-2xl font-bold text-[#DC2626]">
                {failed_deliveries.length}
              </p>
            </div>
            <AlertTriangle className="h-7 w-7 text-[#DC2626]" />
          </CardContent>
        </Card>
      </div>

      <Card>
        <CardContent className="flex flex-wrap items-center gap-3 p-4 text-xs">
          <span className="flex items-center gap-1.5 font-semibold text-[#142B4A]">
            <Server className="h-4 w-4 text-[#2563EB]" />
            Scheduler & Channels:
          </span>
          <Badge variant={rem.embedded_scheduler_enabled ? 'success' : 'neutral'}>
            Embedded Scheduler: {rem.embedded_scheduler_enabled ? 'Running' : 'Off'}
          </Badge>
          <Badge variant={rem.redis_reachable ? 'success' : 'warning'}>
            Redis Broker: {rem.redis_reachable ? 'Connected' : 'Offline (DB Fallback Active)'}
          </Badge>
          <Badge variant="info">Lead: {rem.lead_minutes} min</Badge>
          <Badge variant="neutral">Skipped Late: {rem.skipped_count}</Badge>
          <Badge variant="neutral">Cancelled: {rem.cancelled_count}</Badge>
        </CardContent>
      </Card>

      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle className="text-base text-[#142B4A]">
              Upcoming Scheduled Reminders ({upcoming_reminders.length})
            </CardTitle>
          </CardHeader>
          <CardContent>
            {upcoming_reminders.length === 0 ? (
              <p className="text-xs text-[#64748B]">
                No pending reminders scheduled for the current window.
              </p>
            ) : (
              <div className="max-h-72 divide-y divide-[#F1F5F9] overflow-y-auto">
                {upcoming_reminders.map((r) => (
                  <div key={r.id} className="flex items-center justify-between py-2.5 text-xs">
                    <div>
                      <p className="font-medium text-[#142B4A]">
                        {r.recipient_role} {r.is_substitute ? '(Substitute)' : ''}
                      </p>
                      <p className="text-[#64748B]">
                        Date: {r.occurrence_date} • Trigger:{' '}
                        {new Date(r.scheduled_for).toLocaleTimeString()}
                      </p>
                    </div>
                    <Badge variant="info">{r.status}</Badge>
                  </div>
                ))}
              </div>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="text-base text-[#142B4A]">
              Failed Deliveries & Retries ({failed_deliveries.length})
            </CardTitle>
          </CardHeader>
          <CardContent>
            {failed_deliveries.length === 0 ? (
              <p className="text-xs text-[#16A34A]">
                All notification deliveries are healthy with zero pending failures.
              </p>
            ) : (
              <div className="max-h-72 divide-y divide-[#F1F5F9] overflow-y-auto">
                {failed_deliveries.map((f) => (
                  <div
                    key={f.delivery_id}
                    className="flex items-center justify-between gap-2 py-2.5 text-xs"
                  >
                    <div className="min-w-0 flex-1">
                      <p className="truncate font-medium text-[#142B4A]">
                        {f.notification_title}
                      </p>
                      <p className="truncate text-[#DC2626]">
                        {f.channel} • {f.status} ({f.attempt_count}/{f.max_attempts}):{' '}
                        {f.failure_reason}
                      </p>
                    </div>
                    <Button
                      type="button"
                      size="sm"
                      variant="outline"
                      onClick={() => retryMutation.mutate(f.delivery_id)}
                    >
                      <RotateCcw className="mr-1 h-3 w-3" />
                      Retry
                    </Button>
                  </div>
                ))}
              </div>
            )}
          </CardContent>
        </Card>
      </div>

      <Card>
        <CardHeader>
          <CardTitle className="text-base text-[#142B4A]">
            Recent Institutional Alerts ({recent_alerts.length})
          </CardTitle>
        </CardHeader>
        <CardContent>
          {recent_alerts.length === 0 ? (
            <p className="text-xs text-[#64748B]">No notifications recorded yet.</p>
          ) : (
            <div className="divide-y divide-[#F1F5F9]">
              {recent_alerts.slice(0, 10).map((a) => (
                <div key={a.id} className="flex flex-wrap items-center justify-between gap-2 py-2.5 text-xs">
                  <div className="min-w-0 flex-1">
                    <div className="flex items-center gap-2">
                      <span className="font-semibold text-[#142B4A]">{a.title}</span>
                      <Badge variant="neutral">{a.category}</Badge>
                    </div>
                    <p className="truncate text-[#475569]">{a.message}</p>
                  </div>
                  <span className="text-[11px] text-[#94A3B8]">
                    {new Date(a.created_at).toLocaleString()}
                  </span>
                </div>
              ))}
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  )
}
