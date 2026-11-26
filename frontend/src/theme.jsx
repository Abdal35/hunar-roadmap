import { createContext, useContext, useEffect, useState } from 'react';
const ThemeCtx = createContext({ theme:'light', setTheme:()=>{}, fontSize:'medium', setFontSize:()=>{} });
export function ThemeProvider({children}){
  const [theme,setThemeState]=useState(()=>localStorage.getItem('hunar-theme')||'light');
  const [fontSize,setFontSizeState]=useState(()=>localStorage.getItem('hunar-font-size')||'medium');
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
