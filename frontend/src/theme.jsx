import { createContext, useContext, useEffect, useState } from 'react';
const ThemeCtx = createContext({ theme:'light', setTheme:()=>{}, fontSize:'medium', setFontSize:()=>{} });
export function ThemeProvider({children}){
  const hadTheme=!!localStorage.getItem('hunar-theme');
  const hadFont=!!localStorage.getItem('hunar-font-size');
  const [theme,setThemeState]=useState(()=>localStorage.getItem('hunar-theme')||'light');
  const [fontSize,setFontSizeState]=useState(()=>localStorage.getItem('hunar-font-size')||'medium');
  // Admin-set defaults apply only until the user picks their own.
  useEffect(()=>{ if(hadTheme&&hadFont) return;
    fetch('/api/auth/config').then(r=>r.json()).then(d=>{ const s=d&&d.site; if(!s) return;
      if(!hadTheme&&s.default_theme) setThemeState(s.default_theme);
      if(!hadFont&&s.default_font_size) setFontSizeState(s.default_font_size);
    }).catch(()=>{});
  },[]);
  useEffect(()=>{ document.documentElement.classList.toggle('dark', theme==='dark') },[theme]);
  useEffect(()=>{ document.documentElement.style.fontSize = fontSize==='small'?'14px':fontSize==='large'?'18px':'16px' },[fontSize]);
  // Only an explicit user choice is saved; until then the admin-set
  // default theme/font keeps applying on every visit.
  const setTheme=(v)=>{ localStorage.setItem('hunar-theme',v); setThemeState(v) };
  const setFontSize=(v)=>{ localStorage.setItem('hunar-font-size',v); setFontSizeState(v) };
  // Anonymous usage sharing (Settings -> Privacy): only when the user
  // turned it ON, one count per browser session, no identity sent.
  useEffect(()=>{ try{ const s=JSON.parse(localStorage.getItem('hunar-settings')||'{}');
    if(s.usage===true && !sessionStorage.getItem('hunar-usage-pinged')){
      sessionStorage.setItem('hunar-usage-pinged','1');
      fetch('/api/usage/ping',{method:'POST'}).catch(()=>{});
    } }catch(e){} },[]);
  return <ThemeCtx.Provider value={{theme,setTheme,fontSize,setFontSize}}>{children}</ThemeCtx.Provider>
}
export const useTheme=()=>useContext(ThemeCtx);
// Generic persisted settings (user Settings page)
export function getSettings(){ try{ return JSON.parse(localStorage.getItem('hunar-settings')||'{}') }catch{ return {} } }
export function useSettings(){
  const [s,setS]=useState(getSettings);
  useEffect(()=>{ const h=()=>setS(getSettings()); window.addEventListener('hunar-settings',h); window.addEventListener('storage',h); return ()=>{ window.removeEventListener('hunar-settings',h); window.removeEventListener('storage',h) } },[]);
  const update=(patch)=>{ const n={...getSettings(),...patch}; setS(n); localStorage.setItem('hunar-settings',JSON.stringify(n)); window.dispatchEvent(new Event('hunar-settings')) };
  return [s,update];
}
