import { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { clearAuth, getUser } from '../../api';
import { useTheme } from '../../theme';
export default function AdminSettings(){
  const {theme,setTheme}=useTheme(); const user=getUser(); const nav=useNavigate();
  const [pw,setPw]=useState({current:'',next:'',confirm:''}); const [msg,setMsg]=useState('');
  const changePw=(e)=>{ e.preventDefault();
    if(pw.next!==pw.confirm){ setMsg('New passwords do not match.'); return }
    // LOCAL-ONLY for v1: no change-password endpoint is in the admin API contract.
    setMsg('Local-only form (v1): no change-password endpoint is in the API contract, so this password was not changed on the server.'); setPw({current:'',next:'',confirm:''}) };
  return <div className="w-full max-w-[780px] mx-auto px-4 md:px-6 py-5 md:py-6">
    <p className="text-[11.5px] font-extrabold tracking-[.12em] text-[#7C3AED] dark:text-[#8B5CF6]">ADMIN · PREFERENCES</p>
    <h1 className="text-[26px] font-extrabold mt-1">Admin Settings</h1>
    <div className="bg-white dark:bg-[#151522] border border-[#DDD6FE] dark:border-[#262640] rounded-2xl p-5 mt-4 shadow-sm">
      <h2 className="text-xs font-extrabold tracking-wider text-[#7C3AED] dark:text-[#8B5CF6]">CHANGE PASSWORD</h2>
      <p className="text-xs text-[#5B6472] dark:text-slate-400 mt-1">Signed in as <b className="text-[#1E1B4B] dark:text-slate-100">{user?.email||'admin'}</b>. This form is local-only for v1 (see note below).</p>
      <form onSubmit={changePw} className="mt-3 space-y-3">
        <input type="password" value={pw.current} onChange={e=>setPw({...pw,current:e.target.value})} placeholder="Current password" required className="w-full border border-[#DDD6FE] dark:border-[#262640] bg-white dark:bg-[#0A0A14] rounded-xl px-4 py-3 text-sm"/>
        <input type="password" value={pw.next} onChange={e=>setPw({...pw,next:e.target.value})} placeholder="New password" required minLength={8} className="w-full border border-[#DDD6FE] dark:border-[#262640] bg-white dark:bg-[#0A0A14] rounded-xl px-4 py-3 text-sm"/>
        <input type="password" value={pw.confirm} onChange={e=>setPw({...pw,confirm:e.target.value})} placeholder="Confirm new password" required className="w-full border border-[#DDD6FE] dark:border-[#262640] bg-white dark:bg-[#0A0A14] rounded-xl px-4 py-3 text-sm"/>
        <button className="bg-[#7C3AED] text-white font-bold px-6 py-3 rounded-full text-sm">Change password</button>
      </form>
      {msg && <p className="text-amber-600 text-sm font-semibold mt-3">{msg}</p>}
    </div>
    <div className="bg-white dark:bg-[#151522] border border-[#DDD6FE] dark:border-[#262640] rounded-2xl p-5 mt-4 shadow-sm">
      <h2 className="text-xs font-extrabold tracking-wider text-[#7C3AED] dark:text-[#8B5CF6]">APPEARANCE</h2>
      <div className="flex items-center gap-3 py-2"><div className="flex-1"><p className="text-sm font-semibold">Theme</p><p className="text-xs text-[#5B6472] dark:text-slate-400">Same theme as the user app</p></div>
        <div className="flex rounded-full bg-[#EDE9FE] dark:bg-white/10 p-1">{['light','dark'].map(m=><button key={m} onClick={()=>setTheme(m)} className={"px-3.5 py-1.5 rounded-full text-[13px] font-bold capitalize "+(theme===m?'bg-[#7C3AED] text-white':'text-[#5B6472] dark:text-slate-300')}>{m}</button>)}</div></div>
    </div>
    <div className="flex gap-3 mt-4">
      <Link to="/" className="flex-1 text-center bg-white dark:bg-[#151522] border border-[#DDD6FE] dark:border-[#262640] font-bold py-3 rounded-full text-sm">← Back to user app</Link>
      <button onClick={()=>{ clearAuth(); nav('/admin/login') }} className="flex-1 bg-[#7C3AED] text-white font-bold py-3 rounded-full text-sm">Log out of admin</button>
    </div>
  </div>
}
