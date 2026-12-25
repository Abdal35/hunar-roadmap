import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import api, { getUser } from '../api';
import PlanCard from '../components/PlanCard';
import I from '../components/icons';
// Same filled-box pattern as Settings: icon chip + content + attractive
// summary strip with the box's REAL state + one real action button, so no
// equal box looks empty or missing anything.
function Card({title,icon,summary,actionLabel,actionTo,wide,children}){
  return <section className={'bg-white dark:bg-[#151522] border border-[#DDD6FE] dark:border-[#262640] rounded-2xl p-5 md:p-6 shadow-sm hunar-card h-full flex flex-col'+(wide?' md:col-span-2':'')}>
    <div className="flex items-center gap-2.5 mb-1"><span className="w-9 h-9 rounded-xl bg-[#EDE9FE] dark:bg-[#2E1065] text-[#7C3AED] dark:text-[#8B5CF6] flex items-center justify-center shrink-0">{icon}</span><h2 className="text-xs font-extrabold tracking-wider text-[#7C3AED] dark:text-[#8B5CF6]">{title}</h2></div>
    <div className="flex-1">{children}</div>
    {summary && <div className="mt-4 flex items-center gap-2.5 bg-[#F5F3FF] dark:bg-white/5 border border-[#EDE9FE] dark:border-[#262640] rounded-xl px-3.5 py-2.5"><span className="text-[#7C3AED] dark:text-[#8B5CF6] shrink-0">{I.check({width:16,height:16})}</span><p className="text-[12.5px] font-semibold text-[#5B6472] dark:text-slate-300">{summary}</p></div>}
    {actionLabel && <Link to={actionTo} className="w-full mt-3 bg-[#EDE9FE] dark:bg-[#2E1065] text-[#7C3AED] dark:text-[#8B5CF6] font-bold py-2.5 rounded-full text-sm hover:bg-[#DDD6FE] dark:hover:bg-[#3B1470] transition flex items-center justify-center gap-1.5">{actionLabel} {I.chevronRight({width:15,height:15})}</Link>}
  </section>
}
function Bar({pct}){ return <div className="h-2 rounded-full bg-[#EDE9FE] dark:bg-white/10 overflow-hidden"><i className="block h-full bg-[#7C3AED] transition-all" style={{width:Math.min(100,Math.max(0,pct||0))+'%'}}/></div> }
function DRow({k,v}){ return <div className="hunar-row flex justify-between gap-4 py-2 px-2 -mx-2 border-b border-[#EDE9FE] dark:border-white/5 last:border-0"><span className="text-sm text-[#5B6472] dark:text-slate-400">{k}</span><span className="text-sm font-semibold text-right break-words min-w-0">{v}</span></div> }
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
  const rPct=progress?.percent||0, rDay=progress?.current_day||0, rTotal=progress?.total_days||roadmap?.total_days||0, rDone=progress?.days_done_count||0, streak=progress?.streak||0, weekMin=progress?.time_this_week_minutes||0, weekDays=progress?.week_days||[];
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
          <div className="flex items-center gap-2 flex-wrap"><h1 className="text-[22px] md:text-[26px] font-extrabold break-words min-w-0">{name}</h1><span className="text-xs font-bold text-[#7C3AED] dark:text-[#8B5CF6] bg-[#EDE9FE] dark:bg-[#2E1065] rounded-full px-2.5 py-1">{(getUser()?.plan||'free')==='free'?'Free plan':'Pro plan'}</span></div>
          <p className="text-[15px] font-semibold mt-0.5 break-words">{p.headline||(p.goal? 'Aspiring '+p.goal : 'Your goal is not set yet')}</p>
          <p className="text-[13px] text-[#5B6472] dark:text-slate-400 mt-1">{[p.level, interests[0], p.time_per_day? p.time_per_day+' every day':null, p.language].filter(Boolean).join(' · ')||'—'}</p>
          <div className="mt-3"><div className="flex justify-between text-[13px] font-semibold"><span>Profile complete</span><span className="text-[#7C3AED] dark:text-[#8B5CF6]">{pct}%</span></div>
            <div className="h-2 rounded-full bg-[#EDE9FE] dark:bg-white/10 mt-1.5 overflow-hidden"><i className="block h-full bg-[#7C3AED]" style={{width:pct+'%'}}/></div></div>
        </div>
      </div>
    </div>
    <div className="mt-4 md:mt-6 md:grid md:grid-cols-2 md:gap-6 md:items-stretch [&>section]:mb-4 [&>section]:md:mb-0">
      <Card title="MY GOAL" icon={I.roadmap({width:18,height:18})} summary={roadmap? ('Roadmap: Day '+rDay+' of '+rTotal+' · '+rPct+'% complete') : 'No roadmap yet — generate one from chat'} actionLabel={roadmap?'View my roadmap':'Create my roadmap'} actionTo={roadmap?'/roadmap':'/'}>
        <p className="font-bold text-lg mt-1.5 break-words">{p.goal? 'Become a '+p.goal : 'No goal set yet'}</p>
        {p.goal && <p className="text-sm text-[#5B6472] dark:text-slate-400 mt-1">A complete day-by-day roadmap to become a {p.goal.toLowerCase()}{p.duration? ' — in '+p.duration : ''}.</p>}
        <div className="mt-2"><DRow k="Target role" v={p.goal||'—'}/><DRow k="Timeline" v={p.duration||'—'}/><DRow k="Daily time" v={p.time_per_day||'—'}/></div>
        {roadmap && <div className="mt-3"><div className="flex justify-between text-[13px] font-semibold mb-1.5"><span>Roadmap progress</span><span className="text-[#7C3AED] dark:text-[#8B5CF6]">{rPct}%</span></div><Bar pct={rPct}/></div>}
      </Card>
      <Card title="SUMMARY" icon={I.profile({width:18,height:18})} summary={'Profile '+pct+'% complete · '+filled+' of '+PROFILE_FIELDS.length+' details filled'} actionLabel="Edit my summary" actionTo="/profile/complete">
        <p className="text-sm leading-relaxed mt-2">{p.summary||'No summary yet — add one when you complete your profile.'}</p>
        <div className="mt-2"><DRow k="Headline" v={p.headline||(p.goal?'Aspiring '+p.goal:'—')}/><DRow k="Experience" v={p.experience||'—'}/><DRow k="Language" v={p.language||'—'}/></div>
        <div className="mt-3"><div className="flex justify-between text-[13px] font-semibold mb-1.5"><span>Profile complete</span><span className="text-[#7C3AED] dark:text-[#8B5CF6]">{pct}%</span></div><Bar pct={pct}/></div>
      </Card>
      <Card title="INTERESTS" icon={I.sparkles({width:18,height:18})} summary={interests.length? (interests.length+(interests.length===1?' interest':' interests')+' · roadmap topics matched to you') : 'Add interests so your roadmap matches you'} actionLabel="Edit interests" actionTo="/profile/complete">
        {interests.length
          ? <div className="flex flex-wrap gap-2 mt-2.5">{interests.map(i=><span key={i} className="bg-[#EDE9FE] dark:bg-[#2E1065] text-[#7C3AED] dark:text-[#8B5CF6] text-[13px] font-bold px-3 py-1.5 rounded-full">{i}</span>)}</div>
          : <p className="text-sm text-[#5B6472] dark:text-slate-400 mt-2.5">No interests added yet.</p>}
        <div className="mt-2"><DRow k="Main interest" v={interests[0]||'—'}/><DRow k="Goal area" v={p.goal||'—'}/><DRow k="Learning style" v={p.learning_style||'—'}/><DRow k="Language" v={p.language||'—'}/></div>
      </Card>
      <Card title="LEVEL & SKILLS" icon={I.reports({width:18,height:18})} summary={(p.level||'Level not set')+' · '+skills.length+(skills.length===1?' skill':' skills')+' you already have'} actionLabel="Edit level & skills" actionTo="/profile/complete">
        <div className="flex items-center gap-3 mt-2.5"><span className="font-bold">{p.level||'—'}</span><div className="flex-1"><Bar pct={levelPct(p.level)}/></div><span className="text-xs text-[#5B6472] dark:text-slate-400">Beginner · Intermediate · Advanced</span></div>
        <p className="text-xs font-bold tracking-wider text-[#5B6472] dark:text-slate-400 mt-4 mb-2">SKILLS I ALREADY HAVE</p>
        {skills.length
          ? <div className="flex flex-wrap gap-2">{skills.map(s=><span key={s} className="bg-[#EDE9FE] dark:bg-[#2E1065] text-[#1E1B4B] dark:text-slate-100 text-[13px] font-bold px-3 py-1.5 rounded-full">{s}</span>)}</div>
          : <p className="text-sm text-[#5B6472] dark:text-slate-400">No skills added yet.</p>}
        <div className="mt-3"><DRow k="Experience" v={p.experience||'—'}/><DRow k="Daily time" v={p.time_per_day||'—'}/><DRow k="Timeline" v={p.duration||'—'}/></div>
      </Card>
      <Card title="LEARNING" icon={I.library({width:18,height:18})} wide summary={roadmap? ('Streak '+streak+(streak===1?' day':' days')+' · '+weekMin+' min studied this week · '+(progress?.today_done||0)+' of '+(progress?.today_total||0)+' tasks done today') : 'Start a roadmap to track your streak and study time'} actionLabel="View tasks & report" actionTo="/tasks">
        <p className="text-sm text-[#5B6472] dark:text-slate-400 mt-1">How you learn — your style, daily time and language, all in one place.</p>
        <div className="grid grid-cols-2 lg:grid-cols-4 gap-3 mt-3">
          {[['LEARNING STYLE',p.learning_style||'—'],['TIME EVERY DAY',p.time_per_day||'—'],['LANGUAGE',p.language||'—'],['PACE','Steady · 1 day at a time']].map(([k,v])=><div key={k} className="bg-[#F5F3FF] dark:bg-white/5 border border-[#EDE9FE] dark:border-[#262640] rounded-xl px-3.5 py-3"><p className="text-[10.5px] font-extrabold tracking-wider text-[#7C3AED] dark:text-[#8B5CF6]">{k}</p><p className="text-sm font-bold mt-1">{v}</p></div>)}
        </div>
        <div className="mt-3 bg-[#F5F3FF] dark:bg-white/5 border border-[#EDE9FE] dark:border-[#262640] rounded-xl px-4 py-3.5 flex flex-col sm:flex-row sm:flex-wrap sm:items-center gap-x-6 gap-y-3">
          {weekDays.length>0 && <div className="flex items-center gap-1.5 sm:gap-2 flex-wrap"><span className="text-xs font-extrabold tracking-wider text-[#7C3AED] dark:text-[#8B5CF6] mr-1">THIS WEEK</span>{weekDays.map((d,i)=><span key={i} title={d.day} className={'w-7 h-7 sm:w-8 sm:h-8 rounded-full flex items-center justify-center text-[11px] font-extrabold '+(d.done?'bg-[#7C3AED] text-white':'bg-white dark:bg-white/10 border border-[#DDD6FE] dark:border-[#262640] text-[#5B6472] dark:text-slate-400')}>{d.done?'✓':d.day[0]}</span>)}</div>}
          <div className="flex gap-6 sm:ml-auto">{[['STREAK',streak+(streak===1?' day':' days')],['THIS WEEK',weekMin+' min'],['TODAY',(progress?.today_done||0)+' of '+(progress?.today_total||0)+' tasks']].map(([k,v])=><div key={k}><p className="text-[10.5px] font-extrabold tracking-wider text-[#5B6472] dark:text-slate-400">{k}</p><p className="text-sm font-extrabold text-[#7C3AED] dark:text-[#8B5CF6]">{v}</p></div>)}</div>
        </div>
      </Card>
      <Card title="COMPLETED ROADMAPS" icon={I.tasks({width:18,height:18})} summary={(roadmap && rPct>=100)? '1 roadmap completed — well done' : roadmap? ('Current roadmap '+rPct+'% · '+rDone+' of '+rTotal+' days done') : 'No roadmap yet'} actionLabel={roadmap?'Continue my roadmap':'Create my roadmap'} actionTo={roadmap?'/roadmap':'/'}>
        {(roadmap && rPct>=100)
          ? <div className="mt-3 flex items-center gap-3 bg-[#F5F3FF] dark:bg-white/5 border border-[#EDE9FE] dark:border-[#262640] rounded-xl px-4 py-3.5"><span className="w-10 h-10 rounded-full bg-[#7C3AED] text-white flex items-center justify-center font-extrabold shrink-0">✓</span><div className="min-w-0"><p className="text-sm font-bold truncate">{roadmap.title}</p><p className="text-xs text-[#5B6472] dark:text-slate-400">{roadmap.total_days} days · Completed</p></div><span className="ml-auto text-xs font-extrabold text-[#7C3AED] dark:text-[#8B5CF6] bg-[#EDE9FE] dark:bg-[#2E1065] rounded-full px-2.5 py-1 shrink-0">100%</span></div>
          : roadmap
            ? <div className="mt-3"><div className="flex items-center gap-3 bg-[#F5F3FF] dark:bg-white/5 border border-[#EDE9FE] dark:border-[#262640] rounded-xl px-4 py-3.5"><span className="w-10 h-10 rounded-xl bg-[#EDE9FE] dark:bg-[#2E1065] text-[#7C3AED] dark:text-[#8B5CF6] flex items-center justify-center shrink-0">{I.roadmap({width:19,height:19})}</span><div className="min-w-0"><p className="text-sm font-bold truncate">{roadmap.title}</p><p className="text-xs text-[#5B6472] dark:text-slate-400">Day {rDay} of {rTotal} · {rDone} days done</p></div><span className="ml-auto text-xs font-extrabold text-[#7C3AED] dark:text-[#8B5CF6] bg-white dark:bg-white/10 border border-[#DDD6FE] dark:border-[#262640] rounded-full px-2.5 py-1 shrink-0">In progress</span></div>
              <div className="mt-4"><div className="flex justify-between text-[13px] font-semibold mb-1.5"><span>Progress</span><span className="text-[#7C3AED] dark:text-[#8B5CF6]">{rPct}%</span></div><Bar pct={rPct}/></div></div>
            : <p className="text-sm text-[#5B6472] dark:text-slate-400 mt-2.5">No completed roadmaps yet — finish a roadmap and it will show here.</p>}
        <div className="grid grid-cols-2 gap-3 mt-4">
          {[['COMPLETED',(roadmap && rPct>=100)?'1 roadmap':'0 roadmaps'],['DAYS DONE',rDone+' of '+rTotal],['DAYS LEFT',Math.max(0,rTotal-rDone)+' days'],['CURRENT DAY',roadmap?('Day '+rDay):'—']].map(([k,v])=><div key={k} className="bg-[#F5F3FF] dark:bg-white/5 border border-[#EDE9FE] dark:border-[#262640] rounded-xl px-3.5 py-3"><p className="text-[10.5px] font-extrabold tracking-wider text-[#7C3AED] dark:text-[#8B5CF6]">{k}</p><p className="text-sm font-bold mt-1">{v}</p></div>)}
        </div>
        <div className="mt-4 space-y-2">
          {[(roadmap && rPct>=100)?'This roadmap is finished and saved here as completed.':'Finish this roadmap and it will show here as completed.','Every completed day counts toward your progress.','Completed roadmaps stay on your profile for your record.'].map(t=><p key={t} className="flex items-start gap-2 text-[13px] text-[#5B6472] dark:text-slate-300"><span className="text-[#7C3AED] dark:text-[#8B5CF6] mt-0.5 shrink-0">{I.check({width:15,height:15})}</span>{t}</p>)}
        </div>
      </Card>
      <Card title="PLAN" icon={I.settings({width:18,height:18})} summary={'Current plan: '+((getUser()?.plan||'free')==='free'?'Free':'Pro')} actionLabel="Open settings" actionTo="/settings">
        <div className="mt-3"><PlanCard plan={getUser()?.plan}/></div>
      </Card>
    </div>
  </div>
}
