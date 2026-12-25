import { useState } from 'react';
import { Link } from 'react-router-dom';
import I from './icons';

// Login / Register v20 (FINAL, approved): full-bleed picture + violet scrim,
// keyword on ONE line with a gold gradient on the second word, the rule
// spanning the keyword's full width (.kw-wrap), "Learn. Grow. Succeed."
// directly under the keyword, frosted-glass form, no logo above the keyword,
// no feature chips. Mobile fits one screen, no scroll.

const GOLD_GRAD = 'linear-gradient(92deg, #FDE68A 0%, #F59E0B 50%, #FBBF24 100%)';

/** One input field with a leading icon (v20 .field). `compact` only
 *  tightens the desktop vertical padding (signup box fits one screen);
 *  mobile is identical either way. */
export function Field({ icon, children, eye, compact }) {
  return <div className={`flex items-center gap-2.5 border border-[#A78BFA] bg-white/[.92] rounded-xl px-[13px] py-[10px] md:px-[15px] ${compact ? 'md:py-[9px]' : 'md:py-[13px]'} text-sm md:text-[15px] text-[#374151]`}>
    <span className="text-[#7C3AED] shrink-0 flex">{icon}</span>
    {children}
    {eye && <span className="ml-auto text-[#94A3B8] shrink-0 flex">{eye}</span>}
  </div>;
}

export const fieldInputCls = "flex-1 min-w-0 bg-transparent border-0 outline-none text-inherit placeholder:text-[#9CA3AF]";

/** Password input with a show/hide eye: hidden = eye-off (tedhi line),
 *  shown = plain eye, Google style. */
export function PasswordField({ value, onChange, placeholder, required, compact }) {
  const [show, setShow] = useState(false);
  return <Field compact={compact} icon={I.lock({ width: 18, height: 18 })}
    eye={<button type="button" tabIndex={-1} onClick={() => setShow(!show)} aria-label={show ? 'Hide password' : 'Show password'} title={show ? 'Hide password' : 'Show password'} className="flex cursor-pointer hover:text-[#7C3AED] transition-colors">{show ? I.eye({ width: 18, height: 18 }) : I.eyeOff({ width: 18, height: 18 })}</button>}>
    <input value={value} onChange={onChange} type={show ? 'text' : 'password'} required={required} placeholder={placeholder} className={fieldInputCls} />
  </Field>;
}

export const labelCls = "block text-[13px] md:text-sm font-bold mt-[9px] md:mt-4 mb-[5px] md:mb-[7px] text-[#1E1B4B]";

/* Compact desktop variants (signup only, approved 2026-12-25): same
 * mobile sizes, tighter desktop spacing so the whole box fits one
 * screen at 100% zoom without scrolling. */
export const labelClsCompact = "block text-[13px] md:text-sm font-bold mt-[9px] md:mt-[10px] mb-[5px] text-[#1E1B4B]";

export const submitBtnCls = "w-full mt-3 md:mt-5 py-[11px] md:py-3.5 rounded-full text-white font-bold text-[15px] md:text-base shadow-lg disabled:opacity-60";

export const submitBtnClsCompact = "w-full mt-3 md:mt-[14px] py-[11px] rounded-full text-white font-bold text-[15px] md:text-base shadow-lg disabled:opacity-60";

export function Divider() {
  return <div className="flex items-center gap-3 mt-3 mb-2.5 md:mt-5 md:mb-[15px] text-xs md:text-[13px] text-[#4B5563]">
    <span className="flex-1 h-px bg-[#C4B5FD]" /><span>or continue with</span><span className="flex-1 h-px bg-[#C4B5FD]" />
  </div>;
}

const GOOGLE_G = <svg viewBox="0 0 24 24" width="18" height="18"><path fill="#4285F4" d="M23.49 12.27c0-.79-.07-1.54-.19-2.27H12v4.51h6.47c-.29 1.48-1.14 2.73-2.4 3.58v3h3.86c2.26-2.09 3.56-5.17 3.56-8.82z" /><path fill="#34A853" d="M12 24c3.24 0 5.95-1.08 7.93-2.91l-3.86-3c-1.08.72-2.45 1.16-4.07 1.16-3.13 0-5.78-2.11-6.73-4.96H1.29v3.09C3.26 21.3 7.31 24 12 24z" /><path fill="#FBBC05" d="M5.27 14.29c-.25-.72-.38-1.49-.38-2.29s.14-1.57.38-2.29V6.62H1.29C.47 8.24 0 10.06 0 12s.47 3.76 1.29 5.38l3.98-3.09z" /><path fill="#EA4335" d="M12 4.75c1.77 0 3.35.61 4.6 1.8l3.42-3.42C17.95 1.19 15.24 0 12 0 7.31 0 3.26 2.7 1.29 6.62l3.98 3.09C6.22 6.86 8.87 4.75 12 4.75z" /></svg>;

