import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Bell, Lock, Mail, Radio, ShieldCheck, Smartphone } from 'lucide-react'
import { PageHeader } from '@/components/common/PageHeader'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { useToast } from '@/components/ui/use-toast'
import { useAuth } from '@/context/auth-context'
import { notificationService } from '@/services/notificationService'
import type {
  InstitutionNotificationPolicyUpdate,
  NotificationPreferenceUpdate,
} from '@/types/api'

export function NotificationSettingsPage() {
  const queryClient = useQueryClient()
  const { showToast } = useToast()
  const { authData } = useAuth()
  const isHod = authData?.user.role === 'HOD'
  const [deviceLabel, setDeviceLabel] = useState('')
  const [pushToken, setPushToken] = useState('')

  const { data: prefs, isLoading } = useQuery({
    queryKey: ['notification-preferences'],
    queryFn: () => notificationService.getPreferences(),
  })

  const { data: policy } = useQuery({
    queryKey: ['institution-notification-policy'],
    queryFn: () => notificationService.getInstitutionPolicy(),
    enabled: isHod,
  })

  const { data: subscriptions = [] } = useQuery({
    queryKey: ['push-subscriptions'],
    queryFn: () => notificationService.listPushSubscriptions(),
  })

  const updatePrefsMutation = useMutation({
    mutationFn: (payload: NotificationPreferenceUpdate) =>
      notificationService.updatePreferences(payload),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['notification-preferences'] })
      showToast({
        title: 'Preferences Saved',
        description: 'Your notification preferences have been updated.',
        variant: 'success',
      })
    },
  })

  const updatePolicyMutation = useMutation({
    mutationFn: (payload: InstitutionNotificationPolicyUpdate) =>
      notificationService.updateInstitutionPolicy(payload),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['institution-notification-policy'] })
      queryClient.invalidateQueries({ queryKey: ['notification-preferences'] })
      showToast({
        title: 'Policy Updated',
        description: 'Institutional notification policy saved.',
        variant: 'success',
      })
    },
  })

  const subscribeMutation = useMutation({
    mutationFn: () =>
      notificationService.subscribePush({
        channel: 'FCM',
        endpoint_or_token: pushToken.trim(),
        device_label: deviceLabel.trim() || 'Browser / Device',
      }),
    onSuccess: () => {
      setPushToken('')
      setDeviceLabel('')
      queryClient.invalidateQueries({ queryKey: ['push-subscriptions'] })
      showToast({
        title: 'Device Registered',
        description: 'Push token registered.',
        variant: 'success',
      })
    },
  })

  if (isLoading || !prefs) {
    return (
      <div className="rounded-lg border border-[#E2E8F0] bg-white p-8 text-center text-sm text-[#64748B]">
        Loading notification preferences...
      </div>
    )
  }

  const caps = prefs.capabilities
  const mandatory = prefs.mandatory_alerts || {}

  return (
    <div className="space-y-6">
      <PageHeader
        title="Notification Preferences"
        description={`Configure delivery channels and alert categories. College timezone: ${caps?.college_timezone ?? 'Asia/Kolkata'}.`}
      />

      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle className="text-base text-[#142B4A]">Delivery Channels</CardTitle>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="flex items-center justify-between rounded-lg border border-[#E2E8F0] p-3">
              <div className="flex items-center gap-3">
                <Bell className="h-4 w-4 text-[#2563EB]" />
                <div>
                  <p className="text-sm font-medium text-[#142B4A]">In-App Notifications</p>
                  <p className="text-xs text-[#64748B]">
                    Always persisted in Notification Centre. Mandatory institutional alerts remain visible.
                  </p>
                </div>
              </div>
              <div className="flex items-center gap-2">
                <Badge variant="success">Active</Badge>
                <input
                  type="checkbox"
                  checked={prefs.in_app_enabled}
                  onChange={(e) =>
                    updatePrefsMutation.mutate({ in_app_enabled: e.target.checked })
                  }
                  className="h-4 w-4 accent-[#2563EB]"
                />
              </div>
            </div>

            <div className="flex items-center justify-between rounded-lg border border-[#E2E8F0] p-3">
              <div className="flex items-center gap-3">
                <Radio className="h-4 w-4 text-[#16A34A]" />
                <div>
                  <p className="text-sm font-medium text-[#142B4A]">Real-Time WebSocket</p>
                  <p className="text-xs text-[#64748B]">
                    Live browser updates while signed in; missed alerts sync automatically on reconnect.
                  </p>
                </div>
              </div>
              <Badge variant="success">Configured</Badge>
            </div>

            <div className="flex items-center justify-between rounded-lg border border-[#E2E8F0] p-3">
              <div className="flex items-center gap-3">
                <Smartphone className="h-4 w-4 text-[#7C3AED]" />
                <div>
                  <p className="text-sm font-medium text-[#142B4A]">Push Notifications (Web Push / FCM)</p>
                  <p className="text-xs text-[#64748B]">
                    {caps?.web_push || caps?.fcm
                      ? 'External push provider is configured on server.'
                      : 'Not configured on server (requires VAPID keys or FCM_SERVER_KEY).'}
                  </p>
                </div>
              </div>
              <div className="flex items-center gap-2">
                <Badge variant={caps?.web_push || caps?.fcm ? 'success' : 'neutral'}>
                  {caps?.web_push || caps?.fcm ? 'Configured' : 'Not Configured'}
                </Badge>
                <input
                  type="checkbox"
                  checked={prefs.push_enabled}
                  onChange={(e) =>
                    updatePrefsMutation.mutate({ push_enabled: e.target.checked })
                  }
                  className="h-4 w-4 accent-[#2563EB]"
                />
              </div>
            </div>

            <div className="flex items-center justify-between rounded-lg border border-[#E2E8F0] p-3">
              <div className="flex items-center gap-3">
                <Mail className="h-4 w-4 text-[#D97706]" />
                <div>
                  <p className="text-sm font-medium text-[#142B4A]">Email Notifications (SMTP)</p>
                  <p className="text-xs text-[#64748B]">
                    {caps?.email
                      ? 'SMTP email delivery is configured on server.'
                      : 'Not configured on server (requires SMTP_HOST and SMTP_FROM_EMAIL).'}
                  </p>
                </div>
              </div>
              <div className="flex items-center gap-2">
                <Badge variant={caps?.email ? 'success' : 'neutral'}>
                  {caps?.email ? 'Configured' : 'Not Configured'}
                </Badge>
                <input
                  type="checkbox"
                  checked={prefs.email_enabled}
                  onChange={(e) =>
                    updatePrefsMutation.mutate({ email_enabled: e.target.checked })
                  }
                  className="h-4 w-4 accent-[#2563EB]"
                />
              </div>
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="text-base text-[#142B4A]">Alert Categories & Policy</CardTitle>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="flex items-center justify-between rounded-lg border border-[#E2E8F0] p-3">
              <div>
                <p className="text-sm font-medium text-[#142B4A]">5-Minute Class Reminders</p>
                <p className="text-xs text-[#64748B]">
                  Automated reminders 5 minutes before scheduled classes (optional).
                </p>
              </div>
              <input
                type="checkbox"
                checked={prefs.class_reminders_enabled}
                onChange={(e) =>
                  updatePrefsMutation.mutate({ class_reminders_enabled: e.target.checked })
                }
                className="h-4 w-4 accent-[#2563EB]"
              />
            </div>

            <div className="flex items-center justify-between rounded-lg border border-[#E2E8F0] p-3">
              <div>
                <div className="flex items-center gap-2">
                  <p className="text-sm font-medium text-[#142B4A]">Timetable Change Alerts</p>
                  {mandatory.timetable_changes && (
                    <Badge variant="info">
                      <Lock className="mr-1 h-3 w-3" />
                      Mandatory In-App
                    </Badge>
                  )}
                </div>
                <p className="text-xs text-[#64748B]">
                  Published versions, period/room changes, and cancellations.
                </p>
              </div>
              <input
                type="checkbox"
                checked={prefs.timetable_changes_enabled}
                onChange={(e) =>
                  updatePrefsMutation.mutate({ timetable_changes_enabled: e.target.checked })
                }
                className="h-4 w-4 accent-[#2563EB]"
              />
            </div>

            <div className="flex items-center justify-between rounded-lg border border-[#E2E8F0] p-3">
              <div>
                <div className="flex items-center gap-2">
                  <p className="text-sm font-medium text-[#142B4A]">Substitute Allocation Alerts</p>
                  {mandatory.substitute_alerts && (
                    <Badge variant="info">
                      <Lock className="mr-1 h-3 w-3" />
                      Mandatory In-App
                    </Badge>
                  )}
                </div>
                <p className="text-xs text-[#64748B]">
                  Substitute confirmations, replacements, and cancellations.
                </p>
              </div>
              <input
                type="checkbox"
                checked={prefs.substitute_alerts_enabled}
                onChange={(e) =>
                  updatePrefsMutation.mutate({ substitute_alerts_enabled: e.target.checked })
                }
                className="h-4 w-4 accent-[#2563EB]"
              />
            </div>

            <div className="flex items-center justify-between rounded-lg border border-[#E2E8F0] p-3">
              <div>
                <div className="flex items-center gap-2">
                  <p className="text-sm font-medium text-[#142B4A]">Leave Status Notifications</p>
                  {mandatory.leave_status && (
                    <Badge variant="info">
                      <Lock className="mr-1 h-3 w-3" />
                      Mandatory In-App
                    </Badge>
                  )}
                </div>
                <p className="text-xs text-[#64748B]">
                  Submissions, HOD approvals/rejections, and cancellation decisions.
                </p>
              </div>
              <input
                type="checkbox"
                checked={prefs.leave_status_enabled}
                onChange={(e) =>
                  updatePrefsMutation.mutate({ leave_status_enabled: e.target.checked })
                }
                className="h-4 w-4 accent-[#2563EB]"
              />
            </div>
          </CardContent>
        </Card>
      </div>

      {isHod && policy && (
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-base text-[#142B4A]">
              <ShieldCheck className="h-4 w-4 text-[#2563EB]" />
              HOD Institution-Wide Notification Policy
            </CardTitle>
          </CardHeader>
          <CardContent className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <div className="flex items-center justify-between rounded-lg border border-[#E2E8F0] p-3">
              <span className="text-xs font-medium text-[#142B4A]">
                Default Class Reminders
              </span>
              <input
                type="checkbox"
                checked={policy.default_class_reminders_enabled}
                onChange={(e) =>
                  updatePolicyMutation.mutate({
                    default_class_reminders_enabled: e.target.checked,
                  })
                }
                className="h-4 w-4 accent-[#2563EB]"
              />
            </div>
            <div className="flex items-center justify-between rounded-lg border border-[#E2E8F0] p-3">
              <span className="text-xs font-medium text-[#142B4A]">
                Mandatory Timetable Alerts
              </span>
              <input
                type="checkbox"
                checked={policy.mandatory_timetable_alerts}
                onChange={(e) =>
                  updatePolicyMutation.mutate({
                    mandatory_timetable_alerts: e.target.checked,
                  })
                }
                className="h-4 w-4 accent-[#2563EB]"
              />
            </div>
            <div className="flex items-center justify-between rounded-lg border border-[#E2E8F0] p-3">
              <span className="text-xs font-medium text-[#142B4A]">
                Mandatory Substitute Alerts
              </span>
              <input
                type="checkbox"
                checked={policy.mandatory_substitute_alerts}
                onChange={(e) =>
                  updatePolicyMutation.mutate({
                    mandatory_substitute_alerts: e.target.checked,
                  })
                }
                className="h-4 w-4 accent-[#2563EB]"
              />
            </div>
            <div className="flex items-center justify-between rounded-lg border border-[#E2E8F0] p-3">
              <span className="text-xs font-medium text-[#142B4A]">
                Mandatory Leave Alerts
              </span>
              <input
                type="checkbox"
                checked={policy.mandatory_leave_alerts}
                onChange={(e) =>
                  updatePolicyMutation.mutate({
                    mandatory_leave_alerts: e.target.checked,
                  })
                }
                className="h-4 w-4 accent-[#2563EB]"
              />
            </div>
          </CardContent>
        </Card>
      )}

      <Card>
        <CardHeader>
          <CardTitle className="text-base text-[#142B4A]">
            Registered Push Devices ({subscriptions.length})
          </CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="grid gap-3 sm:grid-cols-3">
            <div>
              <Label htmlFor="device-label">Device Label</Label>
              <Input
                id="device-label"
                value={deviceLabel}
                onChange={(e) => setDeviceLabel(e.target.value)}
                placeholder="e.g. Work Laptop / Android"
              />
            </div>
            <div className="sm:col-span-2">
              <Label htmlFor="push-token">FCM Device Token / Push Endpoint</Label>
              <div className="flex gap-2">
                <Input
                  id="push-token"
                  value={pushToken}
                  onChange={(e) => setPushToken(e.target.value)}
                  placeholder="Paste FCM token when push is configured"
                />
                <Button
                  type="button"
                  variant="primary"
                  disabled={pushToken.trim().length < 10 || subscribeMutation.isPending}
                  onClick={() => subscribeMutation.mutate()}
                >
                  Register
                </Button>
              </div>
            </div>
          </div>

          {subscriptions.length > 0 && (
            <div className="divide-y divide-[#F1F5F9] rounded-lg border border-[#E2E8F0]">
              {subscriptions.map((s) => (
                <div key={s.id} className="flex items-center justify-between px-3 py-2 text-xs">
                  <div>
                    <span className="font-semibold text-[#142B4A]">
                      {s.device_label || 'Registered Device'}
                    </span>{' '}
                    <Badge variant="neutral">{s.channel}</Badge>
                  </div>
                  <span className="text-[#64748B]">
                    Added {new Date(s.created_at).toLocaleDateString()}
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
