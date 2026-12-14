import React from 'react';

interface LogoProps {
  variant?: 'wordmark' | 'compact' | 'light';
  className?: string;
}

export function CropCartMark({ className = 'w-9 h-9' }: { className?: string }) {
  return (
    <svg
      viewBox="0 0 64 64"
      fill="none"
      className={className}
      aria-hidden="true"
      focusable="false"
    >
      <rect width="64" height="64" rx="16" fill="#1E5B42" />
      <path
        d="M14 20h7l5.2 21.5a3 3 0 0 0 2.92 2.3h16.5a3 3 0 0 0 2.9-2.25L52 27H25"
        stroke="#FFFFFF"
        strokeWidth="3.4"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
      <path
        d="M29 29c4.5-8.5 14-12.5 19-11-1 6.5-5.5 12-13.5 13-2.4.3-4.2-.7-5.5-2Z"
        fill="#66A878"
      />
      <path
        d="M31 28c4-3 9-5 14.5-6.5"
        stroke="#E9BE58"
        strokeWidth="2.2"
        strokeLinecap="round"
      />
      <circle cx="29" cy="50" r="3.4" fill="#E9BE58" />
      <circle cx="44" cy="50" r="3.4" fill="#E9BE58" />
    </svg>
  );
}

export function CropCartLogo({ variant = 'wordmark', className = '' }: LogoProps) {
  if (variant === 'compact') {
    return <CropCartMark className={`w-9 h-9 ${className}`} />;
  }

  const textColor = variant === 'light' ? 'text-white' : 'text-cc-primary';
  const subColor = variant === 'light' ? 'text-white/80' : 'text-cc-muted';

  return (
    <span className={`inline-flex items-center gap-2.5 ${className}`}>
      <CropCartMark className="w-9 h-9 shrink-0 shadow-sm" />
      <span className="flex flex-col leading-none">
        <span className={`font-display text-lg font-extrabold tracking-tight ${textColor}`}>
          Crop<span className={variant === 'light' ? 'text-cc-accent' : 'text-cc-secondary'}>Cart</span>
        </span>
        <span className={`text-[10px] font-medium tracking-wide ${subColor}`}>
          Fresh from Farms
        </span>
      </span>
    </span>
  );
}

export function CropCartLoadingScreen({ label = 'Loading CropCart...' }: { label?: string }) {
  return (
    <div
      className="min-h-screen bg-cc-bg flex flex-col items-center justify-center p-6"
      role="status"
      aria-live="polite"
    >
      <CropCartMark className="w-14 h-14 animate-pulse shadow-elevated" />
      <p className="mt-4 font-display text-base font-bold text-cc-primary">CropCart</p>
      <p className="mt-1 text-sm text-cc-muted">{label}</p>
    </div>
  );
}
