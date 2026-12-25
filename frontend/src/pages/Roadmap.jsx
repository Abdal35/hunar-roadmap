import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import api from '../api';
import { allDays } from '../data';
import I from '../components/icons';
import { useSettings } from '../theme';

// Resource rows show the link's TITLE, never the raw URL (a long URL used to
// spill out of the box and over the Open button on mobile). When the saved
// label is missing or is itself a URL, build a clean title from the address:
// site name + page name, e.g. "Mozilla — Label element" or "Notes (PDF)".
function linkTitle(l){
  const label=(l?.label||'').trim();
  const urlLike=/^(https?:\/\/|www\.)/i.test(label)||(!/\s/.test(label)&&/^[^\s]+\.[a-z]{2,}(\/\S*)?$/i.test(label));
  if(label&&!urlLike) return label.replace(/\s*https?:\/\/\S+/gi,'').trim()||label;
  try{
    const u=new URL(l.url); const host=u.hostname.replace(/^www\./,'');
    const site=host.split('.').slice(0,-1).pop()||host;
    const siteName=site.charAt(0).toUpperCase()+site.slice(1);
    const seg=decodeURIComponent(u.pathname.split('/').filter(Boolean).pop()||'');
    const isPdf=/\.pdf$/i.test(seg);
    const page=seg.replace(/\.(pdf|html?|php|aspx?)$/i,'').replace(/[-_+]+/g,' ').trim();
    const pageName=page?page.charAt(0).toUpperCase()+page.slice(1):'';
    return (pageName&&pageName.toLowerCase()!==site.toLowerCase()?siteName+' — '+pageName:siteName)+(isPdf?' (PDF)':'');
  }catch{ return 'Study resource' }
}


function SubmitAssignment({day,onSubmit}){
  const [settings]=useSettings(); const camOff=settings.perm_cam===false;
  const [link,setLink]=useState(''); const [busy,setBusy]=useState(false); const [note,setNote]=useState('');
  const sendFile=async(f)=>{ if(!f) return; setBusy(true); setNote('');
    try{ const fd=new FormData(); fd.append('file',f); await onSubmit(day,fd); setNote('Submitted: '+f.name) }
    catch{ setNote('Could not submit — please try again.') } setBusy(false) };
  const sendLink=async()=>{ const v=link.trim(); if(!v) return; setBusy(true); setNote('');
    try{ await onSubmit(day,{link:v}); setNote('Link submitted.'); setLink('') }
    catch{ setNote('Could not submit — please try again.') } setBusy(false) };
  return <div className="mt-3">
    <p className="text-xs font-extrabold tracking-wider text-[#7C3AED] dark:text-[#8B5CF6]">SUBMIT ASSIGNMENT</p>
    <div className="flex gap-2 mt-2 flex-wrap">
      <label className="flex items-center gap-1.5 text-[13px] font-bold text-[#7C3AED] bg-white dark:bg-[#151522] border border-[#DDD6FE] dark:border-[#262640] px-3 py-2 rounded-full cursor-pointer">{I.upload({width:14,height:14})} Upload file<input type="file" accept=".pdf,.xls,.xlsx,.doc,.docx" className="hidden" disabled={busy} onChange={e=>sendFile(e.target.files?.[0])}/></label>
      <label title={camOff?'Camera / picture is off in Settings → Permissions':''} className={"flex items-center gap-1.5 text-[13px] font-bold text-[#7C3AED] bg-white dark:bg-[#151522] border border-[#DDD6FE] dark:border-[#262640] px-3 py-2 rounded-full "+(camOff?'opacity-50 cursor-not-allowed':'cursor-pointer')}>{I.image({width:14,height:14})} Share picture<input type="file" accept="image/*" className="hidden" disabled={busy||camOff} onChange={e=>sendFile(e.target.files?.[0])}/></label>
    </div>
    <div className="flex gap-2 mt-2">
      <input value={link} onChange={e=>setLink(e.target.value)} placeholder="Paste assignment link (Drive, GitHub…)" className="flex-1 min-w-0 bg-white dark:bg-[#151522] border border-[#DDD6FE] dark:border-[#262640] rounded-full px-3.5 py-2 text-sm"/>
      <button onClick={sendLink} disabled={busy||!link.trim()} className="shrink-0 bg-[#7C3AED] text-white text-[13px] font-bold px-4 py-2 rounded-full disabled:opacity-50">{busy?'Sending…':'Submit link'}</button>
    </div>
    {note && <p className="text-[13px] font-semibold text-green-600 mt-2">{note}</p>}
  </div>
}

