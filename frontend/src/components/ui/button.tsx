import * as React from 'react'
import { cva, type VariantProps } from 'class-variance-authority'
import { cn } from '@/lib/utils'

const buttonVariants = cva(
  'inline-flex items-center justify-center gap-2 whitespace-nowrap rounded-lg text-sm font-medium transition-colors duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#EA580C] focus-visible:ring-offset-2 focus-visible:ring-offset-[#FAF7F2] disabled:pointer-events-none disabled:opacity-50 cursor-pointer',
  {
    variants: {
      variant: {
        primary:
          'bg-[#EA580C] text-white border border-[#EA580C] hover:bg-[#C2410C] hover:border-[#C2410C] shadow-[0_1px_2px_rgba(20,20,19,0.08)]',
        dark:
          'bg-[#141413] text-white border border-[#141413] hover:bg-[#292524] shadow-[0_1px_2px_rgba(20,20,19,0.08)]',
        secondary:
          'bg-white text-[#141413] border border-[#DED4C6] hover:bg-[#F5EFE6] hover:border-[#CFC2B0]',
        outline:
          'border border-[#D6CBBF] bg-transparent text-[#141413] hover:bg-[#F3ECE3]',
        ghost:
          'bg-transparent text-[#5C5852] hover:text-[#141413] hover:bg-[#EFE7DC]',
        success:
          'bg-[#ECFDF5] text-[#15803D] border border-[#A7F3D0] hover:bg-[#D1FAE5]',
        warning:
          'bg-[#FFFBEB] text-[#B45309] border border-[#FDE68A] hover:bg-[#FEF3C7]',
        danger:
          'bg-[#FEF2F2] text-[#B91C1C] border border-[#FECACA] hover:bg-[#FEE2E2]',
      },
      size: {
        sm: 'h-8 px-3 text-xs',
        md: 'h-10 px-4 text-sm',
        lg: 'h-11 px-5 text-sm font-semibold',
        icon: 'h-9 w-9 p-0',
      },
    },
    defaultVariants: {
      variant: 'primary',
      size: 'md',
    },
  }
)

export interface ButtonProps
  extends React.ButtonHTMLAttributes<HTMLButtonElement>,
    VariantProps<typeof buttonVariants> {}

export const Button = React.forwardRef<HTMLButtonElement, ButtonProps>(
  ({ className, variant, size, ...props }, ref) => {
    return (
      <button
        ref={ref}
        className={cn(buttonVariants({ variant, size, className }))}
        {...props}
      />
    )
  }
)
Button.displayName = 'Button'
