import { useCallback, useEffect, useRef, useState } from 'react';
import I from './icons';

// "Settings saved" popup: same light-lavender/violet style as the
// notification bars, fixed at the top of the screen (mobile + desktop),
// auto-dismisses after 2.5 seconds with a thin violet timer bar.
const SAVED_MS = 2500;

export function useSavedPopup() {
  const [show, setShow] = useState(false);
  const [nonce, setNonce] = useState(0);
  const timer = useRef(null);
  const trigger = useCallback(() => {
    setNonce(n => n + 1);
    setShow(true);
    clearTimeout(timer.current);
    timer.current = setTimeout(() => setShow(false), SAVED_MS);
  }, []);
  useEffect(() => () => clearTimeout(timer.current), []);
  const node = show ? (
    <div key={nonce} role="status" aria-live="polite"
      className="fixed top-3 left-1/2 -translate-x-1/2 z-[80] w-[calc(100%-2rem)] max-w-[380px]">
      <style>{`@keyframes hunar-saved-shrink{from{width:100%}to{width:0%}}
        @keyframes hunar-saved-in{from{opacity:0;transform:translateY(-8px)}to{opacity:1;transform:translateY(0)}}`}</style>
      <div className="relative overflow-hidden rounded-2xl border border-[#C4B5FD] dark:border-[#3B1470] bg-[#EDE9FE]/95 dark:bg-[#1B1B2E]/95 backdrop-blur shadow-xl px-4 py-3 flex items-center gap-3"
        style={{ animation: 'hunar-saved-in .25s ease-out' }}>
        <span className="w-8 h-8 rounded-full bg-[#7C3AED] text-white flex items-center justify-center shrink-0">
          {I.check({ width: 16, height: 16 })}
        </span>
        <p className="flex-1 min-w-0 text-sm font-bold text-[#1E1B4B] dark:text-slate-100">Settings saved</p>
        <button type="button" onClick={() => setShow(false)} aria-label="Dismiss"
          className="shrink-0 w-7 h-7 rounded-full hover:bg-white/60 dark:hover:bg-white/10 text-[#5B6472] dark:text-slate-300 flex items-center justify-center">
          {I.x({ width: 15, height: 15 })}
        </button>
        <div aria-hidden="true" className="absolute bottom-0 left-0 h-[2px] bg-[#7C3AED]/70 dark:bg-[#8B5CF6]/80"
          style={{ animation: `hunar-saved-shrink ${SAVED_MS}ms linear forwards` }} />
      </div>
    </div>
  ) : null;
  return [node, trigger];
}
