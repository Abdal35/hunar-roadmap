import { useEffect, useState } from 'react';
import api from '../../api';

// Render helpers: backend values are shown as text only. Anything unexpected
// (object, array, null) becomes a dash instead of crashing the whole page.
const txt = (v) => (typeof v === 'string' && v.trim()) ? v : (typeof v === 'number' ? String(v) : '—');
const pct = (v) => { const n = Number(v); return Number.isFinite(n) ? Math.min(100, Math.max(0, Math.round(n))) : 0; };
const joined = (v) => { if (!v) return '—'; const d = new Date(v); return Number.isNaN(d.getTime()) ? '—' : d.toLocaleDateString(); };
const roadmapTitle = (r) => (r && typeof r === 'object' && typeof r.title === 'string') ? r.title : '—';
const taskLabel = (t) => (typeof t === 'string' ? t : (t && typeof t.title === 'string' ? t.title : null));

export default function AdminUsers(){
  const [users,setUsers]=useState([]); const [offline,setOffline]=useState(false); const [loaded,setLoaded]=useState(false);
  const [sel,setSel]=useState(null); const [detail,setDetail]=useState(null);
  useEffect(()=>{ api.adminUsers()
    .then(u=>{ setUsers(Array.isArray(u) ? u.filter(x=>x && typeof x==='object') : []); setLoaded(true) })
    .catch(()=>{ setOffline(true); setLoaded(true) }) },[]);
  const open=async(u)=>{ setSel(u); setDetail(null); try{ setDetail(await api.adminUser(u.id)) }catch{ setDetail({user:u,profile:{goal:u.goal,level:u.level},current_roadmap:u.current_roadmap,progress:{percent:u.progress_percent},tasks:[]}) } };
  const toggleActive=async(u)=>{ const next=!u.is_active; setUsers(us=>us.map(x=>x.id===u.id?{...x,is_active:next}:x)); try{ await api.adminPatchUser(u.id,{is_active:next}) }catch{ /* offline: local only */ } };
  const detailTasks = (detail && Array.isArray(detail.tasks)) ? detail.tasks.map(taskLabel).filter(Boolean) : [];
  return <div className="w-full max-w-[1100px] mx-auto px-4 md:px-6 py-5 md:py-6">
    <p className="text-[11.5px] font-extrabold tracking-[.12em] text-[#7C3AED] dark:text-[#8B5CF6]">ADMIN · PEOPLE</p>
    <h1 className="text-[26px] font-extrabold mt-1">Users</h1>
    {!loaded && <p className="text-sm text-[#5B6472] dark:text-slate-400 mt-4">Loading users…</p>}
    {offline && <p className="text-xs text-amber-600 font-semibold mt-1">Backend not reachable — no users to show right now. Please try again.</p>}
    {loaded && users.length===0 && !offline && <p className="text-sm text-[#5B6472] dark:text-slate-400 mt-4">No users yet — registered users will appear here.</p>}
    {users.length>0 && <div className="bg-white dark:bg-[#151522] border border-[#DDD6FE] dark:border-[#262640] rounded-2xl mt-4 shadow-sm overflow-x-auto">
      <table className="w-full text-sm min-w-[720px]"><thead><tr className="text-left text-xs text-[#5B6472] dark:text-slate-400 border-b border-[#DDD6FE] dark:border-[#262640]">
        <th className="px-4 py-3">Name</th><th className="px-4 py-3">Email</th><th className="px-4 py-3">Goal</th><th className="px-4 py-3">Level</th><th className="px-4 py-3">Roadmap</th><th className="px-4 py-3">Progress</th><th className="px-4 py-3">Joined</th><th className="px-4 py-3">Active</th></tr></thead>
      <tbody>{users.map(u=><tr key={u.id} onClick={()=>open(u)} className="border-b border-[#EDE9FE] dark:border-white/5 last:border-0 hover:bg-[#F5F3FF] dark:hover:bg-white/5 cursor-pointer">
        <td className="px-4 py-3 font-semibold">{txt(u.name)}{u.is_admin?' 👑':''}</td><td className="px-4 py-3 text-[#5B6472] dark:text-slate-400">{txt(u.email)}</td>
        <td className="px-4 py-3">{txt(u.goal)}</td><td className="px-4 py-3">{txt(u.level)}</td><td className="px-4 py-3">{roadmapTitle(u.current_roadmap)}</td>
        <td className="px-4 py-3"><div className="flex items-center gap-2"><div className="w-16 h-2 rounded-full bg-[#EDE9FE] dark:bg-white/10 overflow-hidden"><i className="block h-full bg-[#7C3AED]" style={{width:pct(u.progress_percent)+'%'}}/></div>{pct(u.progress_percent)}%</div></td>
        <td className="px-4 py-3 text-[#5B6472] dark:text-slate-400">{joined(u.joined_at)}</td>
        <td className="px-4 py-3" onClick={e=>e.stopPropagation()}><button onClick={()=>toggleActive(u)} role="switch" aria-checked={!!u.is_active} className={"w-11 h-6 rounded-full p-0.5 "+(u.is_active?'bg-[#7C3AED]':'bg-[#DDD6FE] dark:bg-white/20')}><span className={"block w-5 h-5 rounded-full bg-white shadow "+(u.is_active?'ml-5':'ml-0')}/></button></td>
      </tr>)}</tbody></table>
    </div>}
    <p className="text-xs text-[#5B6472] dark:text-slate-400 mt-2">Tap a row to view that user's detail. Toggle to activate / deactivate.</p>
    {sel && <>
      <div className="fixed inset-0 bg-black/40 z-40" onClick={()=>setSel(null)}/>
      <div className="fixed z-50 inset-x-4 bottom-4 md:inset-x-auto md:right-6 md:top-6 md:bottom-6 md:w-[420px] bg-white dark:bg-[#151522] rounded-2xl shadow-2xl p-5 overflow-y-auto">
        <div className="flex justify-between items-start"><div><h2 className="text-lg font-extrabold">{txt(sel.name)}</h2><p className="text-sm text-[#5B6472] dark:text-slate-400">{txt(sel.email)}</p></div><button onClick={()=>setSel(null)} className="text-[#5B6472] text-xl leading-none">×</button></div>
        {detail ? <div className="mt-4 space-y-3 text-sm">
          <p><b>Goal:</b> {txt(detail.profile?.goal ?? sel.goal)} · {txt(detail.profile?.level ?? sel.level)}</p>
          <p><b>Current roadmap:</b> {typeof detail.current_roadmap==='string' ? detail.current_roadmap : roadmapTitle(detail.current_roadmap?.title ? detail.current_roadmap : sel.current_roadmap)}</p>
          <p><b>Progress:</b> {pct(detail.progress?.percent ?? sel.progress_percent)}%</p>
          <p><b>Status:</b> {sel.is_active?'Active':'Deactivated'}{sel.is_admin?' · Admin':''}</p>
          <p><b>Tasks:</b> {detailTasks.length ? detailTasks.join(', ') : 'No task detail from the backend yet.'}</p>
        </div> : <p className="text-sm text-[#5B6472] mt-4">Loading user detail…</p>}
      </div>
    </>}
  </div>
}
