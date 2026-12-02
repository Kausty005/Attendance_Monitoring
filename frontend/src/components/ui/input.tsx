import * as React from 'react'
import { cn } from '@/lib/utils'

export const Input = React.forwardRef<
  HTMLInputElement,
  React.InputHTMLAttributes<HTMLInputElement>
>(({ className, ...props }, ref) => {
  return (
    <input
      ref={ref}
      className={cn(
        'flex h-10 w-full rounded-lg border border-[#D6CBBF] bg-white px-3 py-2 text-sm text-[#141413] placeholder:text-[#8C857B] focus:border-[#EA580C] focus:outline-none focus:ring-2 focus:ring-[#EA580C]/20 disabled:cursor-not-allowed disabled:bg-[#F5EFE6] disabled:opacity-60',
        className
      )}
      {...props}
    />
  )
})
Input.displayName = 'Input'
