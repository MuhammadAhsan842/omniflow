/**
 * Button — Design System v1.0 primitive.
 *
 * Consumes ONLY token utilities introduced in @theme inline (see
 * app/globals.css) and the v1.0 token variables (styles/design-tokens.css).
 * No raw hex, no arbitrary px, no hand-tuned hover colors. Variants and
 * sizes are CVA-driven so the surface stays auditable.
 *
 * Heights resolve through --button-h / --button-h-sm / --button-h-lg, so
 * wrapping a region in `data-density="comfortable"` rescales the button
 * without prop changes.
 */
'use client'

import * as React from 'react'
import { Slot } from '@radix-ui/react-slot'
import { cva, type VariantProps } from 'class-variance-authority'

import { cn } from '@/lib/cn'

const buttonVariants = cva(
  [
    'inline-flex items-center justify-center gap-2 whitespace-nowrap select-none',
    'rounded-ds-md font-medium',
    'transition-colors duration-ds-fast ease-ds-out',
    'outline-none focus-visible:ring-2 focus-visible:ring-border-focus focus-visible:ring-offset-0',
    'disabled:pointer-events-none disabled:opacity-45',
    "[&_svg]:size-[14px] [&_svg]:shrink-0 [&_svg]:pointer-events-none",
  ].join(' '),
  {
    variants: {
      variant: {
        primary:
          'bg-primary text-primary-foreground hover:bg-brand-hover',
        secondary:
          'bg-surface-2 text-fg-primary border border-border-default hover:bg-surface-3 hover:border-border-strong',
        outline:
          'bg-transparent text-fg-secondary border border-border-default hover:text-fg-primary hover:border-border-strong',
        ghost:
          'bg-transparent text-fg-secondary hover:bg-surface-2 hover:text-fg-primary',
        destructive:
          'bg-destructive-muted text-destructive border border-destructive/30 hover:bg-destructive/15',
        link:
          'bg-transparent text-fg-secondary underline-offset-4 hover:underline hover:text-fg-primary',
      },
      size: {
        sm: 'h-button-sm px-3 text-ds-sm',
        md: 'h-button px-4 text-ds-base',
        lg: 'h-button-lg px-6 text-ds-md',
        icon: 'h-button w-button p-0',
      },
    },
    defaultVariants: {
      variant: 'primary',
      size: 'md',
    },
  }
)

export interface ButtonProps
  extends Omit<React.ButtonHTMLAttributes<HTMLButtonElement>, 'color'>,
    VariantProps<typeof buttonVariants> {
  /** Render as a child element (e.g. <Link>) via Radix Slot. */
  asChild?: boolean
  /** Optional leading icon. */
  iconLeft?: React.ReactNode
  /** Optional trailing icon. */
  iconRight?: React.ReactNode
}

export const Button = React.forwardRef<HTMLButtonElement, ButtonProps>(
  ({ className, variant, size, asChild = false, type = 'button', iconLeft, iconRight, children, ...props }, ref) => {
    const Comp = asChild ? Slot : 'button'
    return (
      <Comp
        ref={ref}
        type={asChild ? undefined : type}
        className={cn(buttonVariants({ variant, size }), className)}
        {...props}
      >
        {iconLeft}
        {children}
        {iconRight}
      </Comp>
    )
  }
)
Button.displayName = 'Button'

export { buttonVariants }
