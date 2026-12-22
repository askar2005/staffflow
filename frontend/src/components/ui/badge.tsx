import * as React from 'react'
import { cva, type VariantProps } from 'class-variance-authority'
import { cn } from '@/lib/utils'

const badgeVariants = cva(
  'inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-xs font-medium ring-1 ring-inset',
  {
    variants: {
      variant: {
        neutral: 'bg-[#F8FAFC] text-[#475569] ring-[#CBD5E1]',
        info: 'bg-[#EFF6FF] text-[#1D4ED8] ring-[#BFDBFE]',
        success: 'bg-[#F0FDF4] text-[#15803D] ring-[#BBF7D0]',
        warning: 'bg-[#FFFBEB] text-[#B45309] ring-[#FDE68A]',
        error: 'bg-[#FEF2F2] text-[#B91C1C] ring-[#FECACA]',
        navy: 'bg-[#142B4A]/10 text-[#142B4A] ring-[#142B4A]/20',
      },
    },
    defaultVariants: {
      variant: 'neutral',
    },
  }
)

export interface BadgeProps
  extends React.HTMLAttributes<HTMLSpanElement>,
    VariantProps<typeof badgeVariants> {}

export function Badge({ className, variant, ...props }: BadgeProps) {
  return <span className={cn(badgeVariants({ variant }), className)} {...props} />
}
