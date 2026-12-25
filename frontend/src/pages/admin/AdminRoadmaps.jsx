import { useEffect, useState } from 'react';
import api from '../../api';
import I from '../../components/icons';
import { AdminPage, AdminHeader, StatCard, StatusPill, SheetClose, sheetHeader, adminCard, btnPrimary } from '../../components/AdminUI';
export default function AdminRoadmaps(){
  const [rows,setRows]=useState([]); const [offline,setOffline]=useState(false); const [loaded,setLoaded]=useState(false);
  const [view,setView]=useState(null); const [editing,setEditing]=useState(null);
  const [form,setForm]=useState({title:'',description:'',json:''}); const [msg,setMsg]=useState(''); const [confirmDel,setConfirmDel]=useState(null);
  useEffect(()=>{ api.adminRoadmaps().then(r=>{ if(Array.isArray(r)) setRows(r); setLoaded(true) }).catch(()=>{ setOffline(true); setLoaded(true) }) },[]);
  useEffect(()=>{ if(!view && !editing && !confirmDel) return; const k=e=>{ if(e.key==='Escape'){ setView(null); setEditing(null); setConfirmDel(null); } };
    document.addEventListener('keydown',k); return ()=>document.removeEventListener('keydown',k); },[view,editing,confirmDel]);
  const openView=async(r)=>{ setView(r); try{ const full=await api.adminRoadmap(r.slug); setView({...r,...full}) }catch{ setView({...r,months:[]}) } };
  const openEdit=async(r)=>{ try{ const full=await api.adminRoadmap(r.slug); setForm({title:full.title||r.title,description:full.description||'',json:JSON.stringify(full,null,2)}) }catch{ setForm({title:r.title,description:'',json:''}); setMsg('Could not load that roadmap — the backend is not reachable.') } setEditing(r) };
  const openAdd=()=>{ setForm({title:'',description:'',json:JSON.stringify({slug:'',title:'',goal:'',level:'Beginner',duration:'',total_days:0,months:[]},null,2)}); setEditing({slug:'__new__'}) };
  const save=async()=>{ let data; try{ data=JSON.parse(form.json) }catch{ setMsg('The JSON outline is not valid JSON.'); return }
    try{
      if(editing.slug==='__new__'){ const created=await api.adminCreateRoadmap({...data,title:form.title,description:form.description}); setRows(rs=>[...rs,{slug:created.slug||data.slug||form.title.toLowerCase().replace(/\s+/g,'-'),title:form.title,weeks:data.months?.reduce((a,m)=>a+m.weeks.length,0)||0,days:data.total_days||0,times_used:0}]) }
      else { await api.adminUpdateRoadmap(editing.slug,{title:form.title,description:form.description,data}); setRows(rs=>rs.map(x=>x.slug===editing.slug?{...x,title:form.title}:x)) }
      setMsg('Saved.'); setEditing(null);
    }catch(e){ setMsg(e.network?'Backend not reachable — not saved.':(e.message||'Save failed')) } };
  const del=async(r)=>{ try{ await api.adminDeleteRoadmap(r.slug) }catch{ /* offline */ } setRows(rs=>rs.filter(x=>x.slug!==r.slug)); setConfirmDel(null); setView(null) };
  return <AdminPage>
    <AdminHeader eyebrow="ADMIN · ROADMAP LIBRARY" title="Roadmaps" subtitle="Pre-built roadmaps served to users — view, edit or add new ones.">
      <button onClick={openAdd} className={btnPrimary}>{I.plus({width:14,height:14})} Add roadmap</button>
    </AdminHeader>
    {offline && <p className="text-xs text-amber-600 font-semibold mt-1">Backend not reachable — no roadmaps to show right now. Please try again.</p>}
    {msg && <p className="text-green-600 text-sm font-semibold mt-2">{msg}</p>}
    {loaded && rows.length===0 && !offline && <p className="text-sm text-[#5B6472] dark:text-slate-400 mt-4">No roadmaps in the library yet.</p>}
    <div className="grid grid-cols-3 gap-3 mt-4">
      {[['Roadmaps in library',rows.length],['Total times used',rows.reduce((a,r)=>a+(r.times_used||0),0)],['Most used',rows.slice().sort((a,b)=>(b.times_used||0)-(a.times_used||0))[0]?.title||'—']].map(([l,v])=>(
        <StatCard key={l} label={l} value={v}/>))}
    </div>
    <div className="hidden md:block bg-white dark:bg-[#151522] border border-[#DDD6FE] dark:border-[#262640] rounded-2xl mt-4 shadow-sm overflow-x-auto">
      <table className="w-full text-sm min-w-[640px]"><thead><tr className="text-left text-xs text-[#5B6472] dark:text-slate-400 border-b border-[#DDD6FE] dark:border-[#262640]">
        <th className="px-4 py-3">Title</th><th className="px-4 py-3">Slug</th><th className="px-4 py-3">Weeks</th><th className="px-4 py-3">Days</th><th className="px-4 py-3">Times used</th><th className="px-4 py-3">Actions</th></tr></thead>
      <tbody>{rows.map(r=><tr key={r.slug} className="border-b border-[#EDE9FE] dark:border-white/5 last:border-0 hover:bg-[#F5F3FF] dark:hover:bg-white/5">
        <td className="px-4 py-3 font-semibold">{r.title}</td><td className="px-4 py-3 text-[#5B6472] dark:text-slate-400">{r.slug}</td>
        <td className="px-4 py-3">{r.weeks}</td><td className="px-4 py-3">{r.days}</td><td className="px-4 py-3">{r.times_used}</td>
        <td className="px-4 py-3"><div className="flex gap-1.5">
          <button onClick={()=>openView(r)} title="View" aria-label="View roadmap" className="w-8 h-8 rounded-lg bg-[#EDE9FE] dark:bg-[#2E1065] text-[#7C3AED] flex items-center justify-center">{I.eye({width:15,height:15})}</button>
          <button onClick={()=>openEdit(r)} title="Edit" aria-label="Edit roadmap" className="w-8 h-8 rounded-lg bg-[#EDE9FE] dark:bg-[#2E1065] text-[#7C3AED] flex items-center justify-center">{I.edit({width:15,height:15})}</button>
          <button onClick={()=>setConfirmDel(r)} title="Delete" aria-label="Delete roadmap" className="w-8 h-8 rounded-lg bg-red-50 dark:bg-red-900/30 text-red-600 flex items-center justify-center">{I.trash({width:15,height:15})}</button>
        </div></td></tr>)}</tbody></table>
    </div>
    {rows.length>0 && <div className="md:hidden space-y-3 mt-4">{rows.map(r=><div key={r.slug} className={adminCard+" p-4"}>
      <div className="flex items-start justify-between gap-2"><div className="min-w-0"><p className="font-extrabold break-words">{r.title}</p>
      <p className="text-[13px] text-[#5B6472] dark:text-slate-400 break-all">{r.slug}</p></div>
      <StatusPill tone="violet">{r.times_used} uses</StatusPill></div>
      <p className="text-[13px] text-[#5B6472] dark:text-slate-400 mt-2">{r.weeks} weeks · {r.days} days</p>
      <div className="flex gap-2 mt-3">
        <button onClick={()=>openView(r)} className="flex-1 bg-[#7C3AED] text-white font-bold py-2.5 rounded-full text-sm">View</button>
        <button onClick={()=>openEdit(r)} className="flex-1 bg-[#EDE9FE] dark:bg-white/10 text-[#7C3AED] dark:text-[#8B5CF6] font-bold py-2.5 rounded-full text-sm">Edit</button>
        <button onClick={()=>setConfirmDel(r)} className="px-4 bg-red-50 dark:bg-red-500/10 text-red-600 font-bold py-2.5 rounded-full text-sm">Delete</button>
      </div></div>)}</div>}
    {confirmDel && <div className="fixed inset-0 z-50 flex items-center justify-center p-4"><div className="absolute inset-0 bg-black/40" onClick={()=>setConfirmDel(null)}/>
      <div className="relative bg-white dark:bg-[#151522] rounded-2xl p-5 w-full max-w-sm shadow-2xl"><h2 className="font-extrabold text-lg">Delete “{confirmDel.title}”?</h2>
        <p className="text-sm text-[#5B6472] dark:text-slate-400 mt-1">This removes the roadmap from the library. Users already on it keep their copy.</p>
        <div className="flex gap-2 mt-4"><button onClick={()=>del(confirmDel)} className="flex-1 bg-red-600 text-white font-bold py-2.5 rounded-full text-sm">Delete</button>
        <button onClick={()=>setConfirmDel(null)} className="flex-1 bg-[#EDE9FE] dark:bg-white/10 text-[#7C3AED] font-bold py-2.5 rounded-full text-sm">Cancel</button></div></div></div>}
    {view && <><div className="fixed inset-0 bg-black/40 z-40" onClick={()=>setView(null)}/>
      <div className="fixed z-50 inset-x-4 bottom-4 md:inset-x-auto md:right-6 md:top-6 md:bottom-6 md:w-[460px] bg-white dark:bg-[#151522] rounded-2xl shadow-2xl p-5 overflow-y-auto max-h-[88dvh] md:max-h-none">
        <div className={sheetHeader}><div className="min-w-0"><h2 className="text-lg font-extrabold break-words">{view.title}</h2><p className="text-sm text-[#5B6472] dark:text-slate-400 break-all">{view.slug} · {view.weeks} weeks · {view.days} days · used {view.times_used} times</p></div><SheetClose onClick={()=>setView(null)} label="Close roadmap view"/></div>
        {(view.months||[]).map((m,i)=><div key={i} className="mt-4"><p className="text-xs font-extrabold tracking-wider text-[#7C3AED]">{m.title}</p>{m.weeks.map(w=><div key={w.week} className="mt-2 border border-[#DDD6FE] dark:border-[#262640] rounded-xl p-3"><p className="text-sm font-bold">Week {w.week} — {w.title}</p><p className="text-xs text-[#5B6472] dark:text-slate-400">{w.days.map(d=>'Day '+d.day+': '+d.title).join(' · ')}</p></div>)}</div>)}
      </div></>}
    {editing && <><div className="fixed inset-0 bg-black/40 z-40" onClick={()=>setEditing(null)}/>
      <div className="fixed z-50 inset-x-4 bottom-4 md:inset-x-auto md:right-6 md:top-6 md:bottom-6 md:w-[520px] bg-white dark:bg-[#151522] rounded-2xl shadow-2xl p-5 overflow-y-auto max-h-[88dvh] md:max-h-none">
        <div className={sheetHeader}><h2 className="text-lg font-extrabold">{editing.slug==='__new__'?'Add roadmap':'Edit roadmap'}</h2><SheetClose onClick={()=>setEditing(null)} label="Close roadmap editor"/></div>
        <label className="block text-sm font-bold mt-4 mb-1.5">Title</label>
        <input value={form.title} onChange={e=>setForm({...form,title:e.target.value})} className="w-full border border-[#DDD6FE] dark:border-[#262640] rounded-xl px-3.5 py-2.5 text-sm bg-white dark:bg-[#0A0A14]"/>
        <label className="block text-sm font-bold mt-3 mb-1.5">Description</label>
        <input value={form.description} onChange={e=>setForm({...form,description:e.target.value})} className="w-full border border-[#DDD6FE] dark:border-[#262640] rounded-xl px-3.5 py-2.5 text-sm bg-white dark:bg-[#0A0A14]"/>
        <label className="block text-sm font-bold mt-3 mb-1.5">Outline (JSON)</label>
        <textarea value={form.json} onChange={e=>setForm({...form,json:e.target.value})} rows={14} spellCheck={false} className="w-full border border-[#DDD6FE] dark:border-[#262640] rounded-xl p-3 text-xs font-mono bg-white dark:bg-[#0A0A14]"/>
        <div className="flex gap-2 mt-4"><button onClick={save} className="flex-1 bg-[#7C3AED] text-white font-bold py-3 rounded-full text-sm">Save roadmap</button>
        <button onClick={()=>setEditing(null)} className="flex-1 bg-[#EDE9FE] dark:bg-white/10 text-[#7C3AED] font-bold py-3 rounded-full text-sm">Cancel</button></div>
      </div></>}
  </AdminPage>
}
