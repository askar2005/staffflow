import { Badge } from '@/components/ui/badge'

export function StatusBadge({
  active,
  activeLabel = 'Active',
  inactiveLabel = 'Inactive',
}: {
  active: boolean
  activeLabel?: string
  inactiveLabel?: string
}) {
  return (
    <Badge variant={active ? 'success' : 'neutral'}>
      <span
        className={`h-1.5 w-1.5 rounded-full ${active ? 'bg-[#16A34A]' : 'bg-[#64748B]'}`}
      />
      {active ? activeLabel : inactiveLabel}
    </Badge>
  )
}
