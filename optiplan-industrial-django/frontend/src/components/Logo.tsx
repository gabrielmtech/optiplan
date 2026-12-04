import { useId } from "react";

interface LogoProps {
  size?: number;
  showWordmark?: boolean;
}

/** Marca do OptiPlan: hexágono industrial com anel de capacidade e uma trajetória otimizada. */
export function LogoMark({ size = 40 }: { size?: number }) {
  const gradientId = useId();
  return (
    <svg width={size} height={size} viewBox="0 0 40 40" role="img" aria-label="OptiPlan" focusable="false">
      <defs>
        <linearGradient id={gradientId} x1="0" y1="0" x2="1" y2="1">
          <stop offset="0" stopColor="#14b8a6" />
          <stop offset="1" stopColor="#22d3ee" />
        </linearGradient>
      </defs>
      <path d="M20 2 36 11v18L20 38 4 29V11z" fill="#0b2239" stroke={`url(#${gradientId})`} strokeWidth="2" strokeLinejoin="round" />
      <circle cx="20" cy="20" r="7.5" fill="none" stroke={`url(#${gradientId})`} strokeWidth="2.4" />
      <path d="M14.5 26.5 18.5 21.5 22 23.5 27 15.5" fill="none" stroke="#fff" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
      <circle cx="27" cy="15.5" r="1.9" fill="#fff" />
    </svg>
  );
}

export function Logo({ size = 40, showWordmark = true }: LogoProps) {
  return (
    <div className="logo">
      <LogoMark size={size} />
      {showWordmark && (
        <div className="logo__text">
          <span className="logo__name">OptiPlan</span>
          <span className="logo__tagline">Industrial Intelligence Platform</span>
        </div>
      )}
    </div>
  );
}
