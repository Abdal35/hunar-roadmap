import { useEffect, useRef, useState } from 'react';
import { NavLink, Outlet, useLocation, useNavigate } from 'react-router-dom';
import I from './icons';
import ReminderPopup from './ReminderPopup';
import { clearAuth, getToken, getUser } from '../api';

// Customer Service contacts (provided by Muhammad, 2026-12-12). The values
// themselves are never displayed — each row is just a tap target that opens
// the chat/email directly.
export const CS = {
  email: 'shorts3535@gmail.com',
  phone: '923227292935',
  telegram: 'Cryptoshop92',
};

const NAV=[
  {to:'/',label:'Home',icon:I.home,end:true},
  {to:'/roadmap',label:'Roadmap',icon:I.roadmap},
  {to:'/tasks',label:'Tasks & Report',icon:I.tasks},
  {to:'/profile',label:'Profile',icon:I.profile},
];
function useSite(){ const [site,setSite]=useState(null); useEffect(()=>{ fetch('/api/auth/config').then(r=>r.json()).then(d=>setSite(d.site||null)).catch(()=>{}) },[]); return site }
function CSBlock(){
  const site=useSite(); const supportEmail=site?.support_email||CS.email;
  const [open,setOpen]=useState(false);
  const sub=(bg,icon,label,hint,href)=>(<a href={href} target="_blank" rel="noreferrer" className="flex items-center gap-3 pl-3.5 pr-2.5 py-[9px] rounded-xl hover:bg-[#EDE9FE]/60 dark:hover:bg-white/10">
    <span className={"w-9 h-9 rounded-[10px] text-white flex items-center justify-center shrink-0 "+bg}>{icon}</span>
    <span className="flex-1 min-w-0">
      <span className="block text-[13.5px] font-bold text-[#1E1B4B] dark:text-slate-100">{label}</span>
      <span className="block text-xs text-[#5B6472] dark:text-slate-400 mt-px truncate">{hint}</span>
    </span>
    <span className="text-[#94A3B8] shrink-0">{I.chevronRight({width:16,height:16})}</span>
  </a>);
  return <div className="w-full">
    <button onClick={()=>setOpen(!open)} className="w-full flex items-center gap-3 px-2.5 py-[11px] rounded-xl hover:bg-[#EDE9FE]/60 dark:hover:bg-white/10">
      <span className="w-10 h-10 rounded-xl bg-[#EDE9FE] dark:bg-[#2E1065] text-[#7C3AED] dark:text-[#8B5CF6] flex items-center justify-center shrink-0">{I.headset({width:20,height:20})}</span>
      <span className="flex-1 text-left text-[15.5px] font-semibold text-[#1E1B4B] dark:text-slate-100">Customer Service</span>
      <span className={"transition-transform text-[#94A3B8] shrink-0 "+(open?'rotate-90':'')}>{I.chevronRight({width:18,height:18})}</span>
    </button>
    {open && <div>
      {CS.email || CS.phone || CS.telegram ? <>
        {CS.phone && sub('bg-[#25D366]', I.messageCircle({width:18,height:18}), 'WhatsApp', 'Tap to chat', 'https://wa.me/'+CS.phone)}
        {CS.telegram && sub('bg-[#229ED9]', I.sendPlane({width:18,height:18}), 'Telegram', 'Tap to chat', 'https://t.me/'+CS.telegram)}
        {supportEmail && sub('bg-[#7C3AED]', I.mail({width:18,height:18}), 'Email', 'Tap to send email', 'mailto:'+supportEmail)}
      </> : <p className="text-[13px] text-[#5B6472] dark:text-slate-400 px-3.5 py-2">Our support email, WhatsApp and Telegram will be added here soon.</p>}
    </div>}
  </div>
}

