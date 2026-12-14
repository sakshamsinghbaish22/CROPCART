import React from 'react';
import { AlertTriangle, Loader2, X } from 'lucide-react';

interface ButtonProps extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: 'primary' | 'secondary' | 'accent' | 'outline' | 'ghost' | 'danger';
  size?: 'sm' | 'md' | 'lg';
  loading?: boolean;
}

export function Button({
  variant = 'primary',
  size = 'md',
  loading = false,
  className = '',
  children,
  disabled,
  ...props
}: ButtonProps) {
  const base =
    'inline-flex items-center justify-center gap-2 font-semibold rounded-xl transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cc-primary focus-visible:ring-offset-2 disabled:opacity-50 disabled:cursor-not-allowed';

  const variants: Record<string, string> = {
    primary: 'bg-cc-primary text-white hover:bg-cc-primary-dark shadow-sm',
    secondary: 'bg-cc-secondary text-white hover:bg-cc-primary',
    accent: 'bg-cc-accent text-cc-text hover:brightness-95',
    outline: 'border border-cc-border bg-white text-cc-text hover:bg-cc-soft',
    ghost: 'text-cc-text hover:bg-cc-soft',
    danger: 'bg-red-600 text-white hover:bg-red-700',
  };

  const sizes: Record<string, string> = {
    sm: 'px-3.5 py-2 text-xs min-h-[38px]',
    md: 'px-4 py-2.5 text-sm min-h-[44px]',
    lg: 'px-6 py-3 text-base min-h-[48px]',
  };

  return (
    <button
      className={`${base} ${variants[variant]} ${sizes[size]} ${className}`}
      disabled={disabled || loading}
      {...props}
    >
      {loading && <Loader2 className="w-4 h-4 animate-spin" aria-hidden="true" />}
      {children}
    </button>
  );
}

export function Card({
  className = '',
  children,
}: {
  className?: string;
  children: React.ReactNode;
}) {
  return (
    <div className={`bg-cc-surface rounded-2xl border border-cc-border shadow-card ${className}`}>
      {children}
    </div>
  );
}

type BadgeTone = 'green' | 'yellow' | 'red' | 'gray' | 'blue';

export function Badge({
  tone = 'gray',
  children,
  className = '',
}: {
  tone?: BadgeTone;
  children: React.ReactNode;
  className?: string;
}) {
  const tones: Record<BadgeTone, string> = {
    green: 'bg-emerald-50 text-emerald-800 border-emerald-200',
    yellow: 'bg-amber-50 text-amber-900 border-amber-200',
    red: 'bg-red-50 text-red-800 border-red-200',
    gray: 'bg-stone-100 text-cc-text border-cc-border',
    blue: 'bg-sky-50 text-sky-800 border-sky-200',
  };
  return (
    <span
      className={`inline-flex items-center gap-1 rounded-full border px-2.5 py-0.5 text-xs font-semibold ${tones[tone]} ${className}`}
    >
      {children}
    </span>
  );
}

export function StatusBadge({ status }: { status: string }) {
  const s = status.toLowerCase();
  let tone: BadgeTone = 'gray';
  if (['verified', 'active', 'paid', 'completed', 'delivered', 'resolved', 'processed', 'demo_settled', 'approved'].includes(s)) {
    tone = 'green';
  } else if (['pending', 'pending_acceptance', 'pending_moderation', 'processing', 'accepted', 'ready_for_pickup', 'out_for_delivery', 'in_progress', 'under_review', 'scheduled'].includes(s)) {
    tone = 'yellow';
  } else if (['rejected', 'cancelled', 'failed', 'suspended', 'disputed', 'sold_out', 'open'].includes(s)) {
    tone = 'red';
  }
  return <Badge tone={tone}>{status.replace(/_/g, ' ').replace(/\b\w/g, (c) => c.toUpperCase())}</Badge>;
}

export function GradeBadge({ grade }: { grade?: string | null }) {
  if (!grade) return null;
  const tone: BadgeTone = grade === 'A' ? 'green' : grade === 'B' ? 'yellow' : 'red';
  return <Badge tone={tone}>Grade {grade}</Badge>;
}

export function Skeleton({ className = 'h-6 w-full' }: { className?: string }) {
  return <div className={`animate-pulse rounded-xl bg-cc-soft ${className}`} aria-hidden="true" />;
}

export function EmptyState({
  icon,
  title,
  description,
  action,
}: {
  icon?: React.ReactNode;
  title: string;
  description: string;
  action?: React.ReactNode;
}) {
  return (
    <Card className="p-8 md:p-12 text-center flex flex-col items-center justify-center">
      {icon && (
        <div className="w-12 h-12 rounded-2xl bg-cc-soft text-cc-primary flex items-center justify-center mb-4">
          {icon}
        </div>
      )}
      <h3 className="font-display text-lg font-bold text-cc-text">{title}</h3>
      <p className="mt-1.5 max-w-md text-sm text-cc-muted leading-relaxed">{description}</p>
      {action && <div className="mt-5">{action}</div>}
    </Card>
  );
}

export function ErrorState({
  title = 'Something went wrong',
  message,
  onRetry,
}: {
  title?: string;
  message: string;
  onRetry?: () => void;
}) {
  return (
    <Card className="p-6 border-red-200 bg-red-50/50">
      <div className="flex items-start gap-3">
        <AlertTriangle className="w-5 h-5 text-red-600 shrink-0 mt-0.5" />
        <div className="flex-1">
          <h3 className="font-display text-base font-bold text-red-900">{title}</h3>
          <p className="mt-1 text-sm text-red-800">{message}</p>
          {onRetry && (
            <Button variant="outline" size="sm" onClick={onRetry} className="mt-3">
              Try Again
            </Button>
          )}
        </div>
      </div>
    </Card>
  );
}

export function Modal({
  open,
  onClose,
  title,
  children,
}: {
  open: boolean;
  onClose: () => void;
  title: string;
  children: React.ReactNode;
}) {
  if (!open) return null;
  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/45 p-4 backdrop-blur-[2px]"
      role="dialog"
      aria-modal="true"
      aria-label={title}
    >
      <div className="bg-white rounded-2xl border border-cc-border shadow-elevated max-w-lg w-full max-h-[90vh] overflow-y-auto p-6">
        <div className="flex items-center justify-between gap-4 pb-3 border-b border-cc-border">
          <h2 className="font-display text-lg font-bold text-cc-text">{title}</h2>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close modal"
            className="min-w-[40px] min-h-[40px] rounded-xl flex items-center justify-center text-cc-muted hover:bg-cc-soft hover:text-cc-text"
          >
            <X className="w-5 h-5" />
          </button>
        </div>
        <div className="pt-4">{children}</div>
      </div>
    </div>
  );
}
