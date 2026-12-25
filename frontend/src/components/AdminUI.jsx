import I from './icons';
// Shared professional admin design system — website lavender/violet theme,
// slim final header card (violet accent on the left corner, same as the
// chatting/roadmap pages), consistent 1100px content width on every page.
export const adminCard =
  'bg-white dark:bg-[#151522] border border-[#DDD6FE] dark:border-[#262640] rounded-2xl shadow-sm';
export const adminInput =
  'w-full bg-[#F5F3FF] dark:bg-white/5 border border-[#DDD6FE] dark:border-[#262640] rounded-xl px-3.5 py-2.5 text-sm outline-none focus:border-[#7C3AED] placeholder:text-[#9CA3AF]';
export const adminLabel =
  'block text-[12px] font-bold text-[#5B6472] dark:text-slate-400 mb-1.5';
export const btnPrimary =
  'inline-flex items-center justify-center gap-1.5 bg-[#7C3AED] hover:bg-[#6D28D9] text-white font-bold px-5 py-2.5 rounded-full text-sm disabled:opacity-60 transition-colors';
export const btnGhost =
  'inline-flex items-center justify-center gap-1.5 border border-[#DDD6FE] dark:border-[#262640] bg-white dark:bg-white/5 font-bold px-4 py-2.5 rounded-full text-sm disabled:opacity-60 hover:bg-[#F5F3FF] dark:hover:bg-white/10 transition-colors';

// Round lavender close (cross) button for admin sheets/popups — always
// visible in the sheet's sticky header so mobile users can get back out.
export function SheetClose({ onClick, label = 'Close' }) {
  return (
    <button type="button" aria-label={label} title={label} onClick={onClick}
      className="w-9 h-9 rounded-full bg-[#EDE9FE] dark:bg-white/10 text-[#5B6472] dark:text-slate-300 flex items-center justify-center shrink-0 active:scale-95 transition">
      {I.x({ width: 18, height: 18 })}
    </button>
  );
}

// Sticky sheet header: stays pinned while the sheet scrolls, so the
// close button never scrolls away on a full-screen mobile sheet.
export const sheetHeader =
  'sticky top-0 z-10 -mx-5 -mt-5 px-5 pt-5 pb-3 bg-white dark:bg-[#151522] rounded-t-2xl flex justify-between items-start gap-3';

export function AdminPage({ children }) {
  return (
    <div className="w-full max-w-[1100px] mx-auto px-4 md:px-6 py-4 md:py-6">
      {children}
    </div>
  );
}

// Slim final header: white card, violet accent on the left side/corner,
// logo, title + subtitle, optional right-side actions. Never thick.
export function AdminHeader({ eyebrow, title, subtitle, children }) {
  return (
    <div className="bg-white dark:bg-[#151522] border border-[#DDD6FE] dark:border-[#262640] border-l-4 border-l-[#5B21B6] rounded-2xl px-3 md:px-4 py-2.5 md:py-3.5 shadow-sm flex flex-wrap items-center gap-x-3 gap-y-2">
      <img src="/assets/hunar-logo-symbol.png" alt="" className="w-7 h-7 md:w-10 md:h-10 object-contain shrink-0" />
      <div className="flex-1 min-w-[210px]">
        <p className="text-[10px] md:text-[11px] font-extrabold tracking-[.14em] whitespace-nowrap text-[#7C3AED] dark:text-[#8B5CF6] leading-tight">{eyebrow}</p>
        <h1 className="text-[16px] md:text-[22px] font-extrabold leading-tight truncate">{title}</h1>
        {subtitle && (
          <p className="text-xs md:text-[13px] text-[#5B6472] dark:text-slate-400 leading-snug">{subtitle}</p>
        )}
      </div>
      {children && <div className="flex items-center gap-2 shrink-0 flex-wrap w-full sm:w-auto [&>*]:flex-wrap">{children}</div>}
    </div>
  );
}

export function StatCard({ label, value, hint, className = '' }) {
  return (
    <div className={`${adminCard} p-4 h-full ${className}`}>
      <p className="text-[22px] md:text-2xl font-extrabold text-[#7C3AED] dark:text-[#8B5CF6] leading-tight break-words">{value}</p>
      <p className="text-xs font-semibold text-[#5B6472] dark:text-slate-400 mt-0.5">{label}</p>
      {hint && <p className="text-[11px] text-[#5B6472] dark:text-slate-500 mt-1">{hint}</p>}
    </div>
  );
}

export function StatusPill({ tone = 'neutral', children }) {
  const map = {
    ok: 'bg-green-50 dark:bg-green-900/20 text-green-700 dark:text-green-300',
    warn: 'bg-amber-50 dark:bg-amber-900/20 text-amber-700 dark:text-amber-300',
    down: 'bg-red-50 dark:bg-red-900/20 text-red-700 dark:text-red-300',
    violet: 'bg-[#7C3AED] text-white',
    neutral: 'bg-[#F5F3FF] dark:bg-white/5 text-[#5B6472] dark:text-slate-400',
  };
  return (
    <span className={`inline-flex items-center gap-1 text-[11px] font-bold px-2.5 py-1 rounded-full whitespace-nowrap ${map[tone] || map.neutral}`}>
      {children}
    </span>
  );
}

export function SectionTitle({ children, hint }) {
  return (
    <div className="mb-3">
      <h2 className="font-extrabold text-[15px]">{children}</h2>
      {hint && <p className="text-[13px] text-[#5B6472] dark:text-slate-400 mt-0.5">{hint}</p>}
    </div>
  );
}

export function Notice({ tone = 'info', children }) {
  const map = {
    info: 'bg-[#F5F3FF] dark:bg-white/5 text-[#5B21B6] dark:text-[#C4B5FD]',
    ok: 'bg-green-50 dark:bg-green-900/20 text-green-700 dark:text-green-300',
    warn: 'bg-amber-50 dark:bg-amber-900/20 text-amber-700 dark:text-amber-300',
    error: 'bg-red-50 dark:bg-red-900/20 text-red-700 dark:text-red-300',
  };
  return <div className={`mt-3 rounded-xl px-3.5 py-3 text-sm font-semibold ${map[tone] || map.info}`}>{children}</div>;
}
