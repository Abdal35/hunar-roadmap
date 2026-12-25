import { useEffect, useRef, useState } from 'react';
import { NavLink, Outlet, useLocation, useNavigate } from 'react-router-dom';
import I from './icons';
import { clearAuth, getUser } from '../api';
const NAV=[
  {to:'/admin',label:'Dashboard',icon:I.dashboard,end:true},
  {to:'/admin/users',label:'Users',icon:I.users},
  {to:'/admin/roadmaps',label:'Library',icon:I.library},
  {to:'/admin/providers',label:'Providers',icon:I.providers},
  {to:'/admin/reports',label:'Reports',icon:I.reports},
  {to:'/admin/settings',label:'Settings',icon:I.settings},
];
export default function AdminShell(){
  const user=getUser(); const nav=useNavigate(); const loc=useLocation(); const mainRef=useRef(null);
  useEffect(()=>{ if(mainRef.current) mainRef.current.scrollTop=0; },[loc.pathname]);
  const [menu,setMenu]=useState(false); const menuRef=useRef(null); const mobileRef=useRef(null);
  const logout=()=>{ setMenu(false); clearAuth(); nav('/admin/login'); };
  const name=user?.name||user?.username||'Admin';
  useEffect(()=>{ if(!menu) return;
    const close=e=>{ if(!menuRef.current?.contains(e.target)&&!mobileRef.current?.contains(e.target)) setMenu(false); };
    const esc=e=>{ if(e.key==='Escape') setMenu(false); };
    document.addEventListener('mousedown',close); document.addEventListener('touchstart',close); document.addEventListener('keydown',esc);
    return ()=>{ document.removeEventListener('mousedown',close); document.removeEventListener('touchstart',close); document.removeEventListener('keydown',esc); };
  },[menu]);
  const popup=(cls)=><div role="menu" className={"absolute z-30 bg-white dark:bg-[#151522] border border-[#DDD6FE] dark:border-[#262640] rounded-2xl shadow-xl shadow-violet-900/10 p-1.5 "+cls}>
    <NavLink to="/" onClick={()=>setMenu(false)} className="flex items-center gap-2.5 px-3 py-2.5 rounded-xl text-[13px] font-bold text-[#5B6472] dark:text-slate-200 hover:bg-[#F5F3FF] dark:hover:bg-white/5">{I.home({width:17,height:17})} Back to user app</NavLink>
    <button onClick={logout} className="w-full flex items-center gap-2.5 px-3 py-2.5 rounded-xl text-[13px] font-bold bg-red-50 dark:bg-red-900/20 border border-red-100 dark:border-red-900/40 text-red-600 dark:text-red-300 hover:bg-red-100 dark:hover:bg-red-900/30 transition">{I.logout({width:17,height:17})} Log out</button>
  </div>;
  return <div className="flex h-dvh md:h-screen overflow-hidden bg-[#EDE9FE] dark:bg-[#0A0A14] text-[#1E1B4B] dark:text-slate-100">
    <aside className="hidden md:flex w-[212px] shrink-0 flex-col py-4 px-3 bg-[#E0D9F7] dark:bg-[#0E0E1A] border-r border-[#DDD6FE] dark:border-[#262640]">
      <div className="flex items-center gap-2.5 px-2 pb-4">
        <img src="/assets/hunar-logo-symbol.png" alt="Hunar admin" className="w-[38px] h-[38px] object-contain"/>
        <div className="min-w-0"><p className="font-extrabold text-[17px] leading-tight">Hunar</p>
        <p className="text-[10px] font-extrabold tracking-[.14em] text-[#7C3AED] dark:text-[#8B5CF6]">ADMIN PANEL</p></div>
      </div>
      <nav className="space-y-1">
      {NAV.map(n=><NavLink key={n.to} to={n.to} end={n.end}
        className={({isActive})=>"flex items-center gap-3 px-3 py-2.5 rounded-xl text-sm font-bold "+(isActive?'bg-white dark:bg-[#151522] text-[#7C3AED] dark:text-[#8B5CF6] shadow-sm':'text-[#5B6472] dark:text-slate-400 hover:bg-white/50 dark:hover:bg-white/5')}>
        {n.icon({width:20,height:20})}<span>{n.label}</span></NavLink>)}
      </nav>
      <div className="flex-1"/>
      <div ref={menuRef} className="relative">
        {menu && popup('bottom-[calc(100%+8px)] left-0 right-0')}
        <button onClick={()=>setMenu(v=>!v)} aria-haspopup="menu" aria-expanded={menu} className="w-full flex items-center gap-2.5 min-w-0 bg-white/60 dark:bg-white/5 hover:bg-white dark:hover:bg-white/10 border border-[#DDD6FE] dark:border-[#262640] rounded-2xl p-3 text-left transition-colors">
          <span className="w-9 h-9 rounded-full bg-[#7C3AED] text-white flex items-center justify-center font-extrabold shrink-0">{String(name)[0]?.toUpperCase()||'A'}</span>
          <span className="min-w-0 flex-1"><span className="block text-sm font-extrabold truncate">{name}</span>
          <span className="block text-[11px] text-[#5B6472] dark:text-slate-400 truncate">{user?.email||'Administrator'}</span></span>
          <span className={"text-[#7C3AED] text-xs transition-transform "+(menu?'rotate-180':'')}>▲</span>
        </button>
      </div>
    </aside>
    <div className="flex-1 min-w-0 flex flex-col">
      <header className="md:hidden flex items-center justify-between px-4 py-3 bg-[#E0D9F7] dark:bg-[#0E0E1A] border-b border-[#DDD6FE] dark:border-[#262640] shrink-0">
        <span className="flex items-center gap-2 font-extrabold text-[17px]"><img src="/assets/hunar-logo-symbol.png" alt="" className="w-7 h-7 object-contain"/>Hunar <span className="text-xs bg-[#7C3AED] text-white px-2 py-0.5 rounded-full">ADMIN</span></span>
        <span ref={mobileRef} className="relative">
          <button onClick={()=>setMenu(v=>!v)} aria-haspopup="menu" aria-expanded={menu} title={name} aria-label="Admin profile menu" className="w-9 h-9 rounded-full bg-[#7C3AED] text-white flex items-center justify-center text-sm font-extrabold">{String(name)[0]?.toUpperCase()||'A'}</button>
          {menu && popup('top-[calc(100%+8px)] right-0 w-52')}
        </span>
      </header>
      <main ref={mainRef} className="flex-1 min-h-0 overflow-y-auto"><Outlet/></main>
      <nav className="md:hidden shrink-0 h-[72px] bg-[#E0D9F7] dark:bg-[#0E0E1A] border-t border-[#DDD6FE] dark:border-[#262640] flex items-stretch justify-around z-20 px-1">
        {NAV.map(n=><NavLink key={n.to} to={n.to} end={n.end} className={({isActive})=>"flex-1 flex flex-col items-center justify-center gap-0.5 rounded-xl my-1.5 text-[10px] font-bold "+(isActive?'bg-white dark:bg-[#151522] text-[#7C3AED] dark:text-[#8B5CF6] shadow-sm':'text-[#5B6472] dark:text-slate-400')}>{n.icon({width:21,height:21})}<span>{n.label}</span></NavLink>)}
      </nav>
    </div>
  </div>
}
export function AdminGuard({children}){ return children; }