// Full-height Customer Service side drawer (desktop + mobile): slides in
// from the right like the chat-history panel, rounded left corners,
// backdrop closes it. Only the three contact rows — no fake text, and
// the contact values themselves are never displayed.
function CSDrawer({onClose}){
  const site=useSite(); const supportEmail=site?.support_email||CS.email;
  const row=(bg,icon,label,hint,href)=>(<a key={label} href={href} target="_blank" rel="noreferrer" className="flex items-center gap-3 px-3.5 py-3.5 rounded-2xl bg-transparent dark:bg-transparent border border-[#B8A6E8] dark:border-[#262640] hover:border-[#7C3AED] hover:bg-[#EDE9FE]/60 dark:hover:bg-white/10 transition">
    <span className={"w-11 h-11 rounded-full text-white flex items-center justify-center shrink-0 "+bg}>{icon}</span>
    <span className="flex-1 min-w-0">
      <span className="block text-[15px] font-bold text-[#1E1B4B] dark:text-slate-100">{label}</span>
      <span className="block text-xs text-[#5B6472] dark:text-slate-400 mt-px">{hint}</span>
    </span>
    <span className="text-[#94A3B8] shrink-0">{I.chevronRight({width:18,height:18})}</span>
  </a>);
  return <>
    <div className="fixed inset-0 bg-black/25 z-40" onClick={onClose}/>
    <div className="fixed right-0 top-0 bottom-0 w-[min(320px,85vw)] bg-[#E0D9F7] dark:bg-[#151522] z-50 shadow-2xl rounded-l-[28px] p-5 overflow-y-auto">
      <div className="flex items-center gap-3 mb-5">
        <span className="w-11 h-11 rounded-2xl bg-[#EDE9FE] dark:bg-[#2E1065] text-[#7C3AED] dark:text-[#8B5CF6] flex items-center justify-center shrink-0">{I.headset({width:22,height:22})}</span>
        <h2 className="flex-1 text-lg font-extrabold text-[#1E1B4B] dark:text-slate-100">Customer Service</h2>
        <button aria-label="Close customer service" onClick={onClose} className="w-9 h-9 rounded-full bg-[#EDE9FE] dark:bg-white/10 text-[#5B6472] dark:text-slate-300 flex items-center justify-center shrink-0">{I.x({width:18,height:18})}</button>
      </div>
      <div className="space-y-2.5">
        {CS.phone && row('bg-[#25D366]', I.messageCircle({width:20,height:20}), 'WhatsApp', 'Chat with us', 'https://wa.me/'+CS.phone)}
        {CS.telegram && row('bg-[#229ED9]', I.sendPlane({width:20,height:20}), 'Telegram', 'Chat with us', 'https://t.me/'+CS.telegram)}
        {supportEmail && row('bg-[#7C3AED]', I.mail({width:20,height:20}), 'Email', 'Chat with us', 'mailto:'+supportEmail)}
      </div>
    </div>
  </>;
}
export default function Shell({showNew, onNew}){
  const site=useSite(); const siteName=site?.site_name||'Hunar';
  const [drawer,setDrawer]=useState(false);
  const [csOpen,setCsOpen]=useState(false);
  const [chatting,setChatting]=useState(false);
  const [profileMenu,setProfileMenu]=useState(false);
  const user=getUser(); const loggedIn=!!getToken();
  const logout=()=>{ setProfileMenu(false); setDrawer(false); clearAuth(); nav('/login') };
  useEffect(()=>{ const h=(e)=>setChatting(!!e.detail?.chatting);
    window.addEventListener('hunar:chatting',h);
    return ()=>window.removeEventListener('hunar:chatting',h) },[]);
  const loc=useLocation();
  const nav=useNavigate();
  useEffect(()=>setDrawer(false),[loc.pathname]);
  const isChat = loc.pathname==='/';
  return <div className="flex h-screen overflow-hidden bg-[#EDE9FE] dark:bg-[#0A0A14] text-[#1E1B4B] dark:text-slate-100">
    {/* Desktop rail */}
    <aside className="hidden md:flex w-[66px] shrink-0 flex-col items-center py-3 bg-[#E0D9F7] dark:bg-[#0E0E1A] border-r border-[#DDD6FE] dark:border-[#262640]">
      <img src="/assets/hunar-logo-symbol.png" alt="Hunar" className="w-[38px] h-[38px] object-contain mb-[18px]"/>
      {NAV.map(n=><NavLink key={n.to} to={n.to} end={n.end} title={n.label}
        className={({isActive})=>"w-11 h-11 rounded-[13px] flex items-center justify-center mb-1.5 "+(isActive?'bg-white dark:bg-[#151522] text-[#7C3AED] dark:text-[#8B5CF6] shadow-sm':'text-[#5B6472] dark:text-slate-400 hover:bg-white/50')}>{n.icon({})}</NavLink>)}
      <div className="flex-1"/>
      <button onClick={()=>setCsOpen(true)} title="Customer Service" aria-label="Customer Service" className="w-11 h-11 rounded-[13px] flex items-center justify-center mb-1.5 text-[#5B6472] dark:text-slate-400 hover:bg-white/50">{I.headset({})}</button>
      <NavLink to="/settings" title="Settings" className={({isActive})=>"w-11 h-11 rounded-[13px] flex items-center justify-center "+(isActive?'bg-white dark:bg-[#151522] text-[#7C3AED]':'text-[#5B6472] dark:text-slate-400')}>{I.settings({})}</NavLink>
      {loggedIn && <div className="relative mt-1.5">
        <button onClick={()=>setProfileMenu(!profileMenu)} title="Profile" aria-label="Profile menu" className="w-11 h-11 rounded-full bg-[#DDD6FE] dark:bg-[#2E1065] border border-[#A78BFA] dark:border-[#262640] text-[#4C1D95] dark:text-violet-100 flex items-center justify-center text-[15px] font-extrabold hover:bg-[#CFC4FE] transition">{(user?.name||user?.username||'U').trim().charAt(0).toUpperCase()}</button>
        {profileMenu && <>
          <div className="fixed inset-0 z-40" onClick={()=>setProfileMenu(false)}/>
          <div className="absolute left-[54px] bottom-0 z-50 w-[190px] bg-[#F5F3FF] dark:bg-[#151522] border border-[#DDD6FE] dark:border-[#262640] rounded-2xl shadow-2xl p-2">
            <button onClick={()=>{setProfileMenu(false); nav('/profile')}} className="w-full flex items-center gap-2.5 px-3 py-2.5 rounded-xl text-[13.5px] font-bold text-[#1E1B4B] dark:text-slate-100 hover:bg-[#EDE9FE] dark:hover:bg-white/10 transition">{I.profile({width:17,height:17})} My Profile</button>
            <button onClick={logout} className="w-full flex items-center gap-2.5 px-3 py-2.5 rounded-xl text-[13.5px] font-bold bg-[#DDD6FE] dark:bg-[#6D28D9]/50 border border-[#A78BFA] dark:border-[#8B5CF6]/60 text-[#4C1D95] dark:text-violet-100 hover:bg-[#CFC4FE] transition">{I.logout({width:17,height:17})} Log out</button>
          </div>
        </>}
      </div>}
    </aside>
    <div className="flex-1 min-w-0 flex flex-col relative">
      {/* Mobile top bar */}
      <header className="md:hidden flex items-center justify-center relative px-4 py-3 bg-[#E0D9F7] dark:bg-[#0E0E1A] border-b border-[#DDD6FE] dark:border-[#262640] shrink-0">
        <button aria-label="Menu" onClick={()=>setDrawer(true)} className="absolute left-3 w-9 h-9 flex items-center justify-center text-[#5B6472] dark:text-slate-300">{I.menu({})}</button>
        {loc.pathname==='/' && !chatting && <button data-testid="chats-button-mobile" onClick={()=>window.dispatchEvent(new Event('hunar:history'))} title="Chats" aria-label="Chats" className="absolute right-3 flex items-center gap-1.5 h-9 px-3 rounded-full bg-[#F5F3FF] dark:bg-[#2E1065] border border-[#C4B5FD] dark:border-[#262640] shadow-sm text-[#7C3AED] dark:text-[#8B5CF6] text-[13px] font-bold">{I.messageCircle({width:15,height:15})} Chats</button>}
        <span className="flex items-center gap-2 font-extrabold text-[17px]"><img src="/assets/hunar-logo-symbol.png" alt="" className="w-7 h-7 object-contain"/>{siteName}</span>
      </header>
      {/* Chats: inside the page, top corner right beside where the slim
          side menu ends. Only on Home before chatting starts; hidden
          while chatting (header history button) and on other pages. */}
      {loc.pathname==='/' && !chatting && <button data-testid="chats-button" onClick={()=>window.dispatchEvent(new Event('hunar:history'))} title="Chats" aria-label="Chats" className="absolute left-4 top-4 z-20 hidden md:flex items-center gap-1.5 h-10 px-3.5 rounded-full bg-[#E0D9F7] dark:bg-[#2E1065] border border-[#DDD6FE] dark:border-[#262640] shadow-sm text-[#7C3AED] dark:text-[#8B5CF6] text-[13.5px] font-bold hover:bg-[#DDD6FE] dark:hover:bg-[#3B1470] transition">{I.menu({width:17,height:17})} Chats</button>}
      {site?.announcement_text && <div className="shrink-0 bg-[#7C3AED] text-white text-center text-[13px] font-semibold px-4 py-2">{site.announcement_text}</div>}
      <ReminderPopup/>
      <main className="flex-1 min-h-0 overflow-y-auto pb-[78px] md:pb-0"><Outlet/></main>
      {/* Mobile bottom bar */}
      <nav className="md:hidden fixed bottom-0 inset-x-0 h-16 bg-[#E0D9F7] dark:bg-[#0E0E1A] border-t border-[#DDD6FE] dark:border-[#262640] flex items-center justify-around z-20">
        {[...NAV,{to:'/settings',label:'Settings',icon:I.settings}].map(n=>(
          <NavLink key={n.to} to={n.to} end={n.end} className={({isActive})=>"w-[52px] h-[52px] rounded-[13px] flex items-center justify-center "+(isActive?'bg-white dark:bg-[#151522] text-[#7C3AED] dark:text-[#8B5CF6]':'text-[#5B6472] dark:text-slate-400')}>{n.icon({width:22,height:22})}</NavLink>))}
      </nav>
    </div>
    {/* Mobile drawer — Customer Service only, closes on outside click */}
    {drawer && <>
      <div className="fixed inset-0 bg-black/40 z-30 md:hidden" onClick={()=>setDrawer(false)}/>
      <div className="fixed left-0 top-0 bottom-0 w-[272px] bg-[#E0D9F7] dark:bg-[#151522] z-40 p-3 md:hidden shadow-2xl rounded-r-[20px] flex flex-col">
        <div className="flex items-center gap-2.5 px-1.5 pt-0.5 pb-3.5">
          <img src="/assets/hunar-logo-symbol.png" alt="Hunar" className="w-10 h-10 object-contain"/>
          <span className="flex-1 text-[19px] font-extrabold text-[#1E1B4B] dark:text-slate-100">{siteName}</span>
          <button aria-label="Close menu" onClick={()=>setDrawer(false)} className="w-8 h-8 flex items-center justify-center text-[#5B6472] dark:text-slate-400">{I.x({width:18,height:18})}</button>
        </div>
        <div className="h-px bg-[#C4B5FD] dark:bg-[#262640] mx-1.5 mb-2.5"/>
        <CSBlock/>
        <div className="flex-1"/>
        {loggedIn && <button onClick={logout} className="w-full flex items-center gap-3 px-2.5 py-[11px] rounded-xl hover:bg-[#EDE9FE]/60 dark:hover:bg-white/10">
          <span className="w-10 h-10 rounded-xl bg-[#EDE9FE] dark:bg-[#2E1065] text-[#7C3AED] dark:text-[#8B5CF6] flex items-center justify-center shrink-0">{I.logout({width:20,height:20})}</span>
          <span className="flex-1 text-left text-[15.5px] font-semibold text-[#1E1B4B] dark:text-slate-100">Log out</span>
        </button>}
      </div>
    </>}
    {csOpen && <CSDrawer onClose={()=>setCsOpen(false)}/>}
  </div>
}
export { CSBlock };
