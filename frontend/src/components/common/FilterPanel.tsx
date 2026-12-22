import type { ReactNode } from 'react'
import { Filter, RotateCcw } from 'lucide-react'
import { Button } from '@/components/ui/button'

interface FilterPanelProps {
  children: ReactNode
  onReset?: () => void
  hasActiveFilters?: boolean
}

export function FilterPanel({ children, onReset, hasActiveFilters }: FilterPanelProps) {
  return (
    <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-[#E2E8F0] bg-white px-4 py-3 shadow-[0_1px_2px_rgba(15,23,42,0.03)]">
      <div className="flex flex-1 flex-wrap items-center gap-3">
        <div className="hidden items-center gap-1.5 text-xs font-medium text-[#64748B] md:flex">
          <Filter className="h-3.5 w-3.5" />
          <span>Filters</span>
        </div>
        {children}
      </div>
      {onReset && hasActiveFilters && (
        <Button variant="ghost" size="sm" onClick={onReset}>
          <RotateCcw className="h-3.5 w-3.5" />
          Reset
        </Button>
      )}
    </div>
  )
}
