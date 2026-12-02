import * as React from 'react'
import { cva, type VariantProps } from 'class-variance-authority'
import { cn } from '@/lib/utils'

const badgeVariants = cva(
  'inline-flex items-center gap-1 rounded-full border px-2.5 py-0.5 text-xs font-medium transition-colors',
  {
    variants: {
      variant: {
        default: 'border-[#E6DDD1] bg-[#FAF7F2] text-[#141413]',
        orange: 'border-[#FED7AA] bg-[#FFF4EC] text-[#C2410C]',
        dark: 'border-[#141413] bg-[#141413] text-white',
        success: 'border-[#BBF7D0] bg-[#ECFDF5] text-[#15803D]',
        warning: 'border-[#FDE68A] bg-[#FFFBEB] text-[#B45309]',
        danger: 'border-[#FECACA] bg-[#FEF2F2] text-[#B91C1C]',
        muted: 'border-[#E6DDD1] bg-[#F5EFE6] text-[#5C5852]',
      },
    },
    defaultVariants: {
      variant: 'default',
    },
  }
)

export interface BadgeProps
  extends React.HTMLAttributes<HTMLSpanElement>,
    VariantProps<typeof badgeVariants> {}

export function Badge({ className, variant, ...props }: BadgeProps) {
  return (
    <span className={cn(badgeVariants({ variant }), className)} {...props} />
  )
}
