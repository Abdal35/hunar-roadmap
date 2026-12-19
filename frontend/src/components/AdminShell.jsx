import { NavLink, Outlet, useNavigate } from 'react-router-dom';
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
  const user=getUser(); const nav=useNavigate();
  const logout=()=>{ clearAuth(); nav('/admin/login'); };
  const name=user?.name||user?.username||'Admin';
  return <div className="flex h-screen overflow-hidden bg-[#EDE9FE] dark:bg-[#0A0A14] text-[#1E1B4B] dark:text-slate-100">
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
      <div className="bg-white/60 dark:bg-white/5 border border-[#DDD6FE] dark:border-[#262640] rounded-2xl p-3">
        <div className="flex items-center gap-2.5 min-w-0">
          <span className="w-9 h-9 rounded-full bg-[#7C3AED] text-white flex items-center justify-center font-extrabold shrink-0">{String(name)[0]?.toUpperCase()||'A'}</span>
          <div className="min-w-0"><p className="text-sm font-extrabold truncate">{name}</p>
          <p className="text-[11px] text-[#5B6472] dark:text-slate-400 truncate">{user?.email||'Administrator'}</p></div>
        </div>
        <NavLink to="/" className="flex items-center gap-2 mt-3 text-[13px] font-bold text-[#5B6472] dark:text-slate-300 hover:text-[#7C3AED]">{I.home({width:17,height:17})} Back to user app</NavLink>
        <button onClick={logout} className="flex items-center gap-2 mt-2 text-[13px] font-bold text-red-600">{I.logout({width:17,height:17})} Log out</button>
      </div>
    </aside>
    <div className="flex-1 min-w-0 flex flex-col">
      <header className="md:hidden flex items-center justify-between px-4 py-3 bg-[#E0D9F7] dark:bg-[#0E0E1A] border-b border-[#DDD6FE] dark:border-[#262640] shrink-0">
        <span className="flex items-center gap-2 font-extrabold text-[17px]"><img src="/assets/hunar-logo-symbol.png" alt="" className="w-7 h-7 object-contain"/>Hunar <span className="text-xs bg-[#7C3AED] text-white px-2 py-0.5 rounded-full">ADMIN</span></span>
        <span className="flex items-center gap-2">
          <span className="w-8 h-8 rounded-full bg-[#7C3AED] text-white flex items-center justify-center text-sm font-extrabold" title={name}>{String(name)[0]?.toUpperCase()||'A'}</span>
          <button onClick={logout} title="Log out" aria-label="Log out" className="w-9 h-9 rounded-xl bg-white/70 dark:bg-white/10 text-red-600 flex items-center justify-center">{I.logout({width:18,height:18})}</button>
        </span>
      </header>
      <main className="flex-1 min-h-0 overflow-y-auto pb-[86px] md:pb-0"><Outlet/></main>
      <nav className="md:hidden fixed bottom-0 inset-x-0 h-[72px] bg-[#E0D9F7] dark:bg-[#0E0E1A] border-t border-[#DDD6FE] dark:border-[#262640] flex items-stretch justify-around z-20 px-1">
        {NAV.map(n=><NavLink key={n.to} to={n.to} end={n.end} className={({isActive})=>"flex-1 flex flex-col items-center justify-center gap-0.5 rounded-xl my-1.5 text-[10px] font-bold "+(isActive?'bg-white dark:bg-[#151522] text-[#7C3AED] dark:text-[#8B5CF6] shadow-sm':'text-[#5B6472] dark:text-slate-400')}>{n.icon({width:21,height:21})}<span>{n.label}</span></NavLink>)}
      </nav>
    </div>
  </div>
}
export function AdminGuard({children}){ return children; }
