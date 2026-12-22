import { useCallback, useState, type ReactNode } from 'react'
import { AlertCircle, CheckCircle2, Info, TriangleAlert, X } from 'lucide-react'
import {
  ToastContext,
  type ToastItem,
  type ToastVariant,
} from '@/components/ui/use-toast'
import { cn } from '@/lib/utils'

const variantStyles: Record<ToastVariant, string> = {
  success: 'border-[#BBF7D0] bg-white text-[#172033]',
  error: 'border-[#FECACA] bg-white text-[#172033]',
  warning: 'border-[#FDE68A] bg-white text-[#172033]',
  info: 'border-[#BFDBFE] bg-white text-[#172033]',
}

const variantIcons: Record<ToastVariant, ReactNode> = {
  success: <CheckCircle2 className="h-4 w-4 shrink-0 text-[#16A34A]" />,
  error: <AlertCircle className="h-4 w-4 shrink-0 text-[#DC2626]" />,
  warning: <TriangleAlert className="h-4 w-4 shrink-0 text-[#D97706]" />,
  info: <Info className="h-4 w-4 shrink-0 text-[#2563EB]" />,
}

export function ToastProvider({ children }: { children: ReactNode }) {
  const [toasts, setToasts] = useState<ToastItem[]>([])

  const dismissToast = useCallback((id: string) => {
    setToasts((prev) => prev.filter((item) => item.id !== id))
  }, [])

  const showToast = useCallback(
    (toast: Omit<ToastItem, 'id'>) => {
      const id = `${Date.now()}-${Math.random().toString(36).slice(2, 8)}`
      setToasts((prev) => [...prev, { ...toast, id }])
      window.setTimeout(() => {
        dismissToast(id)
      }, 4500)
    },
    [dismissToast]
  )

  return (
    <ToastContext.Provider value={{ showToast }}>
      {children}
      <div
        aria-live="polite"
        className="pointer-events-none fixed right-4 top-4 z-[60] flex w-full max-w-sm flex-col gap-2"
      >
        {toasts.map((item) => (
          <div
            key={item.id}
            className={cn(
              'pointer-events-auto flex items-start gap-3 rounded-xl border p-3.5 shadow-lg',
              variantStyles[item.variant]
            )}
          >
            <div className="mt-0.5">{variantIcons[item.variant]}</div>
            <div className="min-w-0 flex-1">
              <p className="text-sm font-semibold text-[#172033]">{item.title}</p>
              {item.description && (
                <p className="mt-0.5 text-xs text-[#64748B]">{item.description}</p>
              )}
            </div>
            <button
              type="button"
              onClick={() => dismissToast(item.id)}
              className="rounded p-1 text-[#94A3B8] hover:bg-[#F1F5F9] hover:text-[#172033] cursor-pointer"
              aria-label="Dismiss notification"
            >
              <X className="h-3.5 w-3.5" />
            </button>
          </div>
        ))}
      </div>
    </ToastContext.Provider>
  )
}
