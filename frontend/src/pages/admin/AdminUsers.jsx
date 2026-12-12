import { useEffect, useState } from 'react';
import api from '../../api';

// Render helpers: backend values are shown as text only. Anything unexpected
// (object, array, null) becomes a dash instead of crashing the whole page.
const txt = (v) => (typeof v === 'string' && v.trim()) ? v : (typeof v === 'number' ? String(v) : '—');
const pct = (v) => { const n = Number(v); return Number.isFinite(n) ? Math.min(100, Math.max(0, Math.round(n))) : 0; };
const joined = (v) => { if (!v) return '—'; const d = new Date(v); return Number.isNaN(d.getTime()) ? '—' : d.toLocaleDateString(); };
const roadmapTitle = (r) => (r && typeof r === 'object' && typeof r.title === 'string') ? r.title : '—';
const taskLabel = (t) => (typeof t === 'string' ? t : (t && typeof t.title === 'string' ? t.title : null));

const inputCls = "w-full border border-[#DDD6FE] dark:border-[#262640] bg-white dark:bg-[#0A0A14] rounded-xl px-3 py-2.5 text-sm";
const labelCls = "block text-xs font-bold text-[#5B6472] dark:text-slate-400 mb-1";

function UserForm({ initial, submitLabel, onSubmit, onCancel, busy, error }){
  const [form,setForm]=useState(initial);
  const set=(k,v)=>setForm(f=>({...f,[k]:v}));
  return <form onSubmit={e=>{e.preventDefault(); onSubmit(form);}} className="mt-4 space-y-3">
    <div><label className={labelCls}>Name</label>
      <input className={inputCls} value={form.name} onChange={e=>set('name',e.target.value)} required placeholder="Full name"/></div>
    <div><label className={labelCls}>Username</label>
      <input className={inputCls} value={form.username} onChange={e=>set('username',e.target.value)} required placeholder="username"/></div>
    <div><label className={labelCls}>Email</label>
      <input className={inputCls} type="email" value={form.email} onChange={e=>set('email',e.target.value)} required placeholder="user@example.com"/></div>
    <div><label className={labelCls}>{initial.passwordRequired ? 'Password' : 'New password (leave empty to keep current)'}</label>
      <input className={inputCls} type="password" value={form.password} onChange={e=>set('password',e.target.value)}
        required={!!initial.passwordRequired} placeholder="••••••••"/></div>
    <label className="flex items-center gap-2 text-sm font-semibold">
      <input type="checkbox" checked={!!form.is_admin} onChange={e=>set('is_admin',e.target.checked)} className="w-4 h-4 accent-[#7C3AED]"/>
      Admin account</label>
    {error && <p className="text-sm text-red-600 font-semibold">{error}</p>}
    <div className="flex gap-2 pt-1">
      <button disabled={busy} className="flex-1 bg-[#7C3AED] text-white font-bold py-3 rounded-full text-sm disabled:opacity-60">{busy?'Saving…':submitLabel}</button>
      <button type="button" onClick={onCancel} className="flex-1 bg-[#EDE9FE] dark:bg-white/10 text-[#7C3AED] dark:text-[#8B5CF6] font-bold py-3 rounded-full text-sm">Cancel</button>
    </div>
  </form>;
}

