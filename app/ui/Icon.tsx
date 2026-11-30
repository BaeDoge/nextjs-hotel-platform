const P: Record<string, string> = {
  check: "M20 6 9 17l-5-5", alert: "m21.73 18-8-14a2 2 0 0 0-3.48 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.73-3ZM12 9v4M12 17h.01",
  info: "M12 22a10 10 0 1 0 0-20 10 10 0 0 0 0 20ZM12 16v-4M12 8h.01", search: "m21 21-4.3-4.3M11 19a8 8 0 1 0 0-16 8 8 0 0 0 0 16Z",
  arrow: "M5 12h14M12 5l7 7-7 7", back: "M19 12H5M12 19l-7-7 7-7", sparkle: "M12 3l1.9 5.1L19 10l-5.1 1.9L12 17l-1.9-5.1L5 10l5.1-1.9L12 3ZM19 3v4M21 5h-4",
  users: "M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2M9 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8ZM23 21v-2a4 4 0 0 0-3-3.87M16 3.13a4 4 0 0 1 0 7.75",
  globe: "M12 22a10 10 0 1 0 0-20 10 10 0 0 0 0 20ZM2 12h20M12 2a15.3 15.3 0 0 1 4 10 15.3 15.3 0 0 1-4 10 15.3 15.3 0 0 1-4-10 15.3 15.3 0 0 1 4-10Z",
  flag: "M4 22V4M4 4h13l-2 4 2 4H4", trophy: "M8 21h8M12 17v4M7 4h10v5a5 5 0 0 1-10 0V4ZM17 5h3v2a3 3 0 0 1-3 3M7 5H4v2a3 3 0 0 0 3 3",
  chart: "M3 3v18h18M7 14l4-4 3 3 5-6", language: "M5 8h7M8.5 5v3M6 8c0 3 3 6 6 6M11 8c0 3-3 6-6 6M13 21l4-10 4 10M14.5 18h5",
  coffee: "M17 8h1a4 4 0 0 1 0 8h-1M3 8h14v9a4 4 0 0 1-4 4H7a4 4 0 0 1-4-4V8ZM6 1v3M10 1v3M14 1v3",
  bath: "M4 12V5a2 2 0 0 1 3.5-1.3M2 12h20v3a4 4 0 0 1-4 4H6a4 4 0 0 1-4-4v-3ZM7 19l-1 2M17 19l1 2",
  washer: "M3 6a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V6ZM3 8h18M12 20a5 5 0 1 0 0-10 5 5 0 0 0 0 10Z",
  ban: "M12 22a10 10 0 1 0 0-20 10 10 0 0 0 0 20ZM4.9 4.9l14.2 14.2", clock: "M12 22a10 10 0 1 0 0-20 10 10 0 0 0 0 20ZM12 6v6l4 2",
  luggage: "M6 7h12v13H6zM9 7V4h6v3M9 11v5M15 11v5", wifi: "M5 12.55a11 11 0 0 1 14.08 0M1.42 9a16 16 0 0 1 21.16 0M8.53 16.11a6 6 0 0 1 6.95 0M12 20h.01",
  snow: "M2 12h20M12 2v20M20 16l-4-4 4-4M4 8l4 4-4 4M16 4l-4 4-4-4M8 20l4-4 4 4", elevator: "M5 3h14v18H5zM9 10l3-3 3 3M9 14l3 3 3-3",
  fridge: "M5 2h14v20H5zM5 10h14M9 6v1M9 14v3", train: "M4 11V7a4 4 0 0 1 4-4h8a4 4 0 0 1 4 4v4M4 11h16v5a3 3 0 0 1-3 3H7a3 3 0 0 1-3-3v-5ZM8 19l-2 3M16 19l2 3M8.5 15h.01M15.5 15h.01",
  link: "M10 13a5 5 0 0 0 7.54.54l3-3a5 5 0 0 0-7.07-7.07l-1.72 1.71M14 11a5 5 0 0 0-7.54-.54l-3 3a5 5 0 0 0 7.07 7.07l1.71-1.71",
  layers: "m12 2 10 5-10 5L2 7l10-5ZM2 12l10 5 10-5M2 17l10 5 10-5", eye: "M2 12s4-8 10-8 10 8 10 8-4 8-10 8S2 12 2 12ZM12 15a3 3 0 1 0 0-6 3 3 0 0 0 0 6Z",
};
export function Icon({ name, size = 20, className = "" }: { name: string; size?: number; className?: string }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" className={className} aria-hidden="true">
      <path d={P[name] ?? P.info} />
    </svg>
  );
}
