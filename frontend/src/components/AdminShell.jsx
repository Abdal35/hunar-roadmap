import { NavLink, Outlet } from 'react-router-dom';
import I from './icons';
const NAV=[
  {to:'/admin',label:'Dashboard',icon:I.dashboard,end:true},
  {to:'/admin/users',label:'Users',icon:I.users},
  {to:'/admin/roadmaps',label:'Library',icon:I.library},
  {to:'/admin/providers',label:'Providers',icon:I.providers},
  {to:'/admin/reports',label:'Reports',icon:I.reports},
  {to:'/admin/settings',label:'Settings',icon:I.settings},
];
export default function AdminShell(){
  return <div className="flex h-screen overflow-hidden bg-[#EDE9FE] dark:bg-[#0A0A14] text-[#1E1B4B] dark:text-slate-100">
    <aside className="hidden md:flex w-[66px] shrink-0 flex-col items-center py-3 bg-[#E0D9F7] dark:bg-[#0E0E1A] border-r border-[#DDD6FE] dark:border-[#262640]">
      <img src="/assets/hunar-logo-symbol.png" alt="Hunar admin" className="w-[38px] h-[38px] object-contain mb-[18px]"/>
      {NAV.map(n=><NavLink key={n.to} to={n.to} end={n.end} title={n.label}
        className={({isActive})=>"w-11 h-11 rounded-[13px] flex items-center justify-center mb-1.5 "+(isActive?'bg-white dark:bg-[#151522] text-[#7C3AED] dark:text-[#8B5CF6] shadow-sm':'text-[#5B6472] dark:text-slate-400 hover:bg-white/50')}>{n.icon({})}</NavLink>)}
      <div className="flex-1"/>
      <NavLink to="/" title="Back to user app" className="w-11 h-11 rounded-[13px] flex items-center justify-center text-[#5B6472] dark:text-slate-400">{I.home({})}</NavLink>
    </aside>
    <div className="flex-1 min-w-0 flex flex-col">
      <header className="md:hidden flex items-center justify-center relative px-4 py-3 bg-[#E0D9F7] dark:bg-[#0E0E1A] border-b border-[#DDD6FE] dark:border-[#262640] shrink-0">
        <span className="flex items-center gap-2 font-extrabold text-[17px]"><img src="/assets/hunar-logo-symbol.png" alt="" className="w-7 h-7 object-contain"/>Hunar <span className="text-xs bg-[#7C3AED] text-white px-2 py-0.5 rounded-full">ADMIN</span></span>
      </header>
      <main className="flex-1 min-h-0 overflow-y-auto pb-[78px] md:pb-0"><Outlet/></main>
      <nav className="md:hidden fixed bottom-0 inset-x-0 h-16 bg-[#E0D9F7] dark:bg-[#0E0E1A] border-t border-[#DDD6FE] dark:border-[#262640] flex items-center justify-around z-20">
        {NAV.map(n=><NavLink key={n.to} to={n.to} end={n.end} className={({isActive})=>"w-[52px] h-[52px] rounded-[13px] flex items-center justify-center "+(isActive?'bg-white dark:bg-[#151522] text-[#7C3AED] dark:text-[#8B5CF6]':'text-[#5B6472] dark:text-slate-400')}>{n.icon({width:22,height:22})}</NavLink>)}
      </nav>
    </div>
  </div>
}
export function AdminGuard({children}){
  // Rendered inside admin routes; App also guards, this is the visible fallback.
  return children;
}