export function GoogleButton({ label, onClick }) {
  return <button type="button" onClick={onClick} className="w-full flex items-center justify-center gap-2.5 bg-white/90 border border-[#C4B5FD] rounded-full py-2.5 md:py-[13px] text-sm md:text-[15px] font-bold text-[#1E1B4B]">{GOOGLE_G} {label}</button>;
}

export default function AuthLayout({ title, titleGrad, formTitle, formSub, children, switchText, switchLink, switchLabel, compact }) {
  return <div className="relative min-h-dvh md:min-h-[100dvh] overflow-hidden">
    <img src="/assets/hunar-login-fullbleed.webp" alt="" className="absolute inset-0 w-full h-full object-cover" />
    <div className="absolute inset-0" style={{ background: 'linear-gradient(100deg, rgba(26,16,60,.78) 0%, rgba(76,29,149,.5) 45%, rgba(30,27,75,.55) 100%)' }} />
    {/* Desktop: wording sits on its own side (left) and the box on the
        right with a wide clear gap between them — the wording never
        touches or goes under the box. Compact (signup) only trims
        desktop vertical padding. */}
    <div className={`relative z-10 min-h-dvh md:min-h-[100dvh] w-full md:max-w-[1380px] md:mx-auto flex flex-col md:flex-row items-center justify-center md:justify-between gap-3.5 md:gap-16 px-4 md:px-14 pt-3.5 pb-4 ${compact ? 'md:py-6' : 'md:py-10'}`}>
      <div className="text-white text-center md:text-left md:flex-1 md:max-w-[600px] md:self-start md:mt-[34px] pt-1.5 pr-2 pb-2 md:p-[18px_30px_22px_0]" style={{ background: 'radial-gradient(ellipse at left center, rgba(30,27,75,.5), rgba(30,27,75,0) 75%)' }}>
        <span className="inline-block text-center md:text-left">
          {/* Wording stays on its own side: long wording (Forgot
              Password) steps down more than short wording (Welcome
              Back, Join Hunar) so a clear gap always remains between
              the wording and the box — never touching, never behind. */}
          <h1 className={`font-serif-display text-[clamp(28px,11vw,48px)] ${`${title} ${titleGrad}`.length > 13 ? 'md:text-[66px]' : 'md:text-[78px]'} font-bold leading-[1.02] tracking-[-1px] mt-2 md:mt-4 whitespace-nowrap`} style={{ textShadow: '0 2px 20px rgba(0,0,0,.35)', filter: 'drop-shadow(0 4px 18px rgba(0,0,0,.5))' }}>{title} <span style={{ background: GOLD_GRAD, WebkitBackgroundClip: 'text', backgroundClip: 'text', color: 'transparent' }}>{titleGrad}</span></h1>
          <div className="h-1 rounded-full mt-3 md:mt-[22px] w-full" style={{ background: 'linear-gradient(90deg,#FBBF24,#8B5CF6)' }} />
          <p className="text-[15px] md:text-xl font-bold tracking-[2px] md:tracking-[2.5px] mt-2.5 md:mt-[18px]" style={{ textShadow: '0 1px 12px rgba(0,0,0,.6)' }}>Learn. Grow. Succeed.</p>
        </span>
      </div>
      <div className={`w-full md:w-[470px] shrink-0 rounded-[20px] md:rounded-3xl border border-white/50 px-4 pt-[18px] pb-4 ${compact ? 'md:p-[24px_34px_20px]' : 'md:p-[34px_34px_30px]'} text-[#1E1B4B] shadow-2xl`} style={{ background: 'linear-gradient(160deg, rgba(237,233,254,.55), rgba(221,214,254,.5))', backdropFilter: 'blur(16px)' }}>
        <h2 className={`text-[22px] ${compact ? 'md:text-[25px]' : 'md:text-[28px]'} font-extrabold`}>{formTitle}</h2>
        <p className="text-[#4B5563] text-[13.5px] md:text-[15px] mt-1 md:mt-1.5">{formSub}</p>
        {children}
        <p className={`text-[13px] md:text-sm text-[#4B5563] mt-2.5 ${compact ? 'md:mt-3' : 'md:mt-[18px]'} text-center`}>{switchText} <Link to={switchLink} className="text-[#7C3AED] font-bold">{switchLabel}</Link></p>
      </div>
    </div>
  </div>;
}
