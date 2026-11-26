import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import api, { getUser } from '../api';
import { SAMPLE_PROFILE } from '../data';
import PlanCard from '../components/PlanCard';
function DRow({k,v}){ return <div className="flex justify-between gap-4 py-2 border-b border-[#EDE9FE] dark:border-white/5 last:border-0"><span className="text-sm text-[#5B6472] dark:text-slate-400">{k}</span><span className="text-sm font-semibold text-right">{v}</span></div> }
export default function Profile(){
  const user=getUser();
  // The name shown is always the user's OWN name from their account —
  // never a sample name — until their saved profile overrides it.
  const [p,setP]=useState({...SAMPLE_PROFILE,name:user?.name||''});
  useEffect(()=>{ api.getProfile().then(d=>{ if(d && d.name) setP({...SAMPLE_PROFILE,name:user?.name||'',...d}) }).catch(()=>{}) },[]);
  const pct=100;
  return <div className="w-full max-w-[1100px] mx-auto px-4 md:px-6 py-5 md:py-6">
    {/* Banner header card — NO pagehead */}
    <div className="bg-white dark:bg-[#151522] border border-[#DDD6FE] dark:border-[#262640] rounded-2xl overflow-hidden shadow-sm relative">
      <div className="h-[100px] md:h-[120px] relative" style={{background:'linear-gradient(120deg,#7C3AED,#A78BFA 55%,#C4B5FD)'}}>
        <div className="absolute w-40 h-40 rounded-full bg-white/10 -right-8 -top-10"/><div className="absolute w-24 h-24 rounded-full bg-white/10 left-1/3 -bottom-8"/>
        <Link to="/profile/complete" className="absolute top-3 right-3 md:top-4 md:right-4 bg-white text-[#7C3AED] text-[13px] font-bold px-4 py-2 rounded-full shadow">Edit profile</Link>
      </div>
      <div className="px-5 md:px-6 pb-5 relative">
        <div className="w-20 h-20 md:w-24 md:h-24 rounded-full bg-[#7C3AED] text-white flex items-center justify-center text-[28px] md:text-3xl font-extrabold border-4 border-white dark:border-[#151522] -mt-10 md:-mt-12 relative z-10">{(p.name||'M')[0].toUpperCase()}</div>
        <div className="pt-3">
          <div className="flex items-center gap-2 flex-wrap"><h1 className="text-[22px] md:text-[26px] font-extrabold">{p.name}</h1><span className="text-xs font-bold text-[#7C3AED] dark:text-[#8B5CF6] bg-[#EDE9FE] dark:bg-[#2E1065] rounded-full px-2.5 py-1">{(getUser()?.plan||'free')==='free'?'Free plan':'Pro plan'}</span></div>
          <p className="text-[15px] font-semibold mt-0.5">{p.headline||'Aspiring '+p.goal}</p>
          <p className="text-[13px] text-[#5B6472] dark:text-slate-400 mt-1">{p.level} · {p.interests?.[0]||'Web Development'} · {p.time_per_day} every evening · {p.language} · Member since {p.member_since||'Nov 2026'}</p>
          <div className="mt-3"><div className="flex justify-between text-[13px] font-semibold"><span>Profile complete</span><span className="text-[#7C3AED] dark:text-[#8B5CF6]">{pct}%</span></div>
            <div className="h-2 rounded-full bg-[#EDE9FE] dark:bg-white/10 mt-1.5 overflow-hidden"><i className="block h-full bg-[#7C3AED]" style={{width:pct+'%'}}/></div></div>
        </div>
      </div>
    </div>
    <div className="grid md:grid-cols-2 gap-4 md:gap-6 mt-4 md:mt-6">
      <section className="bg-white dark:bg-[#151522] border border-[#DDD6FE] dark:border-[#262640] rounded-2xl p-5 md:p-6 shadow-sm">
        <h2 className="text-xs font-extrabold tracking-wider text-[#7C3AED] dark:text-[#8B5CF6]">MY GOAL</h2>
        <p className="font-bold text-lg mt-1.5">Become a {p.goal}</p>
        <p className="text-sm text-[#5B6472] dark:text-slate-400 mt-1">A complete day-by-day roadmap to become a {p.goal.toLowerCase()} — in {p.duration}, by Jan 2026.</p>
        <div className="mt-2"><DRow k="Target role" v={p.goal}/><DRow k="Timeline" v={p.duration+' · by Jan 2026'}/><DRow k="Daily time" v={p.time_per_day+' · evenings'}/></div>
      </section>
      <section className="bg-white dark:bg-[#151522] border border-[#DDD6FE] dark:border-[#262640] rounded-2xl p-5 md:p-6 shadow-sm">
        <h2 className="text-xs font-extrabold tracking-wider text-[#7C3AED] dark:text-[#8B5CF6]">SUMMARY</h2>
        <p className="text-sm leading-relaxed mt-2">{p.summary}</p>
      </section>
      <section className="bg-white dark:bg-[#151522] border border-[#DDD6FE] dark:border-[#262640] rounded-2xl p-5 md:p-6 shadow-sm">
        <h2 className="text-xs font-extrabold tracking-wider text-[#7C3AED] dark:text-[#8B5CF6]">INTERESTS</h2>
        <div className="flex flex-wrap gap-2 mt-2.5">{(p.interests||[]).map(i=><span key={i} className="bg-[#EDE9FE] dark:bg-[#2E1065] text-[#7C3AED] dark:text-[#8B5CF6] text-[13px] font-bold px-3 py-1.5 rounded-full">{i}</span>)}</div>
        <p className="text-sm text-[#5B6472] dark:text-slate-400 mt-3">Exploring Python and UI Design alongside web development — and freelancing as a long-term goal.</p>
      </section>
      <section className="bg-white dark:bg-[#151522] border border-[#DDD6FE] dark:border-[#262640] rounded-2xl p-5 md:p-6 shadow-sm">
        <h2 className="text-xs font-extrabold tracking-wider text-[#7C3AED] dark:text-[#8B5CF6]">LEVEL &amp; SKILLS</h2>
        <div className="flex items-center gap-3 mt-2.5"><span className="font-bold">{p.level}</span><div className="flex-1 h-2 rounded-full bg-[#EDE9FE] dark:bg-white/10 overflow-hidden"><i className="block h-full bg-[#7C3AED]" style={{width:'33%'}}/></div><span className="text-xs text-[#5B6472] dark:text-slate-400">Beginner · Intermediate · Advanced</span></div>
        <p className="text-xs font-bold tracking-wider text-[#5B6472] dark:text-slate-400 mt-4 mb-2">SKILLS I ALREADY HAVE</p>
        <div className="flex flex-wrap gap-2">{(p.skills||[]).map(s=><span key={s} className="bg-[#EDE9FE] dark:bg-[#2E1065] text-[#1E1B4B] dark:text-slate-100 text-[13px] font-bold px-3 py-1.5 rounded-full">{s} — {s==='HTML'?'Done':'Learning'}</span>)}<span className="bg-[#EDE9FE] dark:bg-[#2E1065] text-[#1E1B4B] dark:text-slate-100 text-[13px] font-bold px-3 py-1.5 rounded-full">JavaScript — Up next</span></div>
        <div className="mt-3"><DRow k="Experience" v={p.experience}/><DRow k="Currently learning" v="CSS basics"/></div>
        <p className="text-sm text-[#5B6472] dark:text-slate-400 mt-2">HTML basics done, CSS in progress. JavaScript is next after CSS.</p>
      </section>
      <section className="bg-white dark:bg-[#151522] border border-[#DDD6FE] dark:border-[#262640] rounded-2xl p-5 md:p-6 shadow-sm md:col-span-2">
        <h2 className="text-xs font-extrabold tracking-wider text-[#7C3AED] dark:text-[#8B5CF6]">LEARNING</h2>
        <div className="grid sm:grid-cols-2 gap-x-8 mt-1"><DRow k="Learning style" v={p.learning_style}/><DRow k="Time every day" v={p.time_per_day+' · evenings'}/><DRow k="Best time to learn" v="Evenings"/><DRow k="Language" v={p.language}/><DRow k="Pace" v="Steady · 1 day at a time"/></div>
      </section>
      <section className="bg-white dark:bg-[#151522] border border-[#DDD6FE] dark:border-[#262640] rounded-2xl p-5 md:p-6 shadow-sm md:col-span-2">
        <h2 className="text-xs font-extrabold tracking-wider text-[#7C3AED] dark:text-[#8B5CF6]">PLAN</h2>
        <div className="mt-3"><PlanCard plan={getUser()?.plan}/></div>
      </section>
    </div>
  </div>
}
