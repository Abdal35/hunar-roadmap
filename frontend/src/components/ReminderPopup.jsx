import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import api, { getToken } from '../api';
import I from './icons';
// Global toast, non-modal, no scrim. Shows only with a pending task and
// only if not dismissed this session. Never shown to a guest (no token):
// a guest has no tasks, and the reminder must not show personal data.
// No sample fallback: if the backend cannot be reached, nothing shows.
export default function ReminderPopup(){
  const [rem,setRem]=useState(null);
  const [dismissed,setDismissed]=useState(()=>sessionStorage.getItem('hunar-reminder-dismissed')==='1');
  useEffect(()=>{
    if(!getToken() || dismissed) return;
    let live=true;
    api.getReminders().then(r=>{ if(live && Array.isArray(r) && r.length) setRem(r[0]) })
      .catch(()=>{ /* no reminder when the backend is unreachable */ });
    return ()=>{ live=false };
  },[dismissed]);
  if(!getToken() || !rem || dismissed) return null;
  const dismiss=()=>{ setDismissed(true); sessionStorage.setItem('hunar-reminder-dismissed','1') };
  return <div className="fixed z-40 right-4 bottom-[76px] md:bottom-5 md:right-5 left-4 md:left-auto md:w-[340px] bg-white dark:bg-[#151522] border border-[#DDD6FE] dark:border-[#262640] rounded-2xl shadow-2xl p-4">
    <div className="flex items-start justify-between gap-2">
      <div className="flex items-center gap-2"><span className="w-9 h-9 rounded-xl bg-[#EDE9FE] dark:bg-[#2E1065] text-[#7C3AED] dark:text-[#8B5CF6] flex items-center justify-center">{I.bell({width:18,height:18})}</span>
        <div><p className="text-[13px] font-bold">Reminder · 1 task pending</p><p className="text-xs text-[#5B6472] dark:text-slate-400">Day {rem.day} assignment</p></div></div>
      <button onClick={dismiss} aria-label="Dismiss" className="text-[#5B6472] dark:text-slate-400">{I.x({width:18,height:18})}</button>
    </div>
    <p className="text-[13.5px] mt-2.5 leading-snug">{rem.title}. {rem.detail||'Finish it today to keep your streak going.'}</p>
    <div className="flex gap-2 mt-3">
      <Link to="/tasks" onClick={dismiss} className="flex-1 text-center bg-[#7C3AED] text-white text-[13px] font-bold py-2.5 rounded-full">Open Tasks</Link>
      <button onClick={dismiss} className="flex-1 bg-[#EDE9FE] dark:bg-white/10 text-[#7C3AED] dark:text-[#8B5CF6] text-[13px] font-bold py-2.5 rounded-full">Later</button>
    </div>
  </div>
}
