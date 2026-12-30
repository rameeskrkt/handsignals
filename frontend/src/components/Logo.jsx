import React from "react";

export default function Logo({ compact = false }) {
  return (
    <div className="flex items-center gap-3 select-none">
      <div className="relative flex h-10 w-10 items-center justify-center rounded-xl bg-gradient-to-br from-cyan-500/25 via-indigo-500/20 to-violet-600/30 border border-cyan-400/40 shadow-cyan">
        <svg
          viewBox="0 0 36 36"
          className="h-6 w-6"
          fill="none"
          xmlns="http://www.w3.org/2000/svg"
        >
          {/* Hand palm + guiding cursor fusion */}
          <path
            d="M11 22V14.5C11 13.4 11.9 12.5 13 12.5C14.1 12.5 15 13.4 15 14.5V19"
            stroke="#22d3ee"
            strokeWidth="2.1"
            strokeLinecap="round"
          />
          <path
            d="M15 17V9.5C15 8.4 15.9 7.5 17 7.5C18.1 7.5 19 8.4 19 9.5V17.5"
            stroke="#e0f2fe"
            strokeWidth="2.1"
            strokeLinecap="round"
          />
          <path
            d="M19 17.5V12C19 10.9 19.9 10 21 10C22.1 10 23 10.9 23 12V19.5"
            stroke="#a78bfa"
            strokeWidth="2.1"
            strokeLinecap="round"
          />
          <path
            d="M11 19.5L8.7 17.2C7.9 16.4 6.6 16.4 5.9 17.2C5.2 18 5.2 19.2 6 20L12.5 26.8C13.7 28 15.3 28.7 17 28.7H18.5C21.8 28.7 24.5 26 24.5 22.7V17"
            stroke="#8b5cf6"
            strokeWidth="2"
            strokeLinecap="round"
            strokeLinejoin="round"
          />
          {/* Subtle cursor pointer tip accent */}
          <path
            d="M25.5 7.5L31 11L27.7 12.2L26.5 15.5L25.5 7.5Z"
            fill="#22d3ee"
          />
        </svg>
      </div>
      {!compact && (
        <div className="leading-tight">
          <div className="text-lg font-semibold tracking-tight text-white">
            Air<span className="text-cyan-400">Pilot</span>
          </div>
          <div className="text-[11px] uppercase tracking-[0.18em] text-slate-400">
            Gesture OS
          </div>
        </div>
      )}
    </div>
  );
}
