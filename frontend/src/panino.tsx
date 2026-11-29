/* Identidad de marca · Panino Labs */
export const BRAND = "Panino Labs";
export const VERSION = "1.0.0";

export function PaninoMark({ size = 22 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 32 32" role="img" aria-label={BRAND} className="shrink-0">
      <rect width="32" height="32" rx="9" fill="#a3e635" />
      <path d="M10 24V8h6.5a5.2 5.2 0 0 1 0 10.4H13.4" fill="none" stroke="#0b1f3a" strokeWidth="3.2" strokeLinecap="round" strokeLinejoin="round" />
      <circle cx="23.5" cy="23.5" r="2.4" fill="#0b1f3a" />
    </svg>
  );
}

/** Pastilla compacta para cabeceras: «by Panino Labs». */
export function PaninoTag() {
  return (
    <span className="ml-3 hidden items-center gap-1.5 rounded-full bg-white/10 py-0.5 pl-1 pr-2.5 text-[11px] font-medium text-slate-200 sm:inline-flex">
      <PaninoMark size={16} />by {BRAND}
    </span>
  );
}

/** Firma grande, visible en login, portal público y pie de cada pantalla. */
export function PaninoFooter({ dark = false }: { dark?: boolean }) {
  return (
    <footer className={"flex flex-wrap items-center justify-center gap-x-3 gap-y-1 px-4 py-5 text-sm " + (dark ? "text-slate-300" : "text-slate-400")}>
      <PaninoMark size={26} />
      <span>Desarrollado por <b className={dark ? "text-white" : "text-white"}>{BRAND}</b></span>
      <span className="text-xs opacity-70">PADELBOOK PRO v{VERSION}</span>
    </footer>
  );
}