export default function Roadmap(){
  const [roadmap,setRoadmap]=useState(null); const [loading,setLoading]=useState(true);
  const [loadError,setLoadError]=useState(false);
  // Done days come from the BACKEND (progress), never a pre-filled list —
  // Day 1 used to be checked by default here. Local storage is only an
  // offline cache of what the backend already confirmed.
  const [done,setDone]=useState(()=>{ try{ const raw=localStorage.getItem('hunar-done-days'); return raw?JSON.parse(raw):[] }catch{ return [] } });
  const [currentDay,setCurrentDay]=useState(1);
  const [openDay,setOpenDay]=useState(null);
  const [mobileDetail,setMobileDetail]=useState(null);
  const [msg,setMsg]=useState('');
  useEffect(()=>{ api.getRoadmap().then(d=>{ setRoadmap(d.roadmap||null); setLoading(false) }).catch(()=>{ setLoadError(true); setLoading(false) });
    api.getProgress().then(p=>{ if(Array.isArray(p.days_done)) { setDone(p.days_done); try{ localStorage.setItem('hunar-done-days',JSON.stringify(p.days_done)) }catch{} } if(p.current_day){ setCurrentDay(p.current_day) } }).catch(()=>{}) },[]);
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
  const weekOfDay=(day)=>{ for(const m of (roadmap.months||[])) for(const w of m.weeks) if(w.days.some(d=>d.day===day)) return w; return null };
  const dayObj=(day)=>days.find(d=>d.day===day);
  const toggleDay=(day)=>{
    // Mobile: tapping a day opens its full detail view (with Back to roadmap),
    // as it worked before. Desktop keeps the inline accordion.
    if(window.matchMedia('(max-width: 767px)').matches){
      const d=dayObj(day); if(!d) return;
      setMobileDetail({d,week:weekOfDay(day)});
      setTimeout(()=>window.scrollTo({top:0}),30);
      return;
    }
    const next=openDay===day?null:day; setOpenDay(next);
    if(next) setTimeout(()=>document.getElementById('day-'+next)?.scrollIntoView({behavior:'smooth',block:'start'}),60) };
  const backToRoadmap=()=>{ const day=mobileDetail?.d?.day; setMobileDetail(null);
    if(day) setTimeout(()=>document.getElementById('day-'+day)?.scrollIntoView({block:'center'}),60) };
  const submitAssignment=async(day,payload)=>{ await api.submitTask(day,payload); setMsg('Day '+day+' assignment submitted — nice work!') };
  const DayDetail=({d,weekTitle,flat})=>(
    <div className={(flat?'':'mt-3 bg-[#F5F3FF] dark:bg-white/5 rounded-xl p-4 ')+"text-left"}>
      <p className="text-xs font-extrabold tracking-wider text-[#7C3AED] dark:text-[#8B5CF6]">WHAT YOU'LL LEARN</p>
      <ul className="mt-1.5 space-y-1 text-sm">{(d.learn||[]).map((l,i)=><li key={i} className="flex gap-2"><span className="text-[#7C3AED] shrink-0">•</span><span className="flex-1 min-w-0 break-words">{l}</span></li>)}</ul>
      {d.video && <><p className="text-xs font-extrabold tracking-wider text-[#7C3AED] dark:text-[#8B5CF6] mt-4">WATCH</p>
        <a href={d.video.url} target="_blank" rel="noreferrer" className="flex items-center gap-3 mt-1.5 bg-white dark:bg-[#151522] border border-[#DDD6FE] dark:border-[#262640] rounded-xl p-3">
          <span className="w-9 h-9 rounded-full bg-[#7C3AED] text-white flex items-center justify-center shrink-0">{I.play({width:14,height:14})}</span>
          <span className="flex-1 min-w-0"><b className="block text-sm truncate">{d.video.title}</b><span className="block text-xs text-[#5B6472] dark:text-slate-400 truncate">{d.video.source} · YouTube · {d.video.duration} · Free</span></span><span className="text-[#7C3AED] text-sm font-bold shrink-0 whitespace-nowrap">Watch</span></a></>}
      <p className="text-xs font-extrabold tracking-wider text-[#7C3AED] dark:text-[#8B5CF6] mt-4">STUDY RESOURCES</p>
      <div className="mt-1.5 space-y-1.5">{(d.links||[]).map((l,i)=><a key={i} href={l.url} target="_blank" rel="noreferrer" className="flex items-center gap-3 bg-white dark:bg-[#151522] border border-[#DDD6FE] dark:border-[#262640] rounded-xl px-3.5 py-2.5 text-sm font-semibold"><span className="flex-1 min-w-0 break-words [overflow-wrap:anywhere]">{linkTitle(l)}</span><span className="text-[#7C3AED] shrink-0 whitespace-nowrap">Open ↗</span></a>)}</div>
      <p className="text-xs font-extrabold tracking-wider text-[#7C3AED] dark:text-[#8B5CF6] mt-4">ASSIGNMENT</p>
      <p className="text-sm mt-1 break-words">{d.assignment}</p>
      <SubmitAssignment day={d.day} onSubmit={submitAssignment}/>
      <button onClick={()=>markDone(d.day)} disabled={done.includes(d.day)} className="w-full mt-3 bg-[#7C3AED] text-white font-bold py-3 rounded-full text-sm disabled:opacity-60">{done.includes(d.day)?'✓ Day '+d.day+' done':'I finished Day '+d.day+' — mark as done'}</button>
    </div>);

  return <>
    {mobileDetail && <div className="md:hidden w-full max-w-[1100px] mx-auto px-4 py-4">
      <button onClick={backToRoadmap} className="flex items-center gap-2 bg-[#7C3AED] text-white text-sm font-bold pl-3 pr-5 py-2.5 rounded-full shadow-sm active:scale-[.98] transition"><span className="text-base leading-none">←</span> Back to roadmap</button>
      <p className="text-xs font-extrabold tracking-wider text-[#7C3AED] dark:text-[#8B5CF6] mt-5">DAY {mobileDetail.d.day}{mobileDetail.week?' · WEEK '+mobileDetail.week.week:''}{mobileDetail.d.day===currentDay?' · TODAY':''}</p>
      <h1 className="text-[26px] font-extrabold leading-tight mt-1">{mobileDetail.d.title}</h1>
      <p className="text-sm text-[#5B6472] dark:text-slate-400 mt-1.5">{[roadmap.title, mobileDetail.week?('Week '+mobileDetail.week.week+' — '+mobileDetail.week.title):null, 'Day '+mobileDetail.d.day+' of '+total, pct+'% done'].filter(Boolean).join(' · ')}</p>
      {msg && <p className="text-green-600 text-sm font-semibold mt-3">{msg}</p>}
      <div className="bg-white dark:bg-[#151522] border border-[#DDD6FE] dark:border-[#262640] rounded-2xl p-4 shadow-sm hunar-card mt-4">
        <DayDetail d={mobileDetail.d} flat/>
      </div>
    </div>}
    <div className={"w-full max-w-[1100px] mx-auto px-4 md:px-6 py-4 md:py-6 "+(mobileDetail?'hidden md:block':'')}>
    <div className="bg-white dark:bg-[#151522] border border-[#DDD6FE] dark:border-[#262640] border-l-4 border-l-[#5B21B6] rounded-2xl px-3 md:px-4 py-2.5 md:py-3.5 shadow-sm flex flex-wrap items-center gap-x-3 gap-y-2">
      <img src="/assets/hunar-logo-symbol.png" alt="" className="w-7 h-7 md:w-10 md:h-10 object-contain shrink-0"/>
      <div className="flex-1 min-w-[150px]"><h1 className="text-[16px] md:text-[22px] font-extrabold leading-tight truncate">Your Roadmap</h1>
        <p className="text-xs md:text-[13px] text-[#5B6472] dark:text-slate-400 truncate">{[roadmap.title, roadmap.duration, total+' days', roadmap.level].filter(Boolean).join(' · ')}</p></div>
      <div className="flex items-center gap-2 shrink-0"><div className="w-24 md:w-40 h-[7px] rounded-full bg-[#EDE9FE] dark:bg-white/10 overflow-hidden"><i className="block h-full bg-[#7C3AED]" style={{width:pct+'%'}}/></div><span className="text-xs md:text-sm font-bold whitespace-nowrap">{pct}% · {doneCount}/{total}</span></div>
      <button onClick={()=>toggleDay(currentDay)} className="shrink-0 bg-[#7C3AED] text-white text-[13px] font-bold px-4 py-2 rounded-full">Continue Day {currentDay} →</button>
      {msg && <p className="w-full text-green-600 text-sm font-semibold">{msg}</p>}
    </div>
    <div className="flex gap-2 mt-5 overflow-x-auto pb-1">{(roadmap.months||[]).flatMap(m=>m.weeks.map(w=>w.week)).map(w=><button key={w} onClick={()=>{ const el=document.getElementById('week-'+w); el?.scrollIntoView({behavior:'smooth'}) }} className={"shrink-0 px-3.5 py-2 rounded-full text-[13px] font-bold border "+(w===Math.ceil(currentDay/7)?'bg-[#7C3AED] text-white border-[#7C3AED]':'bg-white dark:bg-[#151522] border-[#DDD6FE] dark:border-[#262640] text-[#5B6472] dark:text-slate-300')}>W{w}</button>)}</div>
    <p className="text-[13px] text-[#5B6472] dark:text-slate-400 mt-3 mb-4">Tap any day to see its video, links &amp; assignment.</p>
    {(roadmap.months||[]).map((m,mi)=><div key={mi} className="mb-6">
      <p className="text-xs font-extrabold tracking-wider text-[#7C3AED] dark:text-[#8B5CF6] mb-3">{m.title}</p>
      <div className="relative pl-6 border-l-2 border-[#DDD6FE] dark:border-[#262640]">
      {m.weeks.map(w=><div key={w.week} id={'week-'+w.week} className="relative mb-4">
        <span className="absolute -left-[37px] top-4 w-6 h-6 rounded-full bg-[#7C3AED] text-white text-xs font-bold flex items-center justify-center">{w.week}</span>
        <div className="bg-white dark:bg-[#151522] border border-[#DDD6FE] dark:border-[#262640] rounded-2xl p-4 shadow-sm hunar-card">
          <div className="flex items-start justify-between gap-2"><div><h3 className="font-bold">Week {w.week} — {w.title}</h3><p className="text-[13px] text-[#5B6472] dark:text-slate-400 mt-0.5">{w.description ? w.description+' · ' : ''}{w.days.length} days</p></div><span className="text-xs font-bold text-[#7C3AED] bg-[#EDE9FE] dark:bg-[#2E1065] rounded-full px-2.5 py-1 whitespace-nowrap">{w.days.filter(d=>done.includes(d.day)).length} of {w.days.length} done</span></div>
          <div className="mt-3 space-y-2">{w.days.map(d=>{
            const isDone=done.includes(d.day), isToday=d.day===currentDay;
            return <div key={d.day} id={'day-'+d.day} className="scroll-mt-4">
              <button onClick={()=>toggleDay(d.day)} className={"hunar-row w-full flex items-center gap-3 text-left rounded-xl px-3 py-2.5 border "+(isToday?'border-[#7C3AED] bg-[#F5F3FF] dark:bg-[#2E1065]/40':'border-[#DDD6FE] dark:border-[#262640] bg-white dark:bg-[#151522]')}>
                <span className={"w-6 h-6 rounded-full flex items-center justify-center text-xs font-bold shrink-0 "+(isDone?'bg-[#7C3AED] text-white':isToday?'border-2 border-[#7C3AED] text-[#7C3AED]':'border border-[#DDD6FE] dark:border-[#262640] text-[#5B6472]')}>{isDone?'✓':''}</span>
                <span className="flex-1 min-w-0"><b className="block text-sm truncate">Day {d.day} — {d.title}</b><span className="text-xs text-[#5B6472] dark:text-slate-400">{isDone?'Done':isToday?'Today':'Day '+d.day}</span></span>
                <span className="text-[#7C3AED] text-sm">{openDay===d.day?'▾':'▸'}</span>
              </button>
              {openDay===d.day && <DayDetail d={d}/>}
            </div>})}</div>
        </div>
      </div>)}
      </div>
    </div>)}
    </div>
  </>
}
