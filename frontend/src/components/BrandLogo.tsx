import React from "react";

export function BrandLogo({
  dark = false,
  compact = false,
}: {
  dark?: boolean;
  compact?: boolean;
}) {
  return (
    <div className="inline-flex items-center gap-2.5 select-none">
      <svg
        width="34"
        height="34"
        viewBox="0 0 36 36"
        fill="none"
        xmlns="http://www.w3.org/2000/svg"
        aria-label="BenefitSync AI Logo"
      >
        <rect
          width="36"
          height="36"
          rx="9"
          fill={dark ? "#10B981" : "#0F172A"}
        />
        <path
          d="M11 14.5C11 12.567 12.567 11 14.5 11H21.5C23.433 11 25 12.567 25 14.5C25 16.433 23.433 18 21.5 18H14.5C12.567 18 11 19.567 11 21.5C11 23.433 12.567 25 14.5 25H23"
          stroke={dark ? "#0F172A" : "#10B981"}
          strokeWidth="2.6"
          strokeLinecap="round"
        />
        <circle cx="24" cy="25" r="2.2" fill={dark ? "#FFFFFF" : "#34D399"} />
        <path
          d="M15 14.5L17.2 16.7L21.5 12.4"
          stroke="#FFFFFF"
          strokeWidth="2.2"
          strokeLinecap="round"
          strokeLinejoin="round"
        />
      </svg>
      {!compact && (
        <div className="flex flex-col leading-none">
          <span
            className={`text-[17px] font-bold tracking-tight ${
              dark ? "text-white" : "text-slate-900"
            }`}
          >
            BenefitSync{" "}
            <span className="text-emerald-500 font-extrabold">AI</span>
          </span>
          <span
            className={`text-[10px] font-medium tracking-wider uppercase mt-0.5 ${
              dark ? "text-slate-400" : "text-slate-500"
            }`}
          >
            Benefits Data Integrity
          </span>
        </div>
      )}
    </div>
  );
}
