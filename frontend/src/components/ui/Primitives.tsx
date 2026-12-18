import React from 'react'
import { AlertTriangle, Inbox, Loader2, X } from 'lucide-react'
import type { ColumnType } from '../../types'

export function Card({
  children,
  className = '',
}: {
  children: React.ReactNode
  className?: string
}) {
  return (
    <div
      className={`rounded-xl border border-[#303036] bg-[#141414] transition-colors ${className}`}
    >
      {children}
    </div>
  )
}

export function CardHeader({
  title,
  subtitle,
  action,
}: {
  title: string
  subtitle?: string
  action?: React.ReactNode
}) {
  return (
    <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#303036] px-5 py-4">
      <div>
        <h2 className="text-sm font-semibold text-white">{title}</h2>
        {subtitle && <p className="mt-0.5 text-xs text-[#A1A1AA]">{subtitle}</p>}
      </div>
      {action && <div className="flex items-center gap-2">{action}</div>}
    </div>
  )
}

export function Button({
  children,
  variant = 'secondary',
  size = 'md',
  className = '',
  ...props
}: React.ButtonHTMLAttributes<HTMLButtonElement> & {
  variant?: 'primary' | 'secondary' | 'ghost' | 'danger'
  size?: 'sm' | 'md'
}) {
  const base =
    'inline-flex items-center justify-center gap-2 rounded-lg font-medium transition-all focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#854DFF] focus-visible:ring-offset-2 focus-visible:ring-offset-[#080808] disabled:cursor-not-allowed disabled:opacity-50'
  const sizes = {
    sm: 'px-3 py-1.5 text-xs',
    md: 'px-4 py-2 text-sm',
  }[size]
  const variants = {
    primary: 'btn-purple text-white border border-[#854DFF]/60',
    secondary: 'bg-[#1C1C20] text-white border border-[#303036] hover:border-[#854DFF]/60 hover:bg-[#232329]',
    ghost: 'text-[#A1A1AA] hover:text-white hover:bg-[#1C1C20]',
    danger: 'bg-red-950/50 text-red-300 border border-red-800/60 hover:bg-red-900/50',
  }[variant]
  return (
    <button className={`${base} ${sizes} ${variants} ${className}`} {...props}>
      {children}
    </button>
  )
}

const TYPE_STYLES: Record<ColumnType, string> = {
  numeric: 'bg-[#854DFF]/15 text-[#B99CFF] border-[#854DFF]/40',
  categorical: 'bg-sky-500/15 text-sky-300 border-sky-500/35',
  datetime: 'bg-emerald-500/15 text-emerald-300 border-emerald-500/35',
  boolean: 'bg-amber-500/15 text-amber-300 border-amber-500/35',
  text: 'bg-zinc-500/15 text-zinc-300 border-zinc-500/35',
}

export function TypeBadge({ type }: { type: ColumnType | string }) {
  const style = TYPE_STYLES[type as ColumnType] || TYPE_STYLES.text
  return (
    <span
      className={`inline-flex items-center rounded-md border px-2 py-0.5 text-[11px] font-medium capitalize ${style}`}
    >
      {type}
    </span>
  )
}

export function Badge({
  children,
  tone = 'neutral',
}: {
  children: React.ReactNode
  tone?: 'neutral' | 'purple' | 'warning' | 'success' | 'danger'
}) {
  const styles = {
    neutral: 'bg-[#1C1C20] text-[#A1A1AA] border-[#303036]',
    purple: 'bg-[#854DFF]/15 text-[#B99CFF] border-[#854DFF]/40',
    warning: 'bg-amber-500/15 text-amber-300 border-amber-500/40',
    success: 'bg-emerald-500/15 text-emerald-300 border-emerald-500/40',
    danger: 'bg-red-500/15 text-red-300 border-red-500/40',
  }[tone]
  return (
    <span className={`inline-flex items-center gap-1 rounded-md border px-2 py-0.5 text-xs font-medium ${styles}`}>
      {children}
    </span>
  )
}

export function LoadingState({ message = 'Analyzing dataset...' }: { message?: string }) {
  return (
    <div className="flex flex-col items-center justify-center gap-3 rounded-xl border border-[#303036] bg-[#141414] py-16 text-center">
      <Loader2 className="h-7 w-7 animate-spin text-[#854DFF]" />
      <p className="text-sm text-[#A1A1AA]">{message}</p>
    </div>
  )
}

export function EmptyState({
  title,
  description,
  action,
  icon,
}: {
  title: string
  description: string
  action?: React.ReactNode
  icon?: React.ReactNode
}) {
  return (
    <div className="flex flex-col items-center justify-center gap-3 rounded-xl border border-dashed border-[#303036] bg-[#141414]/80 px-6 py-14 text-center">
      <div className="flex h-11 w-11 items-center justify-center rounded-full bg-[#1C1C20] text-[#B99CFF]">
        {icon || <Inbox className="h-5 w-5" />}
      </div>
      <div>
        <h3 className="text-sm font-semibold text-white">{title}</h3>
        <p className="mt-1 max-w-md text-xs text-[#A1A1AA]">{description}</p>
      </div>
      {action && <div className="mt-2">{action}</div>}
    </div>
  )
}

export function ErrorBanner({
  message,
  onDismiss,
}: {
  message: string
  onDismiss?: () => void
}) {
  return (
    <div
      role="alert"
      className="flex items-start justify-between gap-3 rounded-xl border border-red-500/40 bg-red-950/35 px-4 py-3 text-sm text-red-200"
    >
      <div className="flex items-start gap-2.5">
        <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-red-400" />
        <span>{message}</span>
      </div>
      {onDismiss && (
        <button
          onClick={onDismiss}
          aria-label="Dismiss error"
          className="rounded p-0.5 text-red-300 hover:bg-red-900/40"
        >
          <X className="h-4 w-4" />
        </button>
      )}
    </div>
  )
}

export function Modal({
  open,
  onClose,
  title,
  subtitle,
  children,
  maxWidth = 'max-w-2xl',
}: {
  open: boolean
  onClose: () => void
  title: string
  subtitle?: string
  children: React.ReactNode
  maxWidth?: string
}) {
  if (!open) return null
  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/75 p-4 backdrop-blur-sm"
      role="dialog"
      aria-modal="true"
      aria-label={title}
    >
      <div
        className={`w-full ${maxWidth} max-h-[90vh] overflow-y-auto rounded-2xl border border-[#303036] bg-[#141414] shadow-2xl shadow-purple-950/20`}
      >
        <div className="flex items-start justify-between border-b border-[#303036] px-6 py-4">
          <div>
            <h2 className="text-base font-semibold text-white">{title}</h2>
            {subtitle && <p className="mt-0.5 text-xs text-[#A1A1AA]">{subtitle}</p>}
          </div>
          <button
            onClick={onClose}
            aria-label="Close dialog"
            className="rounded-lg p-1.5 text-[#A1A1AA] hover:bg-[#1C1C20] hover:text-white focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#854DFF]"
          >
            <X className="h-4 w-4" />
          </button>
        </div>
        <div className="p-6">{children}</div>
      </div>
    </div>
  )
}

export const selectClass =
  'rounded-lg border border-[#303036] bg-[#1C1C20] px-3 py-2 text-sm text-white focus:border-[#854DFF] focus:outline-none focus:ring-1 focus:ring-[#854DFF]'

export const inputClass =
  'rounded-lg border border-[#303036] bg-[#1C1C20] px-3 py-2 text-sm text-white placeholder-[#71717A] focus:border-[#854DFF] focus:outline-none focus:ring-1 focus:ring-[#854DFF]'
