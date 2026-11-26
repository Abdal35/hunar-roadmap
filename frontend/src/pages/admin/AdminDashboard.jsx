import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import api from '../../api';
import { SAMPLE_ADMIN_STATS } from '../../data';
export default function AdminDashboard(){
  const [s,setS]=useState(SAMPLE_ADMIN_STATS); const [offline,setOffline]=useState(false);
  useEffect(()=>{ api.adminStats().then(setS).catch(()=>setOffline(true)) },[]);
  const cards=[['Total users',s.total_users],['Roadmaps in library',s.roadmaps_in_library],['Roadmaps generated',s.roadmaps_generated],['Tasks submitted today',s.tasks_submitted_today],['Active users (7 days)',s.active_users_7d]];
  return <div className="w-full max-w-[1100px] mx-auto px-4 md:px-6 py-5 md:py-6">
    <p className="text-[11.5px] font-extrabold tracking-[.12em] text-[#7C3AED] dark:text-[#8B5CF6]">ADMIN · OVERVIEW</p>
    <h1 className="text-[26px] font-extrabold mt-1">Dashboard</h1>
    {offline && <p className="text-xs text-amber-600 font-semibold mt-1">Backend not reachable — showing sample data.</p>}
    <div className="grid grid-cols-2 md:grid-cols-5 gap-3 mt-4">
      {cards.map(([l,v])=><div key={l} className="bg-white dark:bg-[#151522] border border-[#DDD6FE] dark:border-[#262640] rounded-2xl p-4 shadow-sm"><p className="text-2xl font-extrabold text-[#7C3AED] dark:text-[#8B5CF6]">{v}</p><p className="text-xs text-[#5B6472] dark:text-slate-400 mt-0.5">{l}</p></div>)}
    </div>
    <div className="grid md:grid-cols-2 gap-4 md:gap-6 mt-4 md:mt-6 items-start">
      <section className="bg-white dark:bg-[#151522] border border-[#DDD6FE] dark:border-[#262640] rounded-2xl p-5 shadow-sm">
        <h2 className="font-extrabold text-[15px]">Recent activity</h2>
        <div className="mt-3 space-y-3">{(s.recent_activity||[]).map((a,i)=><div key={i} className="flex gap-3 border-b border-[#EDE9FE] dark:border-white/5 pb-3 last:border-0 last:pb-0">
          <span className="w-8 h-8 rounded-full bg-[#EDE9FE] dark:bg-[#2E1065] text-[#7C3AED] flex items-center justify-center text-xs font-extrabold shrink-0">{(a.user_name||'?')[0]}</span>
          <div className="min-w-0"><p className="text-sm font-semibold">{a.detail}</p><p className="text-xs text-[#5B6472] dark:text-slate-400">{a.user_name} · {a.created_at}</p></div></div>)}</div>
        <Link to="/admin/reports" className="inline-block mt-4 text-[#7C3AED] dark:text-[#8B5CF6] text-[13px] font-bold">View all activity →</Link>
      </section>
      <section className="bg-white dark:bg-[#151522] border border-[#DDD6FE] dark:border-[#262640] rounded-2xl p-5 shadow-sm">
        <h2 className="font-extrabold text-[15px]">Today's progress</h2>
        <p className="text-3xl font-extrabold mt-3 text-[#7C3AED] dark:text-[#8B5CF6]">{s.today_progress?.percent||0}%</p>
        <p className="text-sm text-[#5B6472] dark:text-slate-400 mt-1">{s.today_progress?.done||0} of {s.today_progress?.total||0} tasks done today across all users.</p>
        <div className="h-2.5 rounded-full bg-[#EDE9FE] dark:bg-white/10 mt-3 overflow-hidden"><i className="block h-full bg-[#7C3AED]" style={{width:(s.today_progress?.percent||0)+'%'}}/></div>
        <div className="flex gap-2 mt-5 flex-wrap">
          <Link to="/admin/users" className="bg-[#7C3AED] text-white text-[13px] font-bold px-4 py-2.5 rounded-full">Manage users</Link>
          <Link to="/admin/roadmaps" className="bg-[#EDE9FE] dark:bg-[#2E1065] text-[#7C3AED] dark:text-[#8B5CF6] text-[13px] font-bold px-4 py-2.5 rounded-full">Roadmap library</Link>
        </div>
      </section>
    </div>
    <div className="grid md:grid-cols-3 gap-4 md:gap-6 mt-4 md:mt-6">
      {[['Most used roadmap','Web Developer','142 uses · 8 weeks · 60 days'],['Top learner this week','Ayesha Khan','3 of 3 tasks done · 5-day streak'],['Provider status','Groq · openai/gpt-oss-120b','Key set · test it from Providers']].map(([t,v,sub])=>(
        <section key={t} className="bg-white dark:bg-[#151522] border border-[#DDD6FE] dark:border-[#262640] rounded-2xl p-5 shadow-sm">
          <h2 className="text-xs font-extrabold tracking-wider text-[#7C3AED] dark:text-[#8B5CF6]">{t.toUpperCase()}</h2>
          <p className="font-bold text-[17px] mt-2">{v}</p><p className="text-[13px] text-[#5B6472] dark:text-slate-400 mt-1">{sub}</p>
        </section>))}
    </div>
    <div className="bg-white dark:bg-[#151522] border border-[#DDD6FE] dark:border-[#262640] rounded-2xl p-5 mt-4 md:mt-6 shadow-sm flex flex-wrap items-center gap-3">
      <p className="flex-1 min-w-[220px] text-sm font-semibold">Quick actions — jump straight to the work that matters today.</p>
      <Link to="/admin/reports" className="bg-[#7C3AED] text-white text-[13px] font-bold px-4 py-2.5 rounded-full">Today's reports</Link>
      <Link to="/admin/providers" className="bg-[#EDE9FE] dark:bg-[#2E1065] text-[#7C3AED] dark:text-[#8B5CF6] text-[13px] font-bold px-4 py-2.5 rounded-full">Test provider</Link>
      <Link to="/admin/settings" className="bg-[#EDE9FE] dark:bg-[#2E1065] text-[#7C3AED] dark:text-[#8B5CF6] text-[13px] font-bold px-4 py-2.5 rounded-full">Admin settings</Link>
    </div>
  </div>
}
