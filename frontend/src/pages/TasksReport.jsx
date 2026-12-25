import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import api from '../api';
import I from '../components/icons';
import { useSettings } from '../theme';
const WEEK=['Mon','Tue','Wed','Thu','Fri','Sat','Sun'];

const fmtMinutes=(m)=>{ m=Math.round(m||0); if(m<=0) return '0m'; const h=Math.floor(m/60); const r=m%60; return h? (r? `${h}h ${r}m` : `${h}h`) : `${r}m` };

export default function TasksReport(){
  const [settings]=useSettings(); const camOff=settings.perm_cam===false;
  const [tasks,setTasks]=useState(null); const [progress,setProgress]=useState(null);
  const [reminders,setReminders]=useState([]);
  const [roadmap,setRoadmap]=useState(null);
  const [submissions,setSubmissions]=useState([]);
  const [text,setText]=useState(()=>{ try{ return localStorage.getItem('hunar_task_draft')||'' }catch(e){ return '' } }); const [msg,setMsg]=useState(''); const [draft,setDraft]=useState(()=>{ try{ return localStorage.getItem('hunar_task_draft')||'' }catch(e){ return '' } });
  const [file,setFile]=useState(null); const [loadError,setLoadError]=useState(false);
  const loadSubmissions=()=>api.getSubmissions().then(d=>setSubmissions(d.submissions||[])).catch(()=>{});
  const loadTasks=()=>api.getTasksToday().then(t=>{ setTasks(t); setLoadError(false) }).catch(()=>setLoadError(true));
  const loadProgress=()=>api.getProgress().then(setProgress).catch(()=>{});
  useEffect(()=>{ loadTasks(); loadProgress(); api.getReminders().then(r=>{ if(Array.isArray(r)) setReminders(r) }).catch(()=>{}); api.getRoadmap().then(d=>setRoadmap(d.roadmap||null)).catch(()=>{}); loadSubmissions() },[]);
  // Toggling a task saves it on the backend, so it stays done after a
  // refresh. (It used to flip local state only and come back on reload.)
  const toggle=async(t)=>{
    const day=tasks.day;
    setTasks(x=>({...x,tasks:x.tasks.map(y=>y.id===t.id?{...y,done:!y.done}:y)}));
    try{ await api.toggleTask(day,t.kind); loadTasks(); loadProgress(); }
    catch{ setTasks(x=>({...x,tasks:x.tasks.map(y=>y.id===t.id?{...y,done:!y.done}:y)})); setMsg('Could not save that — please try again when the backend is reachable.'); }
  };
  const submit=async(e)=>{ e.preventDefault();
    const trimmed=(text||'').trim();
    if(!trimmed && !file){ setMsg('Write your answer or attach a file first.'); return }
    const isUrl=/^https?:\/\//i.test(trimmed);
    try{
      if(file){
        const fd=new FormData();
        fd.append('text', trimmed); if(isUrl) fd.append('link', trimmed); fd.append('file', file);
        await api.submitTask(tasks.assignment?.day||tasks.day, fd);
      } else {
        await api.submitTask(tasks.assignment?.day||tasks.day, {text: trimmed, link: isUrl?trimmed:''});
      }
      setMsg('Assignment submitted — well done!'); setText(''); setDraft(''); try{ localStorage.removeItem('hunar_task_draft') }catch(e){} setFile(null);
      loadSubmissions(); loadTasks(); loadProgress();
    }catch{ setMsg('Could not reach the backend — this was not sent yet. Please try again.') } };
  if(!tasks) return <div className="w-full max-w-[1100px] mx-auto px-4 md:px-6 py-5 md:py-6">
    <h1 className="text-[26px] font-extrabold">Tasks &amp; Report</h1>
    {loadError
      ? <p className="text-sm text-[#5B6472] dark:text-slate-400 mt-2">Could not load your tasks — the backend is not reachable. Please try again.</p>
      : <p className="text-sm text-[#5B6472] dark:text-slate-400 mt-2">Loading your tasks…</p>}
  </div>;
  if(!tasks.roadmap_slug) return <div className="w-full max-w-[1100px] mx-auto px-4 md:px-6 py-5 md:py-6 text-center">
    <h1 className="text-[26px] font-extrabold">Tasks &amp; Report</h1>
    <p className="text-sm text-[#5B6472] dark:text-slate-400 mt-2">No roadmap yet — your daily tasks will appear here once you have one.</p>
    <Link to="/" className="inline-block mt-5 bg-[#7C3AED] text-white font-bold px-6 py-3 rounded-full">Generate one in chat →</Link></div>;
  const total=roadmap?.total_days||tasks.day;
  const todayDone=progress?.today_done ?? tasks.tasks.filter(t=>t.done).length;
  const todayTotal=progress?.today_total ?? tasks.tasks.length;
  const pending=todayTotal-todayDone;
  const streak=progress?.streak||0;
  const weekDays=progress?.week_days||[];
  const weekDone=weekDays.filter(d=>d.done).length;
  const hours=fmtMinutes(progress?.time_this_week_minutes||0);
  const currentDay=progress?.current_day||tasks.day;
  const daysDone=progress?.days_done_count||0;
  const pct=progress?.percent||0;
  const weekNo=Math.ceil(currentDay/7);
  return <div className="w-full max-w-[1100px] mx-auto px-4 md:px-6 py-5 md:py-6">
    <div className="bg-white dark:bg-[#151522] border border-[#DDD6FE] dark:border-[#262640] border-l-4 border-l-[#5B21B6] rounded-2xl px-3 md:px-4 py-2.5 md:py-3.5 shadow-sm flex flex-wrap items-center gap-x-3 gap-y-2">
      <img src="/assets/hunar-logo-symbol.png" alt="" className="w-7 h-7 md:w-10 md:h-10 object-contain shrink-0"/>
      <div className="flex-1 min-w-0"><h1 className="text-[16px] md:text-[22px] font-extrabold leading-tight truncate">Tasks &amp; Report</h1>
        <p className="text-xs md:text-[13px] text-[#5B6472] dark:text-slate-400 truncate">Day {tasks.day} of {total}{tasks.day_title ? ' · '+tasks.day_title : ''} · {todayDone} of {todayTotal} tasks done — {pending} {pending===1?'task':'tasks'} pending</p></div>
      <div className="flex items-center gap-2 shrink-0"><div className="hidden sm:block w-24 md:w-40 h-[7px] rounded-full bg-[#EDE9FE] dark:bg-white/10 overflow-hidden"><i className="block h-full bg-[#7C3AED]" style={{width:(todayTotal?Math.round(todayDone/todayTotal*100):0)+'%'}}/></div><span className="text-xs md:text-sm font-bold whitespace-nowrap">{todayDone}/{todayTotal} today</span></div>
    </div>
    <div className="grid grid-cols-2 md:grid-cols-4 gap-3 mt-4">
      {[[`${todayDone}/${todayTotal}`,'Tasks done'],[`${pending}`,'Pending'],[hours,'Time this week'],[streak+' days','Streak']].map(([v,l])=>(
        <div key={l} className="bg-white dark:bg-[#151522] border border-[#DDD6FE] dark:border-[#262640] rounded-2xl p-4 shadow-sm hunar-card"><p className="text-xl font-extrabold text-[#7C3AED] dark:text-[#8B5CF6]">{v}</p><p className="text-xs text-[#5B6472] dark:text-slate-400 mt-0.5">{l}</p></div>))}
    </div>
    <div className="bg-white dark:bg-[#151522] border border-[#DDD6FE] dark:border-[#262640] rounded-2xl p-4 md:p-5 mt-4 shadow-sm hunar-card">
      <h2 className="font-extrabold text-[15px]">TO DO TODAY</h2>
      <div className="mt-3 space-y-2">{tasks.tasks.map(t=>(
        <button key={t.id} onClick={()=>toggle(t)} className="hunar-row w-full flex items-center gap-3 text-left rounded-xl border border-[#DDD6FE] dark:border-[#262640] px-3.5 py-3">
          <span className={"w-6 h-6 rounded-full flex items-center justify-center text-xs font-bold shrink-0 "+(t.done?'bg-[#7C3AED] text-white':'border-2 border-[#DDD6FE] dark:border-[#262640]')}>{t.done?'✓':''}</span>
          <span className={"flex-1 text-sm font-semibold "+(t.done?'line-through text-[#5B6472]':'')}>{t.title}</span>
          {t.kind==='assignment' && <span className="text-[#7C3AED] dark:text-[#8B5CF6] text-[13px] font-bold">Submit</span>}
        </button>))}</div>
    </div>
    <form onSubmit={submit} className="bg-white dark:bg-[#151522] border border-[#DDD6FE] dark:border-[#262640] rounded-2xl p-4 md:p-5 mt-4 shadow-sm hunar-card">
      <h2 className="font-extrabold text-[15px]">SUBMIT ASSIGNMENT — DAY {tasks.assignment?.day||tasks.day}</h2>
      <p className="text-sm font-semibold mt-1.5">{tasks.assignment?.title}</p>
      <p className="text-[13px] text-[#5B6472] dark:text-slate-400">{tasks.assignment?.description}</p>
      <textarea value={text} onChange={e=>setText(e.target.value)} placeholder="Paste your work link or write your answer here..." rows={3} className="w-full mt-3 border border-[#DDD6FE] dark:border-[#262640] bg-white dark:bg-[#0A0A14] rounded-xl p-3 text-sm"/>
      <div className="flex gap-2 mt-3 flex-wrap">
        <label className="flex items-center gap-1.5 text-[13px] font-bold text-[#7C3AED] bg-[#EDE9FE] dark:bg-[#2E1065] px-3 py-2 rounded-full cursor-pointer">{I.upload({width:14,height:14})} Upload file<input type="file" className="hidden" onChange={e=>setFile(e.target.files?.[0]||null)}/></label>
        <label title={camOff?'Camera / picture is off in Settings → Permissions':''} className={"flex items-center gap-1.5 text-[13px] font-bold text-[#7C3AED] bg-[#EDE9FE] dark:bg-[#2E1065] px-3 py-2 rounded-full "+(camOff?'opacity-50 cursor-not-allowed':'cursor-pointer')}>{I.image({width:14,height:14})} Share picture<input type="file" accept="image/*" className="hidden" disabled={camOff} onChange={e=>setFile(e.target.files?.[0]||null)}/></label>
        {file && <span className="text-xs text-[#5B6472] dark:text-slate-400 self-center">Attached: {file.name}</span>}
      </div>
      <div className="flex gap-2 mt-3"><button className="flex-1 bg-[#7C3AED] text-white font-bold py-3 rounded-full text-sm">Submit assignment</button>
        <button type="button" onClick={()=>{ setDraft(text); try{ localStorage.setItem('hunar_task_draft',text) }catch(e){} setMsg('Draft saved.') }} className="flex-1 bg-[#EDE9FE] dark:bg-white/10 text-[#7C3AED] dark:text-[#8B5CF6] font-bold py-3 rounded-full text-sm">Save draft</button></div>
      {msg && <p className="text-green-600 text-sm font-semibold mt-2">{msg}</p>}
      {draft && <p className="text-xs text-[#5B6472] dark:text-slate-400 mt-1">Draft: {draft.slice(0,80)}</p>}
    </form>
    <div className="bg-white dark:bg-[#151522] border border-[#DDD6FE] dark:border-[#262640] rounded-2xl p-4 md:p-5 mt-4 shadow-sm hunar-card">
      <h2 className="font-extrabold text-[15px]">SUBMITTED WORK</h2>
      {submissions.length===0 && <p className="text-sm text-[#5B6472] dark:text-slate-400 mt-3">No submissions yet — submit your first assignment above and it will show here.</p>}
      {submissions.map(s=>{
        const label = s.filename || (s.link ? s.link : (s.text||'').slice(0,60) || 'Assignment');
        const when = s.created_at ? new Date(s.created_at).toLocaleDateString() : '';
        const url = /^https?:\/\//i.test(s.link||'') ? s.link : null;
        return <div key={s.id} className="flex items-center gap-3 mt-3">
          <span className="w-8 h-8 rounded-full bg-[#EDE9FE] dark:bg-[#2E1065] text-[#7C3AED] flex items-center justify-center shrink-0">{I.check({width:16,height:16})}</span>
          <div className="flex-1 min-w-0"><p className="text-sm font-semibold truncate">Day {s.day}: {label}</p><p className="text-xs text-[#5B6472] dark:text-slate-400">Submitted {when || 'recently'}{s.filename ? ' · File attached' : ''}</p></div>
          {url && <a href={url} target="_blank" rel="noreferrer" className="text-[#7C3AED] text-[13px] font-bold shrink-0">View</a>}
        </div>})}
    </div>
    <Link to="/roadmap" className="block bg-white dark:bg-[#151522] border border-[#DDD6FE] dark:border-[#262640] rounded-2xl p-4 md:p-5 mt-4 shadow-sm hunar-card">
      <h2 className="font-extrabold text-[15px]">MY ROADMAP</h2>
      {roadmap
        ? <><p className="text-sm mt-1.5 font-semibold">{roadmap.title} — Week {weekNo} of {Math.ceil(total/7)}</p>
          <p className="text-[13px] text-[#5B6472] dark:text-slate-400">{daysDone} of {total} days done · {pct}% complete · {Math.max(total-daysDone,0)} days to go</p></>
        : <p className="text-sm mt-1.5 text-[#5B6472] dark:text-slate-400">Your roadmap will appear here.</p>}
      <span className="inline-block mt-2.5 bg-[#7C3AED] text-white text-[13px] font-bold px-4 py-2 rounded-full">Continue Day {currentDay} →</span></Link>
    <div className="bg-white dark:bg-[#151522] border border-[#DDD6FE] dark:border-[#262640] rounded-2xl p-4 md:p-5 mt-4 shadow-sm hunar-card">
      <h2 className="font-extrabold text-[15px]">THIS WEEK</h2>
      {weekDays.length===0
        ? <p className="text-sm text-[#5B6472] dark:text-slate-400 mt-3">No activity this week yet — finish a task and it will show here.</p>
        : <><div className="flex gap-2 mt-3">{weekDays.map((d,i)=><div key={d.day} className={"flex-1 rounded-xl py-2.5 text-center text-[11.5px] border "+(d.done?'bg-[#7C3AED] border-[#7C3AED] text-white font-bold':'bg-white dark:bg-[#151522] border-[#DDD6FE] dark:border-[#262640] text-[#5B6472] dark:text-slate-400')}><span>{d.day}</span><b className={"block text-sm mt-0.5 "+(d.done?'text-white':'text-[#1E1B4B] dark:text-slate-100')}>{d.done?'✓':'·'}</b></div>)}</div>
          <h2 className="font-extrabold text-[15px] mt-5">TIME THIS WEEK · {hours}</h2>
          <p className="text-xs text-[#5B6472] dark:text-slate-400 mt-2">{hours} this week · {weekDone} of {weekDays.length} days done</p></>}
    </div>
    <div className="bg-white dark:bg-[#151522] border border-[#DDD6FE] dark:border-[#262640] rounded-2xl p-4 md:p-5 mt-4 shadow-sm hunar-card">
      <h2 className="font-extrabold text-[15px]">REMINDERS — PENDING TASKS</h2>
      {reminders.length===0 && <p className="text-sm text-[#5B6472] dark:text-slate-400 mt-3">Nothing pending — you're all caught up.</p>}
      {reminders.map(r=><div key={r.id} className="flex items-center gap-3 mt-3 border border-[#DDD6FE] dark:border-[#262640] rounded-xl p-3.5">
        <span className="w-9 h-9 rounded-xl bg-[#EDE9FE] dark:bg-[#2E1065] text-[#7C3AED] flex items-center justify-center shrink-0">{I.bell({width:18,height:18})}</span>
        <div className="flex-1 min-w-0"><p className="text-sm font-semibold">{r.title}</p><p className="text-xs text-[#5B6472] dark:text-slate-400">{r.detail||''}</p></div></div>)}
    </div>
  </div>
}
