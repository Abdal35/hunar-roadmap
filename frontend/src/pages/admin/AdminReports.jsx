import { useEffect, useState } from 'react';
import api from '../../api';
import { AdminPage, AdminHeader, StatCard, StatusPill, adminCard } from '../../components/AdminUI';
export default function AdminReports(){
  const today=new Date().toISOString().slice(0,10);
  const [date,setDate]=useState(today); const [rows,setRows]=useState([]);
  const [activity,setActivity]=useState([]); const [subs,setSubs]=useState([]); const [offline,setOffline]=useState(false);
  useEffect(()=>{ let live=true;
    api.adminReports(date).then(d=>{ if(live){ const r=Array.isArray(d)?d:(d.reports||d.users||null); if(r) setRows(r); if(d.submissions) setSubs(d.submissions) } }).catch(()=>setOffline(true));
    api.adminActivity().then(d=>{ if(live){ const a=Array.isArray(d)?d:(d.activity||null); if(a) setActivity(a) } }).catch(()=>{});
    return ()=>{ live=false } },[date]);
  const totalDone=rows.reduce((a,r)=>a+(r.done||0),0);
  const activeToday=rows.filter(r=>(r.done||0)>0).length;
  return <AdminPage>
    <AdminHeader eyebrow="ADMIN · DAILY PROGRESS" title="Reports" subtitle="Who learned today, streaks and recent generations & submissions.">
      <label className="flex items-center gap-2 text-sm font-semibold">Date <input type="date" value={date} onChange={e=>setDate(e.target.value)} className="border border-[#DDD6FE] dark:border-[#262640] bg-[#F5F3FF] dark:bg-white/5 rounded-xl px-3 py-2 text-sm"/></label>
    </AdminHeader>
    <div className="grid grid-cols-3 gap-3 mt-4">
      <StatCard label="Users in report" value={rows.length}/>
      <StatCard label="Tasks done" value={totalDone}/>
      <StatCard label="Active today" value={activeToday}/>
    </div>
    {offline && <p className="text-xs text-amber-600 font-semibold mt-1">Backend not reachable — no reports to show right now. Please try again.</p>}
    <div className="hidden md:block bg-white dark:bg-[#151522] border border-[#DDD6FE] dark:border-[#262640] rounded-2xl mt-4 shadow-sm overflow-x-auto">
      {rows.length===0
        ? <p className="text-sm text-[#5B6472] dark:text-slate-400 p-5">No reports for this date yet — user progress will appear here once anyone learns that day.</p>
        : <table className="w-full text-sm min-w-[560px]"><thead><tr className="text-left text-xs text-[#5B6472] dark:text-slate-400 border-b border-[#DDD6FE] dark:border-[#262640]">
        <th className="px-4 py-3">User</th><th className="px-4 py-3">Done</th><th className="px-4 py-3">Remaining</th><th className="px-4 py-3">Streak</th><th className="px-4 py-3">Progress</th></tr></thead>
      <tbody>{rows.map((r,i)=><tr key={r.user_id||i} className="border-b border-[#EDE9FE] dark:border-white/5 last:border-0">
        <td className="px-4 py-3 font-semibold">{r.user_name||r.name}</td><td className="px-4 py-3">{r.done}</td><td className="px-4 py-3">{r.remaining}</td><td className="px-4 py-3">{r.streak} days</td>
        <td className="px-4 py-3"><div className="w-24 h-2 rounded-full bg-[#EDE9FE] dark:bg-white/10 overflow-hidden"><i className="block h-full bg-[#7C3AED]" style={{width:((r.percent??((r.done/((r.done+r.remaining)||1))*100)))+'%'}}/></div></td></tr>)}</tbody></table>}
    </div>
    {rows.length>0 && <div className="md:hidden space-y-3 mt-4">{rows.map((r,i)=>{const tot=(r.done+r.remaining)||1; const pct=r.percent??((r.done/tot)*100); return <div key={r.user_id||i} className={adminCard+" p-4"}>
      <div className="flex items-center gap-3"><span className="w-10 h-10 rounded-full bg-[#7C3AED] text-white flex items-center justify-center font-extrabold shrink-0">{String(r.user_name||r.name||'?')[0].toUpperCase()}</span>
      <div className="flex-1 min-w-0"><p className="font-extrabold truncate">{r.user_name||r.name}</p>
      <p className="text-[13px] text-[#5B6472] dark:text-slate-400">{r.done} done · {r.remaining} remaining</p></div>
      <StatusPill tone="violet">{r.streak} day streak</StatusPill></div>
      <div className="h-2.5 rounded-full bg-[#EDE9FE] dark:bg-white/10 mt-3 overflow-hidden"><i className="block h-full bg-[#7C3AED]" style={{width:pct+'%'}}/></div>
    </div>})}</div>}
    {rows.length===0 && <p className="md:hidden text-sm text-[#5B6472] dark:text-slate-400 mt-4">No reports for this date yet — user progress will appear here once anyone learns that day.</p>}
    <section className="bg-white dark:bg-[#151522] border border-[#DDD6FE] dark:border-[#262640] rounded-2xl p-5 mt-4 shadow-sm">
      <h2 className="font-extrabold text-[15px]">Recent generations &amp; submissions</h2>
      {activity.length===0
        ? <p className="text-sm text-[#5B6472] dark:text-slate-400 mt-3">No activity yet.</p>
        : <div className="mt-3 space-y-3">{activity.map((a,i)=><div key={a.id||i} className="flex gap-3 border-b border-[#EDE9FE] dark:border-white/5 pb-3 last:border-0 last:pb-0">
        <span className="w-8 h-8 rounded-full bg-[#EDE9FE] dark:bg-[#2E1065] text-[#7C3AED] flex items-center justify-center text-xs font-extrabold shrink-0">{(a.user_name||'?')[0]}</span>
        <div><p className="text-sm font-semibold">{a.detail}</p><p className="text-xs text-[#5B6472] dark:text-slate-400">{a.user_name} · {a.created_at}</p></div></div>)}</div>}
      {subs.length>0 && <div className="mt-4 space-y-2">{subs.map(s2=><div key={s2.id} className="flex flex-wrap items-center gap-2 text-sm border-t border-[#EDE9FE] dark:border-white/5 pt-2">
        <span className="font-semibold">{s2.user_name||'User'} · Day {s2.day}</span>
        {s2.link && <a className="text-[#7C3AED] font-semibold break-all" href={s2.link} target="_blank" rel="noreferrer">{s2.link}</a>}
        {s2.filename && <button type="button" className="text-[#7C3AED] font-semibold" onClick={async()=>{ try{ const blob=await api.adminSubmissionFile(s2.id); const url=URL.createObjectURL(blob); const a=document.createElement('a'); a.href=url; a.download=s2.filename; a.click(); URL.revokeObjectURL(url); }catch(e){} }}>Download {s2.filename}</button>}
      </div>)}</div>}
    </section>
  </AdminPage>
}
