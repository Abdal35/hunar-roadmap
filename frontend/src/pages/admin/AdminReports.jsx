import { useEffect, useState } from 'react';
import api from '../../api';
export default function AdminReports(){
  const today=new Date().toISOString().slice(0,10);
  const [date,setDate]=useState(today); const [rows,setRows]=useState([]);
  const [activity,setActivity]=useState([]); const [offline,setOffline]=useState(false);
  useEffect(()=>{ let live=true;
    api.adminReports(date).then(d=>{ if(live){ const r=Array.isArray(d)?d:(d.reports||d.users||null); if(r) setRows(r) } }).catch(()=>setOffline(true));
    api.adminActivity().then(d=>{ if(live){ const a=Array.isArray(d)?d:(d.activity||null); if(a) setActivity(a) } }).catch(()=>{});
    return ()=>{ live=false } },[date]);
  return <div className="w-full max-w-[1100px] mx-auto px-4 md:px-6 py-5 md:py-6">
    <p className="text-[11.5px] font-extrabold tracking-[.12em] text-[#7C3AED] dark:text-[#8B5CF6]">ADMIN · DAILY PROGRESS</p>
    <div className="flex flex-wrap items-center justify-between gap-3 mt-1"><h1 className="text-[26px] font-extrabold">Reports</h1>
      <label className="flex items-center gap-2 text-sm font-semibold">Date <input type="date" value={date} onChange={e=>setDate(e.target.value)} className="border border-[#DDD6FE] dark:border-[#262640] bg-white dark:bg-[#151522] rounded-xl px-3 py-2 text-sm"/></label></div>
    {offline && <p className="text-xs text-amber-600 font-semibold mt-1">Backend not reachable — no reports to show right now. Please try again.</p>}
    <div className="bg-white dark:bg-[#151522] border border-[#DDD6FE] dark:border-[#262640] rounded-2xl mt-4 shadow-sm overflow-x-auto">
      {rows.length===0
        ? <p className="text-sm text-[#5B6472] dark:text-slate-400 p-5">No reports for this date yet — user progress will appear here once anyone learns that day.</p>
        : <table className="w-full text-sm min-w-[560px]"><thead><tr className="text-left text-xs text-[#5B6472] dark:text-slate-400 border-b border-[#DDD6FE] dark:border-[#262640]">
        <th className="px-4 py-3">User</th><th className="px-4 py-3">Done</th><th className="px-4 py-3">Remaining</th><th className="px-4 py-3">Streak</th><th className="px-4 py-3">Progress</th></tr></thead>
      <tbody>{rows.map((r,i)=><tr key={r.user_id||i} className="border-b border-[#EDE9FE] dark:border-white/5 last:border-0">
        <td className="px-4 py-3 font-semibold">{r.user_name||r.name}</td><td className="px-4 py-3">{r.done}</td><td className="px-4 py-3">{r.remaining}</td><td className="px-4 py-3">{r.streak} days</td>
        <td className="px-4 py-3"><div className="w-24 h-2 rounded-full bg-[#EDE9FE] dark:bg-white/10 overflow-hidden"><i className="block h-full bg-[#7C3AED]" style={{width:((r.done/((r.done+r.remaining)||1))*100)+'%'}}/></div></td></tr>)}</tbody></table>}
    </div>
    <section className="bg-white dark:bg-[#151522] border border-[#DDD6FE] dark:border-[#262640] rounded-2xl p-5 mt-4 shadow-sm">
      <h2 className="font-extrabold text-[15px]">Recent generations &amp; submissions</h2>
      {activity.length===0
        ? <p className="text-sm text-[#5B6472] dark:text-slate-400 mt-3">No activity yet.</p>
        : <div className="mt-3 space-y-3">{activity.map((a,i)=><div key={a.id||i} className="flex gap-3 border-b border-[#EDE9FE] dark:border-white/5 pb-3 last:border-0 last:pb-0">
        <span className="w-8 h-8 rounded-full bg-[#EDE9FE] dark:bg-[#2E1065] text-[#7C3AED] flex items-center justify-center text-xs font-extrabold shrink-0">{(a.user_name||'?')[0]}</span>
        <div><p className="text-sm font-semibold">{a.detail}</p><p className="text-xs text-[#5B6472] dark:text-slate-400">{a.user_name} · {a.created_at}</p></div></div>)}</div>}
    </section>
  </div>
}
