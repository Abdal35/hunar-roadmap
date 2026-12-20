import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import api, { getToken } from '../api';
import I from './icons';
import { useSettings } from '../theme';
// Slim light-lavender header bar (not a popup): stays at the top until the
// user closes it with X. Dismissal is per-day, so it can return tomorrow.
// Never shown to a guest; no sample fallback if backend unreachable.
const dayKey=()=>'hunar-reminder-dismissed-'+new Date().toISOString().slice(0,10);
export default function ReminderPopup(){
  const [settings]=useSettings(); const enabled=settings.assign_rem!==false && settings.perm_notif!==false;
  const [rem,setRem]=useState(null);
  const [dismissed,setDismissed]=useState(()=>{ try{ return localStorage.getItem(dayKey())==='1' }catch(e){ return false } });
  useEffect(()=>{
    if(!getToken() || dismissed || !enabled) return;
    let live=true;
    api.getReminders().then(r=>{ if(live && Array.isArray(r) && r.length) setRem(r[0]) }).catch(()=>{});
    return ()=>{ live=false };
  },[dismissed,enabled]);
  useEffect(()=>{ if(rem && enabled && settings.sound){ try{ const ctx=new (window.AudioContext||window.webkitAudioContext)(); const o=ctx.createOscillator(); o.frequency.value=880; o.connect(ctx.destination); o.start(); o.stop(ctx.currentTime+0.15); }catch(e){} } },[rem]);
  if(!getToken() || !rem || dismissed || !enabled) return null;
  const dismiss=()=>{ setDismissed(true); try{ localStorage.setItem(dayKey(),'1') }catch(e){} };
  return <div className="relative z-30 shrink-0 bg-[#E0D9F7]/95 dark:bg-[#1B1B2E]/95 backdrop-blur border-b border-[#C4B5FD] dark:border-[#262640] shadow-sm">
    <div className="max-w-[1200px] mx-auto px-4 md:px-6 h-10 flex items-center gap-2.5">
      <span className="text-[#7C3AED] dark:text-[#8B5CF6] shrink-0">{I.bell({width:16,height:16})}</span>
      <p className="flex-1 min-w-0 truncate text-[13px] text-[#1E1B4B] dark:text-slate-100"><span className="font-bold">Reminder:</span> Day {rem.day} task pending — {rem.detail || rem.title}</p>
      <Link to="/tasks" onClick={dismiss} className="shrink-0 bg-[#7C3AED] text-white text-xs font-bold px-3 py-1.5 rounded-full">Start</Link>
      <button onClick={dismiss} aria-label="Dismiss reminder" className="shrink-0 w-7 h-7 rounded-full hover:bg-white/60 dark:hover:bg-white/10 text-[#5B6472] dark:text-slate-300 flex items-center justify-center">{I.x({width:15,height:15})}</button>
    </div>
  </div>
}
