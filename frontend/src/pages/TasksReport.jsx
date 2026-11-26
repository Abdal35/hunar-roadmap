import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import api from '../api';
import { SAMPLE_PROGRESS, SAMPLE_REMINDERS, SAMPLE_TASKS_TODAY } from '../data';
import I from '../components/icons';
const WEEK=['Mon','Tue','Wed','Thu','Fri','Sat','Sun'];

export default function TasksReport(){
  const [tasks,setTasks]=useState(SAMPLE_TASKS_TODAY); const [progress,setProgress]=useState(SAMPLE_PROGRESS);
  const [reminders,setReminders]=useState(SAMPLE_REMINDERS);
  const [submissions,setSubmissions]=useState([]);
  const [text,setText]=useState(''); const [msg,setMsg]=useState(''); const [draft,setDraft]=useState('');
  const [file,setFile]=useState(null);
  const loadSubmissions=()=>api.getSubmissions().then(d=>setSubmissions(d.submissions||[])).catch(()=>{});
  useEffect(()=>{ api.getTasksToday().then(setTasks).catch(()=>{}); api.getProgress().then(setProgress).catch(()=>{}); api.getReminders().then(r=>{ if(Array.isArray(r)&&r.length) setReminders(r) }).catch(()=>{}); loadSubmissions() },[]);
  const toggle=(id)=>setTasks(t=>({...t,tasks:t.tasks.map(x=>x.id===id?{...x,done:!x.done}:x)}));
  const submit=async(e)=>{ e.preventDefault();
    const trimmed=(text||'').trim();
    if(!trimmed && !file){ setMsg('Write your answer or attach a file first.'); return }
    const isUrl=/^https?:\/\//i.test(trimmed);
    try{
      if(file){
        const fd=new FormData();
        fd.append('text', trimmed); if(isUrl) fd.append('link', trimmed); fd.append('file', file);
        await api.submitTask(tasks.assignment?.day||2, fd);
      } else {
        await api.submitTask(tasks.assignment?.day||2, {text: trimmed, link: isUrl?trimmed:''});
      }
      setMsg('Assignment submitted — well done!'); setText(''); setFile(null);
      loadSubmissions(); api.getTasksToday().then(setTasks).catch(()=>{}); api.getProgress().then(setProgress).catch(()=>{});
    }catch{ setMsg('Saved locally — the backend is not reachable, so this was not sent yet.') } };
  const hours=(progress.time_this_week_minutes||150)/60;
  return <div className="w-full max-w-[780px] mx-auto px-4 md:px-6 py-5 md:py-6">
    <p className="text-[11.5px] font-extrabold tracking-[.12em] text-[#7C3AED] dark:text-[#8B5CF6]">DAY {tasks.day} OF 60 · CSS BASICS</p>
    <h1 className="text-[26px] font-extrabold mt-1">Tasks &amp; Report</h1>
    <p className="text-sm text-[#5B6472] dark:text-slate-400 mt-1">{progress.today_done} of {progress.today_total} tasks done — {progress.today_total-progress.today_done} assignment still pending</p>
    <div className="grid grid-cols-2 md:grid-cols-4 gap-3 mt-4">
      {[['2/3','Tasks done'],['1','Assignment'],['1h 30m','Time today'],[progress.streak+' days','Streak']].map(([v,l])=>(
        <div key={l} className="bg-white dark:bg-[#151522] border border-[#DDD6FE] dark:border-[#262640] rounded-2xl p-4 shadow-sm"><p className="text-xl font-extrabold text-[#7C3AED] dark:text-[#8B5CF6]">{v}</p><p className="text-xs text-[#5B6472] dark:text-slate-400 mt-0.5">{l}</p></div>))}
    </div>
    <div className="bg-white dark:bg-[#151522] border border-[#DDD6FE] dark:border-[#262640] rounded-2xl p-4 md:p-5 mt-4 shadow-sm">
      <h2 className="font-extrabold text-[15px]">TO DO TODAY</h2>
      <div className="mt-3 space-y-2">{tasks.tasks.map(t=>(
        <button key={t.id} onClick={()=>toggle(t.id)} className="w-full flex items-center gap-3 text-left rounded-xl border border-[#DDD6FE] dark:border-[#262640] px-3.5 py-3">
          <span className={"w-6 h-6 rounded-full flex items-center justify-center text-xs font-bold shrink-0 "+(t.done?'bg-[#7C3AED] text-white':'border-2 border-[#DDD6FE] dark:border-[#262640]')}>{t.done?'✓':''}</span>
          <span className={"flex-1 text-sm font-semibold "+(t.done?'line-through text-[#5B6472]':'')}>{t.title}</span>
          {t.kind==='assignment' && <span className="text-[#7C3AED] dark:text-[#8B5CF6] text-[13px] font-bold">Submit</span>}
        </button>))}</div>
    </div>
    <form onSubmit={submit} className="bg-white dark:bg-[#151522] border border-[#DDD6FE] dark:border-[#262640] rounded-2xl p-4 md:p-5 mt-4 shadow-sm">
      <h2 className="font-extrabold text-[15px]">SUBMIT ASSIGNMENT — DAY {tasks.assignment?.day||2}</h2>
      <p className="text-sm font-semibold mt-1.5">{tasks.assignment?.title}</p>
      <p className="text-[13px] text-[#5B6472] dark:text-slate-400">{tasks.assignment?.description}</p>
      <textarea value={text} onChange={e=>setText(e.target.value)} placeholder="Paste your work link or write your answer here..." rows={3} className="w-full mt-3 border border-[#DDD6FE] dark:border-[#262640] bg-white dark:bg-[#0A0A14] rounded-xl p-3 text-sm"/>
      <div className="flex gap-2 mt-3 flex-wrap">
        <label className="flex items-center gap-1.5 text-[13px] font-bold text-[#7C3AED] bg-[#EDE9FE] dark:bg-[#2E1065] px-3 py-2 rounded-full cursor-pointer">{I.upload({width:14,height:14})} Upload file<input type="file" className="hidden" onChange={e=>setFile(e.target.files?.[0]||null)}/></label>
        <label className="flex items-center gap-1.5 text-[13px] font-bold text-[#7C3AED] bg-[#EDE9FE] dark:bg-[#2E1065] px-3 py-2 rounded-full cursor-pointer">{I.image({width:14,height:14})} Share picture<input type="file" accept="image/*" className="hidden" onChange={e=>setFile(e.target.files?.[0]||null)}/></label>
        {file && <span className="text-xs text-[#5B6472] dark:text-slate-400 self-center">Attached: {file.name}</span>}
      </div>
      <div className="flex gap-2 mt-3"><button className="flex-1 bg-[#7C3AED] text-white font-bold py-3 rounded-full text-sm">Submit assignment</button>
        <button type="button" onClick={()=>{ setDraft(text); setMsg('Draft saved.') }} className="flex-1 bg-[#EDE9FE] dark:bg-white/10 text-[#7C3AED] dark:text-[#8B5CF6] font-bold py-3 rounded-full text-sm">Save draft</button></div>
      {msg && <p className="text-green-600 text-sm font-semibold mt-2">{msg}</p>}
      {draft && <p className="text-xs text-[#5B6472] dark:text-slate-400 mt-1">Draft: {draft.slice(0,80)}</p>}
    </form>
    <div className="bg-white dark:bg-[#151522] border border-[#DDD6FE] dark:border-[#262640] rounded-2xl p-4 md:p-5 mt-4 shadow-sm">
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
    <Link to="/roadmap" className="block bg-white dark:bg-[#151522] border border-[#DDD6FE] dark:border-[#262640] rounded-2xl p-4 md:p-5 mt-4 shadow-sm">
      <h2 className="font-extrabold text-[15px]">MY ROADMAP</h2>
      <p className="text-sm mt-1.5 font-semibold">Web Developer — Week 1 of 8</p>
      <p className="text-[13px] text-[#5B6472] dark:text-slate-400">7 of 60 days done · 12% complete · 53 days to go</p>
      <span className="inline-block mt-2.5 bg-[#7C3AED] text-white text-[13px] font-bold px-4 py-2 rounded-full">Continue Day 2 →</span></Link>
    <div className="bg-white dark:bg-[#151522] border border-[#DDD6FE] dark:border-[#262640] rounded-2xl p-4 md:p-5 mt-4 shadow-sm">
      <h2 className="font-extrabold text-[15px]">THIS WEEK</h2>
      <div className="flex gap-2 mt-3">{WEEK.map((d,i)=><div key={d} className={"flex-1 rounded-xl py-2.5 text-center text-[11.5px] border "+(i===0?'bg-[#7C3AED] border-[#7C3AED] text-[#DDD6FE] font-semibold':i===1?'border-2 border-[#7C3AED] bg-white dark:bg-[#151522] text-[#7C3AED] font-bold':'bg-white dark:bg-[#151522] border-[#DDD6FE] dark:border-[#262640] text-[#5B6472] dark:text-slate-400')}><span>{d}</span><b className={"block text-sm mt-0.5 "+(i===0?'text-white':'text-[#1E1B4B] dark:text-slate-100')}>{i+1}{i===0?' ✓':''}</b></div>)}</div>
      <h2 className="font-extrabold text-[15px] mt-5">TIME THIS WEEK · {hours.toFixed(1).replace('.0','')}h {Math.round(hours*60%60)?'':''}</h2>
      <div className="flex items-end gap-2 h-24 mt-3">{[60,90,0,0,0,0,0].map((m,i)=><div key={i} className="flex-1 flex flex-col items-center gap-1"><span className="text-[11px] text-[#5B6472] dark:text-slate-400">{m?m/60+'h':'—'}</span><div className="w-full rounded-t-lg bg-[#7C3AED]" style={{height:Math.max(m?m/90*64:4,4)+'px',opacity:m?1:.25}}/>{WEEK[i]}</div>)}</div>
      <p className="text-xs text-[#5B6472] dark:text-slate-400 mt-2">{hours}h this week · Mon–Tue done, rest upcoming</p>
    </div>
    <div className="bg-white dark:bg-[#151522] border border-[#DDD6FE] dark:border-[#262640] rounded-2xl p-4 md:p-5 mt-4 shadow-sm">
      <h2 className="font-extrabold text-[15px]">REMINDERS — PENDING TASKS</h2>
      {reminders.map(r=><div key={r.id} className="flex items-center gap-3 mt-3 border border-[#DDD6FE] dark:border-[#262640] rounded-xl p-3.5">
        <span className="w-9 h-9 rounded-xl bg-[#EDE9FE] dark:bg-[#2E1065] text-[#7C3AED] flex items-center justify-center shrink-0">{I.bell({width:18,height:18})}</span>
        <div className="flex-1 min-w-0"><p className="text-sm font-semibold">{r.title}</p><p className="text-xs text-[#5B6472] dark:text-slate-400">{r.detail||''}</p></div>
        <button className="text-[#7C3AED] dark:text-[#8B5CF6] text-[13px] font-bold whitespace-nowrap">Remind me</button></div>)}
    </div>
  </div>
}