export default function AdminUsers(){
  const [users,setUsers]=useState([]); const [offline,setOffline]=useState(false); const [loaded,setLoaded]=useState(false);
  const [sel,setSel]=useState(null); const [detail,setDetail]=useState(null);
  const [adding,setAdding]=useState(false); const [editing,setEditing]=useState(false);
  const [busy,setBusy]=useState(false); const [formError,setFormError]=useState('');
  const [msg,setMsg]=useState('');
  const load=()=>api.adminUsers()
    .then(u=>{ setUsers(Array.isArray(u) ? u.filter(x=>x && typeof x==='object') : []); setLoaded(true) })
    .catch(()=>{ setOffline(true); setLoaded(true) });
  useEffect(()=>{ load() },[]);
  const open=async(u)=>{ setSel(u); setDetail(null); setEditing(false); setFormError('');
    try{ setDetail(await api.adminUser(u.id)) }
    catch{ setDetail({user:u,profile:{goal:u.goal,level:u.level},current_roadmap:u.current_roadmap,progress:{percent:u.progress_percent},tasks:[]}) } };
  const toggleActive=async(u)=>{ const next=!u.is_active; setUsers(us=>us.map(x=>x.id===u.id?{...x,is_active:next}:x));
    try{ await api.adminPatchUser(u.id,{is_active:next}) }catch{ setMsg('Could not save — please try again.'); load(); } };
  const createUser=async(form)=>{ setBusy(true); setFormError('');
    try{ await api.adminCreateUser({name:form.name,username:form.username,email:form.email,password:form.password,is_admin:!!form.is_admin});
      setAdding(false); setMsg('User created.'); load(); }
    catch(e){ setFormError(e.message||'Could not create user.'); }
    finally{ setBusy(false); } };
  const updateUser=async(form)=>{ setBusy(true); setFormError('');
    const patch={name:form.name,username:form.username,email:form.email,is_admin:!!form.is_admin};
    if(form.password) patch.password=form.password;
    try{ const updated=await api.adminPatchUser(sel.id,patch);
      setSel(s=>({...s,...updated})); setEditing(false); setMsg('User updated.'); load(); }
    catch(e){ setFormError(e.message||'Could not update user.'); }
    finally{ setBusy(false); } };
  const deleteUser=async(u)=>{
    if(!window.confirm(`Delete user "${txt(u.name)}" (${txt(u.email)})?\n\nTheir account, roadmap, tasks and progress will be permanently removed.`)) return;
    try{ await api.adminDeleteUser(u.id); setSel(null); setMsg('User deleted.'); load(); }
    catch(e){ setMsg(e.message||'Could not delete user.'); } };
  const detailTasks = (detail && Array.isArray(detail.tasks)) ? detail.tasks.map(taskLabel).filter(Boolean) : [];
  return <div className="w-full max-w-[1100px] mx-auto px-4 md:px-6 py-5 md:py-6">
    <div className="flex items-start justify-between gap-3 flex-wrap">
      <div>
        <p className="text-[11.5px] font-extrabold tracking-[.12em] text-[#7C3AED] dark:text-[#8B5CF6]">ADMIN · PEOPLE</p>
        <h1 className="text-[26px] font-extrabold mt-1">Users</h1>
      </div>
      <button onClick={()=>{setAdding(true); setFormError('');}}
        className="bg-[#7C3AED] text-white text-sm font-bold px-5 py-2.5 rounded-full mt-2">+ Add user</button>
    </div>
    {msg && <p className="text-sm text-green-600 font-semibold mt-2">{msg}</p>}
    {!loaded && <p className="text-sm text-[#5B6472] dark:text-slate-400 mt-4">Loading users…</p>}
    {offline && <p className="text-xs text-amber-600 font-semibold mt-1">Backend not reachable — no users to show right now. Please try again.</p>}
    {loaded && users.length===0 && !offline && <p className="text-sm text-[#5B6472] dark:text-slate-400 mt-4">No users yet — registered users will appear here.</p>}
    {users.length>0 && <div className="bg-white dark:bg-[#151522] border border-[#DDD6FE] dark:border-[#262640] rounded-2xl mt-4 shadow-sm overflow-x-auto">
      <table className="w-full text-sm min-w-[820px]"><thead><tr className="text-left text-xs text-[#5B6472] dark:text-slate-400 border-b border-[#DDD6FE] dark:border-[#262640]">
        <th className="px-4 py-3">Name</th><th className="px-4 py-3">Email</th><th className="px-4 py-3">Goal</th><th className="px-4 py-3">Level</th><th className="px-4 py-3">Roadmap</th><th className="px-4 py-3">Progress</th><th className="px-4 py-3">Joined</th><th className="px-4 py-3">Active</th><th className="px-4 py-3">Actions</th></tr></thead>
      <tbody>{users.map(u=><tr key={u.id} onClick={()=>open(u)} className="border-b border-[#EDE9FE] dark:border-white/5 last:border-0 hover:bg-[#F5F3FF] dark:hover:bg-white/5 cursor-pointer">
        <td className="px-4 py-3 font-semibold">{txt(u.name)}{u.is_admin?' 👑':''}</td><td className="px-4 py-3 text-[#5B6472] dark:text-slate-400">{txt(u.email)}</td>
        <td className="px-4 py-3">{txt(u.goal)}</td><td className="px-4 py-3">{txt(u.level)}</td><td className="px-4 py-3">{roadmapTitle(u.current_roadmap)}</td>
        <td className="px-4 py-3"><div className="flex items-center gap-2"><div className="w-16 h-2 rounded-full bg-[#EDE9FE] dark:bg-white/10 overflow-hidden"><i className="block h-full bg-[#7C3AED]" style={{width:pct(u.progress_percent)+'%'}}/></div>{pct(u.progress_percent)}%</div></td>
        <td className="px-4 py-3 text-[#5B6472] dark:text-slate-400">{joined(u.joined_at)}</td>
        <td className="px-4 py-3" onClick={e=>e.stopPropagation()}><button onClick={()=>toggleActive(u)} role="switch" aria-checked={!!u.is_active} title={u.is_active?'Deactivate user':'Activate user'} className={"w-11 h-6 rounded-full p-0.5 "+(u.is_active?'bg-[#7C3AED]':'bg-[#DDD6FE] dark:bg-white/20')}><span className={"block w-5 h-5 rounded-full bg-white shadow "+(u.is_active?'ml-5':'ml-0')}/></button></td>
        <td className="px-4 py-3" onClick={e=>e.stopPropagation()}>
          <div className="flex gap-2">
            <button onClick={()=>{open(u); setEditing(true);}} className="text-[#7C3AED] dark:text-[#8B5CF6] text-[13px] font-bold">Edit</button>
            <button onClick={()=>deleteUser(u)} className="text-red-600 text-[13px] font-bold">Delete</button>
          </div></td>
      </tr>)}</tbody></table>
    </div>}
    <p className="text-xs text-[#5B6472] dark:text-slate-400 mt-2">Tap a row to view that user's detail. Toggle to activate / deactivate, Edit to update, Delete to remove the account.</p>

    {adding && <>
      <div className="fixed inset-0 bg-black/40 z-40" onClick={()=>setAdding(false)}/>
      <div className="fixed z-50 inset-x-4 bottom-4 md:inset-x-auto md:right-6 md:top-6 md:bottom-auto md:w-[420px] bg-white dark:bg-[#151522] rounded-2xl shadow-2xl p-5 overflow-y-auto max-h-[90vh]">
        <div className="flex justify-between items-start"><h2 className="text-lg font-extrabold">Add user</h2>
          <button onClick={()=>setAdding(false)} className="text-[#5B6472] text-xl leading-none">×</button></div>
        <UserForm initial={{name:'',username:'',email:'',password:'',is_admin:false,passwordRequired:true}}
          submitLabel="Create user" onSubmit={createUser} onCancel={()=>setAdding(false)} busy={busy} error={formError}/>
      </div>
    </>}

    {sel && <>
      <div className="fixed inset-0 bg-black/40 z-40" onClick={()=>setSel(null)}/>
      <div className="fixed z-50 inset-x-4 bottom-4 md:inset-x-auto md:right-6 md:top-6 md:bottom-6 md:w-[420px] bg-white dark:bg-[#151522] rounded-2xl shadow-2xl p-5 overflow-y-auto">
        <div className="flex justify-between items-start"><div><h2 className="text-lg font-extrabold">{txt(sel.name)}</h2><p className="text-sm text-[#5B6472] dark:text-slate-400">{txt(sel.email)}</p></div><button onClick={()=>setSel(null)} className="text-[#5B6472] text-xl leading-none">×</button></div>
        {editing
          ? <UserForm initial={{name:sel.name||'',username:sel.username||'',email:sel.email||'',password:'',is_admin:!!sel.is_admin}}
              submitLabel="Save changes" onSubmit={updateUser} onCancel={()=>setEditing(false)} busy={busy} error={formError}/>
          : detail ? <div className="mt-4 space-y-3 text-sm">
            <p><b>Goal:</b> {txt(detail.profile?.goal ?? sel.goal)} · {txt(detail.profile?.level ?? sel.level)}</p>
            <p><b>Current roadmap:</b> {typeof detail.current_roadmap==='string' ? detail.current_roadmap : roadmapTitle(detail.current_roadmap?.title ? detail.current_roadmap : sel.current_roadmap)}</p>
            <p><b>Progress:</b> {pct(detail.progress?.percent ?? sel.progress_percent)}%</p>
            <p><b>Status:</b> {sel.is_active?'Active':'Deactivated'}{sel.is_admin?' · Admin':''}</p>
            <p><b>Tasks:</b> {detailTasks.length ? detailTasks.join(', ') : 'No task detail from the backend yet.'}</p>
            <div className="flex gap-2 pt-2">
              <button onClick={()=>{setEditing(true); setFormError('');}} className="flex-1 bg-[#7C3AED] text-white font-bold py-3 rounded-full text-sm">Edit user</button>
              <button onClick={()=>deleteUser(sel)} className="flex-1 bg-red-50 dark:bg-red-500/10 text-red-600 font-bold py-3 rounded-full text-sm">Delete user</button>
            </div>
          </div> : <p className="text-sm text-[#5B6472] mt-4">Loading user detail…</p>}
      </div>
    </>}
  </div>
}
