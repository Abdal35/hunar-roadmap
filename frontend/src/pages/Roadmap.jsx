import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import api from '../api';
import { allDays } from '../data';
import I from '../components/icons';

export default function Roadmap(){
  const [roadmap,setRoadmap]=useState(null); const [loading,setLoading]=useState(true);
  const [loadError,setLoadError]=useState(false);
  // Done days come from the BACKEND (progress), never a pre-filled list —
  // Day 1 used to be checked by default here. Local storage is only an
  // offline cache of what the backend already confirmed.
  const [done,setDone]=useState(()=>{ try{ const raw=localStorage.getItem('hunar-done-days'); return raw?JSON.parse(raw):[] }catch{ return [] } });
  const [currentDay,setCurrentDay]=useState(1);
  const [openDay,setOpenDay]=useState(1); const [mobileDay,setMobileDay]=useState(null);
  const [msg,setMsg]=useState('');
  useEffect(()=>{ api.getRoadmap().then(d=>{ setRoadmap(d.roadmap||null); setLoading(false) }).catch(()=>{ setLoadError(true); setLoading(false) });
    api.getProgress().then(p=>{ if(Array.isArray(p.days_done)) { setDone(p.days_done); try{ localStorage.setItem('hunar-done-days',JSON.stringify(p.days_done)) }catch{} } if(p.current_day){ setCurrentDay(p.current_day); setOpenDay(p.current_day) } }).catch(()=>{}) },[]);
  if(loading) return <div className="p-8 text-center text-[#5B6472]">Loading your roadmap…</div>;
  if(loadError) return <div className="max-w-[780px] mx-auto px-5 py-16 text-center">
    <h1 className="text-2xl font-extrabold">Could not load your roadmap</h1>
    <p className="text-[#5B6472] dark:text-slate-400 mt-2">The backend is not reachable. Please try again.</p></div>;
  if(loading) return <div className="p-8 text-center text-[#5B6472]">Loading your roadmap…</div>;
  if(!roadmap) return <div className="max-w-[780px] mx-auto px-5 py-16 text-center">
    <img src="/assets/hunar-logo-symbol.png" alt="" className="w-16 h-16 object-contain mx-auto mb-4"/>
    <h1 className="text-2xl font-extrabold">No roadmap yet</h1>
    <p className="text-[#5B6472] dark:text-slate-400 mt-2">Tell Hunar your goal in chat and your day-by-day roadmap will appear here.</p>
    <Link to="/" className="inline-block mt-5 bg-[#7C3AED] text-white font-bold px-6 py-3 rounded-full">Generate one in chat →</Link></div>;

  const days=allDays(roadmap); const total=roadmap.total_days||days.length||60;
  const doneCount=done.length; const pct=Math.round(doneCount/total*100);
  const markDone=async(day)=>{
    try{ await api.markDone(day) }catch{ /* offline: local only */ }
    if(!done.includes(day)){ const n=[...done,day]; setDone(n); localStorage.setItem('hunar-done-days',JSON.stringify(n)); setMsg('Day '+day+' marked as done — nice work!') }
  };
  const DayDetail=({d,weekTitle})=>(
    <div className="mt-3 bg-[#F5F3FF] dark:bg-white/5 rounded-xl p-4 text-left">
      <p className="text-xs font-extrabold tracking-wider text-[#7C3AED] dark:text-[#8B5CF6]">WHAT YOU'LL LEARN</p>
      <ul className="mt-1.5 space-y-1 text-sm">{(d.learn||[]).map((l,i)=><li key={i} className="flex gap-2"><span className="text-[#7C3AED]">•</span>{l}</li>)}</ul>
      {d.video && <><p className="text-xs font-extrabold tracking-wider text-[#7C3AED] dark:text-[#8B5CF6] mt-4">WATCH</p>
        <a href={d.video.url} target="_blank" rel="noreferrer" className="flex items-center gap-3 mt-1.5 bg-white dark:bg-[#151522] border border-[#DDD6FE] dark:border-[#262640] rounded-xl p-3">
          <span className="w-9 h-9 rounded-full bg-[#7C3AED] text-white flex items-center justify-center shrink-0">{I.play({width:14,height:14})}</span>
          <span className="flex-1 min-w-0"><b className="block text-sm truncate">{d.video.title}</b><span className="text-xs text-[#5B6472] dark:text-slate-400">{d.video.source} · YouTube · {d.video.duration} · Free</span></span><span className="text-[#7C3AED] text-sm font-bold">Watch</span></a></>}
      <p className="text-xs font-extrabold tracking-wider text-[#7C3AED] dark:text-[#8B5CF6] mt-4">READ &amp; LINKS</p>
      <div className="mt-1.5 space-y-1.5">{(d.links||[]).map((l,i)=><a key={i} href={l.url} target="_blank" rel="noreferrer" className="flex justify-between bg-white dark:bg-[#151522] border border-[#DDD6FE] dark:border-[#262640] rounded-xl px-3.5 py-2.5 text-sm font-semibold">{l.label}<span className="text-[#7C3AED]">Open ↗</span></a>)}</div>
      <p className="text-xs font-extrabold tracking-wider text-[#7C3AED] dark:text-[#8B5CF6] mt-4">ASSIGNMENT</p>
      <p className="text-sm mt-1">{d.assignment}</p>
      <div className="flex gap-2 mt-3 flex-wrap">
        <label className="flex items-center gap-1.5 text-[13px] font-bold text-[#7C3AED] bg-white dark:bg-[#151522] border border-[#DDD6FE] dark:border-[#262640] px-3 py-2 rounded-full cursor-pointer">{I.upload({width:14,height:14})} Upload file<input type="file" className="hidden"/></label>
        <label className="flex items-center gap-1.5 text-[13px] font-bold text-[#7C3AED] bg-white dark:bg-[#151522] border border-[#DDD6FE] dark:border-[#262640] px-3 py-2 rounded-full cursor-pointer">{I.image({width:14,height:14})} Share picture<input type="file" accept="image/*" className="hidden"/></label>
      </div>
      <button onClick={()=>markDone(d.day)} disabled={done.includes(d.day)} className="w-full mt-3 bg-[#7C3AED] text-white font-bold py-3 rounded-full text-sm disabled:opacity-60">{done.includes(d.day)?'✓ Day '+d.day+' done':'I finished Day '+d.day+' — mark as done'}</button>
    </div>);

  // Mobile dedicated day screen (390x844)
  if(mobileDay){
    const d=days.find(x=>x.day===mobileDay) || days[0];
    return <div className="md:hidden min-h-full bg-[#EDE9FE] dark:bg-[#0A0A14] px-4 py-4">
      <button onClick={()=>setMobileDay(null)} className="flex items-center gap-2 bg-white dark:bg-[#151522] border border-[#DDD6FE] dark:border-[#262640] rounded-full px-4 py-2 text-sm font-bold shadow-sm">{I.arrowLeft({width:16,height:16})} Back to roadmap</button>
      <p className="text-xs font-extrabold tracking-wider text-[#7C3AED] dark:text-[#8B5CF6] mt-5">DAY {d.day} · WEEK {d.week} · {d.day===currentDay?'TODAY':done.includes(d.day)?'DONE':'UPCOMING'}</p>
      <h1 className="text-[22px] font-extrabold mt-1 leading-tight">{d.title}</h1>
      <p className="text-sm text-[#5B6472] dark:text-slate-400 mt-1">{roadmap.title} · Week {d.week} — {d.weekTitle} · Day {d.day} of {total} · {pct}% done</p>
      <DayDetail d={d}/>
    </div>
  }

  return <div className="w-full max-w-[780px] mx-auto px-4 md:px-6 py-5 md:py-6">
    <div className="bg-white dark:bg-[#151522] border border-[#DDD6FE] dark:border-[#262640] rounded-2xl p-5 shadow-sm">
      <p className="text-[11.5px] font-extrabold tracking-[.12em] text-[#7C3AED] dark:text-[#8B5CF6]">MY LEARNING PATH</p>
      <h1 className="text-[26px] font-extrabold mt-1">Your Roadmap</h1>
      <p className="text-sm text-[#5B6472] dark:text-slate-400 mt-1">{[roadmap.title, roadmap.duration, total+' days', roadmap.level].filter(Boolean).join(' · ')}</p>
      <div className="flex items-center gap-3 mt-3"><div className="flex-1 h-[7px] rounded-full bg-[#EDE9FE] dark:bg-white/10 overflow-hidden"><i className="block h-full bg-[#7C3AED]" style={{width:pct+'%'}}/></div><span className="text-sm font-bold">{pct}% done · {doneCount} of {total} days</span></div>
      <div className="flex items-center justify-between mt-3"><span className="text-sm text-[#5B6472] dark:text-slate-400">Continue Day {currentDay}</span><button onClick={()=>setMobileDay(currentDay)} className="md:hidden bg-[#7C3AED] text-white text-[13px] font-bold px-4 py-2 rounded-full">Open Day {currentDay} →</button><Link to="/tasks" className="hidden md:inline-block bg-[#7C3AED] text-white text-[13px] font-bold px-4 py-2 rounded-full">Continue Day {currentDay} →</Link></div>
      {msg && <p className="text-green-600 text-sm font-semibold mt-2">{msg}</p>}
    </div>
    <div className="flex gap-2 mt-5 overflow-x-auto pb-1">{Array.from({length:8},(_,i)=>i+1).map(w=><button key={w} onClick={()=>{ const el=document.getElementById('week-'+w); el?.scrollIntoView({behavior:'smooth'}) }} className={"shrink-0 px-3.5 py-2 rounded-full text-[13px] font-bold border "+(w===1?'bg-[#7C3AED] text-white border-[#7C3AED]':'bg-white dark:bg-[#151522] border-[#DDD6FE] dark:border-[#262640] text-[#5B6472] dark:text-slate-300')}>W{w}</button>)}</div>
    <p className="text-[13px] text-[#5B6472] dark:text-slate-400 mt-3 mb-4">Tap any day to see its video, links &amp; assignment.</p>
    {(roadmap.months||[]).map((m,mi)=><div key={mi} className="mb-6">
      <p className="text-xs font-extrabold tracking-wider text-[#7C3AED] dark:text-[#8B5CF6] mb-3">{m.title}</p>
      <div className="relative pl-6 border-l-2 border-[#DDD6FE] dark:border-[#262640]">
      {m.weeks.map(w=><div key={w.week} id={'week-'+w.week} className="relative mb-4">
        <span className="absolute -left-[37px] top-4 w-6 h-6 rounded-full bg-[#7C3AED] text-white text-xs font-bold flex items-center justify-center">{w.week}</span>
        <div className="bg-white dark:bg-[#151522] border border-[#DDD6FE] dark:border-[#262640] rounded-2xl p-4 shadow-sm">
          <div className="flex items-start justify-between gap-2"><div><h3 className="font-bold">Week {w.week} — {w.title}</h3><p className="text-[13px] text-[#5B6472] dark:text-slate-400 mt-0.5">{w.description ? w.description+' · ' : ''}{w.days.length} days</p></div><span className="text-xs font-bold text-[#7C3AED] bg-[#EDE9FE] dark:bg-[#2E1065] rounded-full px-2.5 py-1 whitespace-nowrap">{w.days.filter(d=>done.includes(d.day)).length} of {w.days.length} done</span></div>
          <div className="mt-3 space-y-2">{w.days.map(d=>{
            const isDone=done.includes(d.day), isToday=d.day===currentDay;
            return <div key={d.day}>
              <button onClick={()=>{ if(window.innerWidth<=700){ setMobileDay(d.day) } else setOpenDay(openDay===d.day?null:d.day) }} className={"w-full flex items-center gap-3 text-left rounded-xl px-3 py-2.5 border "+(isToday?'border-[#7C3AED] bg-[#F5F3FF] dark:bg-[#2E1065]/40':'border-[#DDD6FE] dark:border-[#262640] bg-white dark:bg-[#151522]')}>
                <span className={"w-6 h-6 rounded-full flex items-center justify-center text-xs font-bold shrink-0 "+(isDone?'bg-[#7C3AED] text-white':isToday?'border-2 border-[#7C3AED] text-[#7C3AED]':'border border-[#DDD6FE] dark:border-[#262640] text-[#5B6472]')}>{isDone?'✓':''}</span>
                <span className="flex-1 min-w-0"><b className="block text-sm truncate">Day {d.day} — {d.title}</b><span className="text-xs text-[#5B6472] dark:text-slate-400">{isDone?'Done':isToday?'Today':'Day '+d.day}</span></span>
                <span className="text-[#7C3AED] text-sm">{openDay===d.day?'▾':'▸'}</span>
              </button>
              {openDay===d.day && <div className="hidden md:block"><DayDetail d={d}/></div>}
            </div>})}</div>
        </div>
      </div>)}
      </div>
    </div>)}
  </div>
}
