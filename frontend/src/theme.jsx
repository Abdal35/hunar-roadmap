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
  useEffect(()=>{ document.documentElement.classList.toggle('dark', theme==='dark'); localStorage.setItem('hunar-theme',theme) },[theme]);
  useEffect(()=>{ localStorage.setItem('hunar-font-size',fontSize);
    document.documentElement.style.fontSize = fontSize==='small'?'14px':fontSize==='large'?'18px':'16px' },[fontSize]);
  return <ThemeCtx.Provider value={{theme,setTheme:setThemeState,fontSize,setFontSize:setFontSizeState}}>{children}</ThemeCtx.Provider>
}
export const useTheme=()=>useContext(ThemeCtx);
// Generic persisted settings (user Settings page)
export function useSettings(){
  const [s,setS]=useState(()=>{ try{ return JSON.parse(localStorage.getItem('hunar-settings')||'{}') }catch{ return {} } });
  const update=(patch)=>{ const n={...s,...patch}; setS(n); localStorage.setItem('hunar-settings',JSON.stringify(n)) };
  return [s,update];
}
