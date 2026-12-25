import { useEffect, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import api, { getToken } from '../api';
import I from './icons';
import { useSettings } from '../theme';
// Slim light-lavender header bars (not popups): each notification the user
// turned ON in Settings shows here, and only that one. Dismissal is
// per-type per-day, so a bar can return tomorrow. Never shown to a guest;
// no sample fallback if the backend is unreachable.
//  - assign_rem   : pending-task reminder (real pending task)
//  - streak_rem   : streak at risk (streak > 0, today not done yet)
//  - daily_report : today's real report, from 9:00 PM
//  - weekly       : this week's real summary, Sunday from 6:00 PM
//  - reminder_time: at/after the chosen time, a browser notification
//    (once a day, only if notification permission was granted)
//  - perm_notif off disables all of the above; sound beeps on a new bar.
// Each bar auto-dismisses after 5 seconds if the user does not cross it
// (hover/focus pauses the countdown so Start stays clickable). Auto-dismiss
// counts as dismissed for the day, same as pressing the cross.
const AUTO_DISMISS_MS=5000;
const dayStr=()=>new Date().toISOString().slice(0,10);
const dismissKey=(kind)=>'hunar-notif-dismissed-'+kind+'-'+dayStr();
function NotificationBar({b,onDismiss}){
  const [paused,setPaused]=useState(false);
  const remaining=useRef(AUTO_DISMISS_MS);
  const startedAt=useRef(null);
  useEffect(()=>{
    if(paused) return;
    startedAt.current=Date.now();
    const id=setTimeout(()=>onDismiss(b.kind),remaining.current);
    return ()=>{ clearTimeout(id); remaining.current=Math.max(0,remaining.current-(Date.now()-startedAt.current)); };
  },[paused,b.kind]);
  return <div onMouseEnter={()=>setPaused(true)} onMouseLeave={()=>setPaused(false)}
    onFocus={()=>setPaused(true)} onBlur={()=>setPaused(false)}
    className="relative bg-[#E0D9F7]/95 dark:bg-[#1B1B2E]/95 backdrop-blur border-b border-[#C4B5FD] dark:border-[#262640] shadow-sm">
    <div className="max-w-[940px] mx-auto px-4 md:px-6 min-h-10 py-1.5 flex items-center gap-2.5">
      <span className="text-[#7C3AED] dark:text-[#8B5CF6] shrink-0">{I.bell({width:16,height:16})}</span>
      <p className="flex-1 min-w-0 text-[13px] text-[#1E1B4B] dark:text-slate-100"><span className="font-bold">{b.label}</span> {b.text}</p>
      <Link to={b.to} onClick={()=>onDismiss(b.kind)} className="shrink-0 bg-[#7C3AED] text-white text-xs font-bold px-3 py-1.5 rounded-full">{b.cta}</Link>
      <button onClick={()=>onDismiss(b.kind)} aria-label="Dismiss" className="shrink-0 w-7 h-7 rounded-full hover:bg-white/60 dark:hover:bg-white/10 text-[#5B6472] dark:text-slate-300 flex items-center justify-center">{I.x({width:15,height:15})}</button>
    </div>
    <div aria-hidden="true" className="absolute bottom-0 left-0 h-[2px] bg-[#7C3AED]/60 dark:bg-[#8B5CF6]/70"
      style={{animation:`hunar-notif-shrink ${AUTO_DISMISS_MS}ms linear forwards`,animationPlayState:paused?'paused':'running'}}/>
  </div>
}
export default function ReminderPopup(){
  const [settings]=useSettings();
  const on=(k,d=true)=>settings[k]===undefined?d:!!settings[k];
  const permOn=on('perm_notif');
  const [rem,setRem]=useState(null);
  const [siteReminders,setSiteReminders]=useState(true);
  useEffect(()=>{ api.authConfig().then(c=>setSiteReminders(!c.site||c.site.reminders_enabled!==false)).catch(()=>{}) },[]);
  const [prog,setProg]=useState(null);
  const [now,setNow]=useState(()=>new Date());
  const [dismissed,setDismissed]=useState(()=>{ const o={}; try{ for(const k of ['assign','streak','daily','weekly']) o[k]=localStorage.getItem(dismissKey(k))==='1' }catch(e){} return o });
  // Re-check the clock every minute so daily/weekly/reminder-time bars
  // appear at their time without a refresh.
  useEffect(()=>{ const id=setInterval(()=>setNow(new Date()),60000); return ()=>clearInterval(id) },[]);
  useEffect(()=>{
    if(!getToken() || !permOn) return;
    let live=true;
    if(on('assign_rem')) api.getReminders().then(r=>{ if(live && Array.isArray(r) && r.length) setRem(r[0]) }).catch(()=>{});
    if(on('streak_rem')||on('daily_report')||on('weekly')) api.getProgress().then(p=>{ if(live) setProg(p) }).catch(()=>{});
    return ()=>{ live=false };
  },[permOn,settings.assign_rem,settings.streak_rem,settings.daily_report,settings.weekly]);

  const bars=[];
  if(permOn && on('assign_rem') && rem && !dismissed.assign)
    bars.push({kind:'assign',label:'Reminder:',text:`Day ${rem.day} task pending — ${rem.detail || rem.title}`,to:'/tasks',cta:'Start'});
  if(permOn && on('streak_rem') && prog && prog.streak>0 && prog.today_total>0 && prog.today_done===0 && !dismissed.streak)
    bars.push({kind:'streak',label:'Streak:',text:`Your ${prog.streak}-day streak is at risk — finish today's task to keep it alive.`,to:'/tasks',cta:'Start'});
  if(permOn && on('daily_report') && prog && prog.today_total>0 && now.getHours()>=21 && !dismissed.daily)
    bars.push({kind:'daily',label:'Daily report:',text:`Today you finished ${prog.today_done} of ${prog.today_total} tasks · ${prog.percent}% of your roadmap done.`,to:'/tasks',cta:'View report'});
  if(permOn && on('weekly') && prog && now.getDay()===0 && now.getHours()>=18 && !dismissed.weekly){
    const doneDays=(prog.week_days||[]).filter(d=>d.done).length;
    bars.push({kind:'weekly',label:'Weekly summary:',text:`This week you studied on ${doneDays} of 7 days · streak ${prog.streak} day${prog.streak===1?'':'s'}.`,to:'/tasks',cta:'View report'});
  }

  // Sound: one short beep when a new bar first appears (Settings -> sound).
  const barKinds=bars.map(b=>b.kind).join(',');
  useEffect(()=>{ if(barKinds && settings.sound){ try{ const ctx=new (window.AudioContext||window.webkitAudioContext)(); const o=ctx.createOscillator(); o.frequency.value=880; o.connect(ctx.destination); o.start(); o.stop(ctx.currentTime+0.15); }catch(e){} } },[barKinds]);

  // Reminder time (Settings -> Learning): once a day at/after the chosen
  // time, if a task is still pending and the browser granted permission.
  useEffect(()=>{
    if(!permOn || !rem || !('Notification' in window) || Notification.permission!=='granted') return;
    const t=settings.reminder_time||'18:00';
    const [h,m]=t.split(':').map(Number);
    if(now.getHours()*60+now.getMinutes() < h*60+(m||0)) return;
    const key='hunar-reminder-notified-'+dayStr();
    try{ if(localStorage.getItem(key)==='1') return; localStorage.setItem(key,'1') }catch(e){}
    try{ new Notification('Hunar reminder',{body:`Day ${rem.day} task pending — ${rem.detail || rem.title}`}) }catch(e){}
  },[now,rem,permOn,settings.reminder_time]);

  if(!getToken() || !siteReminders || bars.length===0) return null;
  const dismiss=(kind)=>{ setDismissed(d=>({...d,[kind]:true})); try{ localStorage.setItem(dismissKey(kind),'1') }catch(e){} };
  return <div className="relative z-30 shrink-0">
    <style>{`@keyframes hunar-notif-shrink{from{width:100%}to{width:0%}}`}</style>
    {bars.map(b=><NotificationBar key={b.kind} b={b} onDismiss={dismiss}/>)}
  </div>
}
