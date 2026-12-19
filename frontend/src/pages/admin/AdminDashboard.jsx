import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import api from '../../api';
import { AdminPage, AdminHeader, StatCard, StatusPill, adminCard } from '../../components/AdminUI';
export default function AdminDashboard(){
  const [s,setS]=useState(null); const [offline,setOffline]=useState(false);
  const [mostUsed,setMostUsed]=useState(null); const [topLearner,setTopLearner]=useState(null); const [provider,setProvider]=useState(null);
  useEffect(()=>{
    api.adminStats().then(setS).catch(()=>setOffline(true));
    api.adminRoadmaps().then(rows=>{ if(Array.isArray(rows)&&rows.length){ const m=rows.slice().sort((a,b)=>(b.times_used||0)-(a.times_used||0))[0]; setMostUsed(m) } }).catch(()=>{});
    const today=new Date().toISOString().slice(0,10);
    api.adminReports(today).then(d=>{ const users=d.users||[]; if(users.length){ const t=users.slice().sort((a,b)=>(b.done-a.done)||(b.streak-a.streak))[0]; setTopLearner(t) } }).catch(()=>{});
    Promise.all([api.adminProviders(),api.adminCustomModels().catch(()=>[])]).then(([d,models])=>{
      const list=d.providers||[]; const activeId=d.active_provider;
      const custom=(Array.isArray(models)?models:[]).find(m=>m.id===activeId);
      if(custom) setProvider({name:custom.display_name||custom.model,active_model:custom.model,key_set:custom.key_set,status:custom.status,custom:true});
      else { const active=list.find(p=>p.slug===activeId); if(active) setProvider(active); }
    }).catch(()=>{});
  },[]);
  const cards=[['Total users',s?.total_users??0],['Roadmaps in library',s?.roadmaps_in_library??0],['Roadmaps generated',s?.roadmaps_generated??0],['Tasks submitted today',s?.tasks_submitted_today??0],['Active users (7 days)',s?.active_users_7d??0]];
  const activity=s?.recent_activity||[];
  return <AdminPage>
    <AdminHeader eyebrow="ADMIN · OVERVIEW" title="Dashboard" subtitle="Users, roadmaps, tasks and the active model — at a glance.">
      <StatusPill tone={offline?'down':'ok'}>{offline?'Backend offline':'System online'}</StatusPill>
    </AdminHeader>
    {offline && <p className="text-xs text-amber-600 font-semibold mt-1">Backend not reachable — no data to show right now. Please try again.</p>}
    <div className="grid grid-cols-2 md:grid-cols-5 gap-3 md:gap-4 mt-4 md:mt-6 auto-rows-fr items-stretch">
      {cards.map(([l,v],i)=><StatCard key={l} label={l} value={v} className={i===cards.length-1?'col-span-2 md:col-span-1':''}/>)}
    </div>
    <div className="grid md:grid-cols-2 gap-4 md:gap-6 mt-4 md:mt-6 items-stretch auto-rows-fr">
      <section className="bg-white dark:bg-[#151522] border border-[#DDD6FE] dark:border-[#262640] rounded-2xl p-5 shadow-sm h-full flex flex-col">
        <h2 className="font-extrabold text-[15px]">Recent activity</h2>
        {activity.length===0
          ? <p className="text-sm text-[#5B6472] dark:text-slate-400 mt-3">No activity yet — roadmaps generated and tasks submitted will appear here.</p>
          : <div className="mt-3 space-y-3">{activity.map((a,i)=><div key={a.id||i} className="flex gap-3 border-b border-[#EDE9FE] dark:border-white/5 pb-3 last:border-0 last:pb-0">
            <span className="w-8 h-8 rounded-full bg-[#EDE9FE] dark:bg-[#2E1065] text-[#7C3AED] flex items-center justify-center text-xs font-extrabold shrink-0">{(a.user_name||'?')[0]}</span>
            <div className="min-w-0"><p className="text-sm font-semibold">{a.detail}</p><p className="text-xs text-[#5B6472] dark:text-slate-400">{a.user_name} · {a.created_at}</p></div></div>)}</div>}
        <Link to="/admin/reports" className="inline-block mt-auto pt-4 text-[#7C3AED] dark:text-[#8B5CF6] text-[13px] font-bold">View all activity →</Link>
      </section>
      <section className="bg-white dark:bg-[#151522] border border-[#DDD6FE] dark:border-[#262640] rounded-2xl p-5 shadow-sm h-full flex flex-col">
        <h2 className="font-extrabold text-[15px]">Today's progress</h2>
        <p className="text-3xl font-extrabold mt-3 text-[#7C3AED] dark:text-[#8B5CF6]">{s?.today_progress?.percent||0}%</p>
        <p className="text-sm text-[#5B6472] dark:text-slate-400 mt-1">{s?.today_progress?.done||0} of {s?.today_progress?.total||0} users finished today's task.</p>
        <div className="h-2.5 rounded-full bg-[#EDE9FE] dark:bg-white/10 mt-3 overflow-hidden"><i className="block h-full bg-[#7C3AED]" style={{width:(s?.today_progress?.percent||0)+'%'}}/></div>
        <div className="flex gap-2 mt-auto pt-5 flex-wrap">
          <Link to="/admin/users" className="bg-[#7C3AED] text-white text-[13px] font-bold px-4 py-2.5 rounded-full">Manage users</Link>
          <Link to="/admin/roadmaps" className="bg-[#EDE9FE] dark:bg-[#2E1065] text-[#7C3AED] dark:text-[#8B5CF6] text-[13px] font-bold px-4 py-2.5 rounded-full">Roadmap library</Link>
        </div>
      </section>
    </div>
    <div className="grid md:grid-cols-3 gap-4 md:gap-6 mt-4 md:mt-6 items-stretch auto-rows-fr">
      <section className="bg-white dark:bg-[#151522] border border-[#DDD6FE] dark:border-[#262640] rounded-2xl p-5 shadow-sm h-full flex flex-col">
        <h2 className="text-xs font-extrabold tracking-wider text-[#7C3AED] dark:text-[#8B5CF6]">MOST USED ROADMAP</h2>
        <p className="font-bold text-[17px] mt-2">{mostUsed?.title||'—'}</p>
        <p className="text-[13px] text-[#5B6472] dark:text-slate-400 mt-1">{mostUsed? `${mostUsed.times_used||0} uses · ${mostUsed.weeks||0} weeks · ${mostUsed.days||0} days` : 'No roadmap used yet.'}</p>
      </section>
      <section className="bg-white dark:bg-[#151522] border border-[#DDD6FE] dark:border-[#262640] rounded-2xl p-5 shadow-sm h-full flex flex-col">
        <h2 className="text-xs font-extrabold tracking-wider text-[#7C3AED] dark:text-[#8B5CF6]">TOP LEARNER TODAY</h2>
        <p className="font-bold text-[17px] mt-2">{topLearner?.name||topLearner?.user_name||'—'}</p>
        <p className="text-[13px] text-[#5B6472] dark:text-slate-400 mt-1">{topLearner? `${topLearner.done||0} tasks done · ${topLearner.streak||0}-day streak` : 'No learner activity today yet.'}</p>
      </section>
      <section className="bg-white dark:bg-[#151522] border border-[#DDD6FE] dark:border-[#262640] rounded-2xl p-5 shadow-sm h-full flex flex-col">
        <h2 className="text-xs font-extrabold tracking-wider text-[#7C3AED] dark:text-[#8B5CF6]">PROVIDER STATUS</h2>
        <p className="font-bold text-[17px] mt-2">{provider? `${provider.name} · ${provider.active_model||''}` : '—'}</p>
        <p className="text-[13px] text-[#5B6472] dark:text-slate-400 mt-1">{provider? (provider.status==='down' ? 'Down — check Providers' : provider.key_set? (provider.custom?'Custom model · key set':'Key set · test it from Providers') : 'No key set yet') : 'No provider data yet.'}</p>
      </section>
    </div>
    <div className="bg-white dark:bg-[#151522] border border-[#DDD6FE] dark:border-[#262640] rounded-2xl p-5 mt-4 md:mt-6 shadow-sm flex flex-wrap items-center gap-3">
      <p className="flex-1 min-w-[220px] text-sm font-semibold">Quick actions — jump straight to the work that matters today.</p>
      <Link to="/admin/reports" className="bg-[#7C3AED] text-white text-[13px] font-bold px-4 py-2.5 rounded-full">Today's reports</Link>
      <Link to="/admin/providers" className="bg-[#EDE9FE] dark:bg-[#2E1065] text-[#7C3AED] dark:text-[#8B5CF6] text-[13px] font-bold px-4 py-2.5 rounded-full">Test provider</Link>
      <Link to="/admin/settings" className="bg-[#EDE9FE] dark:bg-[#2E1065] text-[#7C3AED] dark:text-[#8B5CF6] text-[13px] font-bold px-4 py-2.5 rounded-full">Admin settings</Link>
    </div>
  </AdminPage>
}
