import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import api, { getUser } from '../api';
import PlanCard from '../components/PlanCard';
function DRow({k,v}){ return <div className="hunar-row flex justify-between gap-4 py-2 px-2 -mx-2 border-b border-[#EDE9FE] dark:border-white/5 last:border-0"><span className="text-sm text-[#5B6472] dark:text-slate-400">{k}</span><span className="text-sm font-semibold text-right">{v}</span></div> }
const PROFILE_FIELDS=['name','goal','level','skills','time_per_day','duration','learning_style','language','interests','experience','summary'];
const levelPct=(l)=> l==='Advanced'?100 : l==='Intermediate'?66 : 33;
export default function Profile(){
  const user=getUser();
  const [p,setP]=useState(null); const [loaded,setLoaded]=useState(false);
  const [roadmap,setRoadmap]=useState(null); const [progress,setProgress]=useState(null);
  useEffect(()=>{ api.getProfile().then(d=>{ if(d && d.goal) setP(d); setLoaded(true) }).catch(()=>setLoaded(true)); api.getRoadmap().then(d=>setRoadmap(d.roadmap||null)).catch(()=>{}); api.getProgress().then(setProgress).catch(()=>{}) },[]);
  if(!loaded) return <div className="w-full max-w-[1100px] mx-auto px-4 md:px-6 py-5 md:py-6"><p className="text-sm text-[#5B6472] dark:text-slate-400">Loading your profile…</p></div>;
  if(!p) return <div className="w-full max-w-[1100px] mx-auto px-4 md:px-6 py-5 md:py-6 text-center">
    <h1 className="text-[26px] font-extrabold">Your profile is not complete yet</h1>
    <p className="text-sm text-[#5B6472] dark:text-slate-400 mt-2">Complete your profile so Hunar can build a roadmap that fits you.</p>
    <Link to="/profile/complete" className="inline-block mt-5 bg-[#7C3AED] text-white font-bold px-6 py-3 rounded-full">Complete my profile →</Link></div>;
  // Real completeness: share of the profile fields actually filled in.
  const filled=PROFILE_FIELDS.filter(f=>{ const v=p[f]; return Array.isArray(v)? v.length>0 : !!v }).length;
  const pct=Math.round(filled/PROFILE_FIELDS.length*100);
  const name=p.name||user?.name||'';
  const skills=p.skills||[]; const interests=p.interests||[];
  return <div className="w-full max-w-[1100px] mx-auto px-4 md:px-6 py-5 md:py-6">
    {/* Banner header card — NO pagehead */}
    <div className="bg-white dark:bg-[#151522] border border-[#DDD6FE] dark:border-[#262640] rounded-2xl overflow-hidden shadow-sm hunar-card relative">
      <div className="h-[100px] md:h-[120px] relative" style={{background:'linear-gradient(120deg,#7C3AED,#A78BFA 55%,#C4B5FD)'}}>
        <div className="absolute w-40 h-40 rounded-full bg-white/10 -right-8 -top-10"/><div className="absolute w-24 h-24 rounded-full bg-white/10 left-1/3 -bottom-8"/>
        <Link to="/profile/complete" className="absolute top-3 right-3 md:top-4 md:right-4 bg-white text-[#7C3AED] text-[13px] font-bold px-4 py-2 rounded-full shadow">Edit profile</Link>
      </div>
      <div className="px-5 md:px-6 pb-5 relative">
        <div className="w-20 h-20 md:w-24 md:h-24 rounded-full bg-[#7C3AED] text-white flex items-center justify-center text-[28px] md:text-3xl font-extrabold border-4 border-white dark:border-[#151522] -mt-10 md:-mt-12 relative z-10">{(name||'H')[0].toUpperCase()}</div>
        <div className="pt-3">
          <div className="flex items-center gap-2 flex-wrap"><h1 className="text-[22px] md:text-[26px] font-extrabold">{name}</h1><span className="text-xs font-bold text-[#7C3AED] dark:text-[#8B5CF6] bg-[#EDE9FE] dark:bg-[#2E1065] rounded-full px-2.5 py-1">{(getUser()?.plan||'free')==='free'?'Free plan':'Pro plan'}</span></div>
          <p className="text-[15px] font-semibold mt-0.5">{p.headline||(p.goal? 'Aspiring '+p.goal : 'Your goal is not set yet')}</p>
          <p className="text-[13px] text-[#5B6472] dark:text-slate-400 mt-1">{[p.level, interests[0], p.time_per_day? p.time_per_day+' every day':null, p.language].filter(Boolean).join(' · ')||'—'}</p>
          <div className="mt-3"><div className="flex justify-between text-[13px] font-semibold"><span>Profile complete</span><span className="text-[#7C3AED] dark:text-[#8B5CF6]">{pct}%</span></div>
            <div className="h-2 rounded-full bg-[#EDE9FE] dark:bg-white/10 mt-1.5 overflow-hidden"><i className="block h-full bg-[#7C3AED]" style={{width:pct+'%'}}/></div></div>
        </div>
      </div>
    </div>
    <div className="mt-4 md:mt-6 md:grid md:grid-cols-2 md:gap-6 md:items-stretch [&>section]:mb-4 [&>section]:md:mb-0 [&>section]:md:h-full">
      <section className="bg-white dark:bg-[#151522] border border-[#DDD6FE] dark:border-[#262640] rounded-2xl p-5 md:p-6 shadow-sm hunar-card">
        <h2 className="text-xs font-extrabold tracking-wider text-[#7C3AED] dark:text-[#8B5CF6]">MY GOAL</h2>
        <p className="font-bold text-lg mt-1.5">{p.goal? 'Become a '+p.goal : 'No goal set yet'}</p>
        {p.goal && <p className="text-sm text-[#5B6472] dark:text-slate-400 mt-1">A complete day-by-day roadmap to become a {p.goal.toLowerCase()}{p.duration? ' — in '+p.duration : ''}.</p>}
        <div className="mt-2"><DRow k="Target role" v={p.goal||'—'}/><DRow k="Timeline" v={p.duration||'—'}/><DRow k="Daily time" v={p.time_per_day||'—'}/></div>
      </section>
      <section className="bg-white dark:bg-[#151522] border border-[#DDD6FE] dark:border-[#262640] rounded-2xl p-5 md:p-6 shadow-sm hunar-card">
        <h2 className="text-xs font-extrabold tracking-wider text-[#7C3AED] dark:text-[#8B5CF6]">SUMMARY</h2>
        <p className="text-sm leading-relaxed mt-2">{p.summary||'No summary yet — add one when you complete your profile.'}</p>
      </section>
      <section className="bg-white dark:bg-[#151522] border border-[#DDD6FE] dark:border-[#262640] rounded-2xl p-5 md:p-6 shadow-sm hunar-card">
        <h2 className="text-xs font-extrabold tracking-wider text-[#7C3AED] dark:text-[#8B5CF6]">INTERESTS</h2>
        {interests.length
          ? <div className="flex flex-wrap gap-2 mt-2.5">{interests.map(i=><span key={i} className="bg-[#EDE9FE] dark:bg-[#2E1065] text-[#7C3AED] dark:text-[#8B5CF6] text-[13px] font-bold px-3 py-1.5 rounded-full">{i}</span>)}</div>
          : <p className="text-sm text-[#5B6472] dark:text-slate-400 mt-2.5">No interests added yet.</p>}
      </section>
      <section className="bg-white dark:bg-[#151522] border border-[#DDD6FE] dark:border-[#262640] rounded-2xl p-5 md:p-6 shadow-sm hunar-card">
        <h2 className="text-xs font-extrabold tracking-wider text-[#7C3AED] dark:text-[#8B5CF6]">LEVEL &amp; SKILLS</h2>
        <div className="flex items-center gap-3 mt-2.5"><span className="font-bold">{p.level||'—'}</span><div className="flex-1 h-2 rounded-full bg-[#EDE9FE] dark:bg-white/10 overflow-hidden"><i className="block h-full bg-[#7C3AED]" style={{width:levelPct(p.level)+'%'}}/></div><span className="text-xs text-[#5B6472] dark:text-slate-400">Beginner · Intermediate · Advanced</span></div>
        <p className="text-xs font-bold tracking-wider text-[#5B6472] dark:text-slate-400 mt-4 mb-2">SKILLS I ALREADY HAVE</p>
        {skills.length
          ? <div className="flex flex-wrap gap-2">{skills.map(s=><span key={s} className="bg-[#EDE9FE] dark:bg-[#2E1065] text-[#1E1B4B] dark:text-slate-100 text-[13px] font-bold px-3 py-1.5 rounded-full">{s}</span>)}</div>
          : <p className="text-sm text-[#5B6472] dark:text-slate-400">No skills added yet.</p>}
        <div className="mt-3"><DRow k="Experience" v={p.experience||'—'}/></div>
      </section>
      <section className="bg-white dark:bg-[#151522] border border-[#DDD6FE] dark:border-[#262640] rounded-2xl p-5 md:p-6 shadow-sm hunar-card md:col-span-2">
        <h2 className="text-xs font-extrabold tracking-wider text-[#7C3AED] dark:text-[#8B5CF6]">LEARNING</h2>
        <div className="grid sm:grid-cols-2 gap-x-8 mt-1"><DRow k="Learning style" v={p.learning_style||'—'}/><DRow k="Time every day" v={p.time_per_day||'—'}/><DRow k="Language" v={p.language||'—'}/><DRow k="Pace" v="Steady · 1 day at a time"/></div>
      </section>
      <section className="bg-white dark:bg-[#151522] border border-[#DDD6FE] dark:border-[#262640] rounded-2xl p-5 md:p-6 shadow-sm hunar-card">
        <h2 className="text-xs font-extrabold tracking-wider text-[#7C3AED] dark:text-[#8B5CF6]">COMPLETED ROADMAPS</h2>
        {(roadmap && (progress?.percent||0)>=100)
          ? <div className="mt-3 flex items-center gap-3"><span className="w-9 h-9 rounded-full bg-[#EDE9FE] dark:bg-[#2E1065] text-[#7C3AED] dark:text-[#8B5CF6] flex items-center justify-center font-extrabold shrink-0">✓</span><div className="min-w-0"><p className="text-sm font-bold truncate">{roadmap.title}</p><p className="text-xs text-[#5B6472] dark:text-slate-400">{roadmap.total_days} days · Completed</p></div></div>
          : <p className="text-sm text-[#5B6472] dark:text-slate-400 mt-2.5">No completed roadmaps yet — finish a roadmap and it will show here.</p>}
      </section>
      <section className="bg-white dark:bg-[#151522] border border-[#DDD6FE] dark:border-[#262640] rounded-2xl p-5 md:p-6 shadow-sm hunar-card">
        <h2 className="text-xs font-extrabold tracking-wider text-[#7C3AED] dark:text-[#8B5CF6]">PLAN</h2>
        <div className="mt-3"><PlanCard plan={getUser()?.plan}/></div>
      </section>
    </div>
  </div>
}
