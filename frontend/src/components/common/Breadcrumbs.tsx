import { ChevronRight } from 'lucide-react'
import { Link } from 'react-router-dom'

export interface BreadcrumbItem {
  label: string
  to?: string
}

export function Breadcrumbs({ items }: { items: BreadcrumbItem[] }) {
  return (
    <nav aria-label="Breadcrumb" className="flex items-center gap-1.5 text-xs text-[#64748B]">
      {items.map((item, idx) => {
        const isLast = idx === items.length - 1
        return (
          <div key={`${item.label}-${idx}`} className="flex items-center gap-1.5">
            {idx > 0 && <ChevronRight className="h-3.5 w-3.5 text-[#94A3B8]" />}
            {item.to && !isLast ? (
              <Link
                to={item.to}
                className="font-medium text-[#64748B] transition-colors hover:text-[#142B4A]"
              >
                {item.label}
              </Link>
            ) : (
              <span className={isLast ? 'font-semibold text-[#172033]' : ''}>
                {item.label}
              </span>
            )}
          </div>
        )
      })}
    </nav>
  )
}
