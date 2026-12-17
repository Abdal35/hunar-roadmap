import { useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import api, { clearAuth, getUser } from '../../api';
import { useTheme } from '../../theme';
export default function AdminSettings(){
  const {theme,setTheme}=useTheme(); const user=getUser(); const nav=useNavigate();
  const [pw,setPw]=useState({current:'',next:'',confirm:''}); const [msg,setMsg]=useState('');
  const [integ,setInteg]=useState(null); const [imsg,setImsg]=useState('');
  useEffect(()=>{ api.adminIntegrations().then(setInteg).catch(()=>{}) },[]);
  const saveInteg=async(e)=>{ e.preventDefault(); setImsg('');
    try{ const d=await api.adminSaveIntegrations(integ); setInteg({...d,smtp_password:'',tavily_api_key:''});
      setImsg('Saved. Email reset, Google sign-in and live search use these settings now.'); }
    catch(e2){ setImsg(e2.message||'Save failed') } };
  const changePw=async(e)=>{ e.preventDefault();
    if(pw.next!==pw.confirm){ setMsg('New passwords do not match.'); return }
    try{ await api.adminChangePassword(pw.current,pw.next);
      setMsg('Password changed on the server.'); setPw({current:'',next:'',confirm:''}); }
    catch(e2){ setMsg(e2.message||'Change failed') } };
  return <div className="w-full max-w-[780px] mx-auto px-4 md:px-6 py-5 md:py-6">
    <p className="text-[11.5px] font-extrabold tracking-[.12em] text-[#7C3AED] dark:text-[#8B5CF6]">ADMIN · PREFERENCES</p>
    <h1 className="text-[26px] font-extrabold mt-1">Admin Settings</h1>
    <div className="bg-white dark:bg-[#151522] border border-[#DDD6FE] dark:border-[#262640] rounded-2xl p-5 mt-4 shadow-sm">
      <h2 className="text-xs font-extrabold tracking-wider text-[#7C3AED] dark:text-[#8B5CF6]">CHANGE PASSWORD</h2>
      <p className="text-xs text-[#5B6472] dark:text-slate-400 mt-1">Signed in as <b className="text-[#1E1B4B] dark:text-slate-100">{user?.email||'admin'}</b>.</p>
      <form onSubmit={changePw} className="mt-3 space-y-3">
        <input type="password" value={pw.current} onChange={e=>setPw({...pw,current:e.target.value})} placeholder="Current password" required className="w-full border border-[#DDD6FE] dark:border-[#262640] bg-white dark:bg-[#0A0A14] rounded-xl px-4 py-3 text-sm"/>
        <input type="password" value={pw.next} onChange={e=>setPw({...pw,next:e.target.value})} placeholder="New password" required minLength={8} className="w-full border border-[#DDD6FE] dark:border-[#262640] bg-white dark:bg-[#0A0A14] rounded-xl px-4 py-3 text-sm"/>
        <input type="password" value={pw.confirm} onChange={e=>setPw({...pw,confirm:e.target.value})} placeholder="Confirm new password" required className="w-full border border-[#DDD6FE] dark:border-[#262640] bg-white dark:bg-[#0A0A14] rounded-xl px-4 py-3 text-sm"/>
        <button className="bg-[#7C3AED] text-white font-bold px-6 py-3 rounded-full text-sm">Change password</button>
      </form>
      {msg && <p className="text-amber-600 text-sm font-semibold mt-3">{msg}</p>}
    </div>
    {integ && <div className="bg-white dark:bg-[#151522] border border-[#DDD6FE] dark:border-[#262640] rounded-2xl p-5 mt-4 shadow-sm">
      <h2 className="text-xs font-extrabold tracking-wider text-[#7C3AED] dark:text-[#8B5CF6]">EMAIL (FORGOT PASSWORD) + GOOGLE SIGN-IN</h2>
      <p className="text-xs text-[#5B6472] dark:text-slate-400 mt-1">Forgot-password codes are sent from this email account (for Gmail use an App Password). Google sign-in needs a Google OAuth Client ID. Leave the password blank to keep the saved one.</p>
      <form onSubmit={saveInteg} className="mt-3 space-y-3">
        {[['smtp_host','SMTP host (e.g. smtp.gmail.com)'],['smtp_port','SMTP port (587)'],['smtp_user','Email address'],['smtp_from','From address (optional)'],['google_client_id','Google Client ID']].map(([k,ph])=>(
          <input key={k} value={integ[k]||''} onChange={e=>setInteg({...integ,[k]:e.target.value})} placeholder={ph} className="w-full border border-[#DDD6FE] dark:border-[#262640] bg-white dark:bg-[#0A0A14] rounded-xl px-4 py-3 text-sm"/>))}
        <input type="password" value={integ.smtp_password||''} onChange={e=>setInteg({...integ,smtp_password:e.target.value})}
          placeholder={integ.smtp_password_set?'Email app password (saved — blank keeps it)':'Email app password'}
          className="w-full border border-[#DDD6FE] dark:border-[#262640] bg-white dark:bg-[#0A0A14] rounded-xl px-4 py-3 text-sm"/>
        <button className="bg-[#7C3AED] text-white font-bold px-6 py-3 rounded-full text-sm">Save settings</button>
      </form>
      {imsg && <p className="text-emerald-600 text-sm font-semibold mt-3">{imsg}</p>}
    </div>}
    {integ && <div className="bg-white dark:bg-[#151522] border border-[#DDD6FE] dark:border-[#262640] rounded-2xl p-5 mt-4 shadow-sm">
      <h2 className="text-xs font-extrabold tracking-wider text-[#7C3AED] dark:text-[#8B5CF6]">LIVE SEARCH (TAVILY)</h2>
      <p className="text-xs text-[#5B6472] dark:text-slate-400 mt-1">Roadmap days get real, exact-topic links and videos from live web search. Get a free key at tavily.com. Status: <b className="text-[#1E1B4B] dark:text-slate-100">{integ.tavily_key_set?'Configured':'Not configured'}</b>. Leave blank to keep the saved key.</p>
      <form onSubmit={saveInteg} className="mt-3 space-y-3">
        <input type="password" autoComplete="new-password" value={integ.tavily_api_key||''} onChange={e=>setInteg({...integ,tavily_api_key:e.target.value})}
          placeholder={integ.tavily_key_set?'Tavily API Key (saved — blank keeps it)':'Tavily API Key (tvly-...)'}
          className="w-full border border-[#DDD6FE] dark:border-[#262640] bg-white dark:bg-[#0A0A14] rounded-xl px-4 py-3 text-sm"/>
        <button className="bg-[#7C3AED] text-white font-bold px-6 py-3 rounded-full text-sm">Save Tavily key</button>
      </form>
      {imsg && <p className="text-emerald-600 text-sm font-semibold mt-3">{imsg}</p>}
    </div>}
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
