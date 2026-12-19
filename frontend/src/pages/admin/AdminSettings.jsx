import { useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import api, { clearAuth, getUser } from '../../api';
import { useTheme } from '../../theme';
import { AdminPage, AdminHeader, StatusPill, adminCard, adminInput, adminLabel, btnPrimary, btnGhost } from '../../components/AdminUI';

function Field({label,children}){ return <div><label className={adminLabel}>{label}</label>{children}</div> }

export default function AdminSettings(){
  const {theme,setTheme}=useTheme(); const user=getUser(); const nav=useNavigate();
  const [pw,setPw]=useState({current:'',next:'',confirm:''}); const [msg,setMsg]=useState('');
  const [integ,setInteg]=useState(null); const [imsg,setImsg]=useState(''); const [integErr,setIntegErr]=useState(false);
  useEffect(()=>{ api.adminIntegrations().then(setInteg).catch(()=>setIntegErr(true)) },[]);
  const saveInteg=async(e)=>{ e.preventDefault(); setImsg('');
    try{ const d=await api.adminSaveIntegrations(integ); setInteg({...d,smtp_password:'',tavily_api_key:''});
      setImsg('Saved. Email reset, Google sign-in and live search use these settings now.'); }
    catch(e2){ setImsg(e2.message||'Save failed') } };
  const changePw=async(e)=>{ e.preventDefault();
    if(pw.next!==pw.confirm){ setMsg('New passwords do not match.'); return }
    try{ await api.adminChangePassword(pw.current,pw.next);
      setMsg('Password changed on the server.'); setPw({current:'',next:'',confirm:''}); }
    catch(e2){ setMsg(e2.message||'Change failed') } };
  const setI=(k,v)=>setInteg(x=>({...x,[k]:v}));
  return <AdminPage>
    <AdminHeader eyebrow="ADMIN · SETTINGS" title="Admin Settings" subtitle="Every system setting is handled from here — security, email, Google sign-in, live search and appearance.">
      <StatusPill tone={integ?.tavily_key_set?'ok':'warn'}>Live search {integ?.tavily_key_set?'on':'off'}</StatusPill>
    </AdminHeader>
    {integErr && <p className="text-xs text-amber-600 font-semibold mt-3">Backend not reachable — integration settings could not be loaded.</p>}

    <div className="grid md:grid-cols-2 gap-4 md:gap-6 mt-4 md:mt-6 items-stretch">
      <section className={adminCard+" p-5 h-full"}>
        <h2 className="text-xs font-extrabold tracking-wider text-[#7C3AED] dark:text-[#8B5CF6]">SECURITY · CHANGE PASSWORD</h2>
        <p className="text-xs text-[#5B6472] dark:text-slate-400 mt-1">Signed in as <b className="text-[#1E1B4B] dark:text-slate-100">{user?.email||'admin'}</b>.</p>
        <form onSubmit={changePw} className="mt-4 space-y-3">
          <Field label="Current password"><input type="password" autoComplete="current-password" value={pw.current} onChange={e=>setPw({...pw,current:e.target.value})} placeholder="Current password" required className={adminInput}/></Field>
          <div className="grid sm:grid-cols-2 gap-3">
            <Field label="New password"><input type="password" autoComplete="new-password" value={pw.next} onChange={e=>setPw({...pw,next:e.target.value})} placeholder="New password" required minLength={8} className={adminInput}/></Field>
            <Field label="Confirm new password"><input type="password" autoComplete="new-password" value={pw.confirm} onChange={e=>setPw({...pw,confirm:e.target.value})} placeholder="Confirm new password" required className={adminInput}/></Field>
          </div>
          <button className={btnPrimary}>Change password</button>
        </form>
        {msg && <p className="text-amber-600 text-sm font-semibold mt-3">{msg}</p>}
      </section>

      <section className={adminCard+" p-5 h-full flex flex-col"}>
        <h2 className="text-xs font-extrabold tracking-wider text-[#7C3AED] dark:text-[#8B5CF6]">APPEARANCE & ACCOUNT</h2>
        <div className="flex items-center gap-3 py-4 border-b border-[#EDE9FE] dark:border-white/5">
          <div className="flex-1"><p className="text-sm font-semibold">Theme</p><p className="text-xs text-[#5B6472] dark:text-slate-400">Same theme as the user app</p></div>
          <div className="flex rounded-full bg-[#EDE9FE] dark:bg-white/10 p-1">{['light','dark'].map(m=><button key={m} onClick={()=>setTheme(m)} className={"px-3.5 py-1.5 rounded-full text-[13px] font-bold capitalize "+(theme===m?'bg-[#7C3AED] text-white':'text-[#5B6472] dark:text-slate-300')}>{m}</button>)}</div>
        </div>
        <div className="flex items-center gap-3 py-4 border-b border-[#EDE9FE] dark:border-white/5">
          <span className="w-10 h-10 rounded-full bg-[#7C3AED] text-white flex items-center justify-center font-extrabold shrink-0">{String(user?.name||user?.username||'A')[0].toUpperCase()}</span>
          <div className="min-w-0"><p className="text-sm font-extrabold truncate">{user?.name||user?.username||'Admin'}</p>
          <p className="text-xs text-[#5B6472] dark:text-slate-400 truncate">{user?.email||'Administrator'} · Admin account</p></div>
        </div>
        <div className="flex gap-3 mt-auto pt-4">
          <Link to="/" className={btnGhost+" flex-1"}>← Back to user app</Link>
          <button onClick={()=>{ clearAuth(); nav('/admin/login') }} className={btnPrimary+" flex-1"}>Log out of admin</button>
        </div>
      </section>
    </div>

    {integ && <section className={adminCard+" p-5 mt-4 md:mt-6"}>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="text-xs font-extrabold tracking-wider text-[#7C3AED] dark:text-[#8B5CF6]">EMAIL (FORGOT PASSWORD) + GOOGLE SIGN-IN</h2>
        <span className="flex gap-1.5">
          <StatusPill tone={integ.smtp_password_set?'ok':'warn'}>Email {integ.smtp_password_set?'configured':'not set'}</StatusPill>
          <StatusPill tone={integ.google_client_id?'ok':'warn'}>Google {integ.google_client_id?'configured':'not set'}</StatusPill>
        </span>
      </div>
      <p className="text-xs text-[#5B6472] dark:text-slate-400 mt-1">Forgot-password codes are sent from this email account (for Gmail use an App Password). Google sign-in needs a Google OAuth Client ID. Leave the password blank to keep the saved one — saved secrets are never shown.</p>
      <form onSubmit={saveInteg} className="mt-4">
        <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-3">
          <Field label="SMTP host"><input value={integ.smtp_host||''} onChange={e=>setI('smtp_host',e.target.value)} placeholder="smtp.gmail.com" className={adminInput}/></Field>
          <Field label="SMTP port"><input value={integ.smtp_port||''} onChange={e=>setI('smtp_port',e.target.value)} placeholder="587" className={adminInput}/></Field>
          <Field label="Email address"><input value={integ.smtp_user||''} onChange={e=>setI('smtp_user',e.target.value)} placeholder="you@gmail.com" className={adminInput}/></Field>
          <Field label="From address (optional)"><input value={integ.smtp_from||''} onChange={e=>setI('smtp_from',e.target.value)} placeholder="From address" className={adminInput}/></Field>
          <Field label="Email app password"><input type="password" autoComplete="new-password" value={integ.smtp_password||''} onChange={e=>setI('smtp_password',e.target.value)}
            placeholder={integ.smtp_password_set?'Saved — blank keeps it':'Email app password'} className={adminInput}/></Field>
          <Field label="Google Client ID"><input value={integ.google_client_id||''} onChange={e=>setI('google_client_id',e.target.value)} placeholder="Google OAuth Client ID" className={adminInput}/></Field>
        </div>
        <button className={btnPrimary+" mt-4"}>Save settings</button>
      </form>
      {imsg && <p className="text-emerald-600 text-sm font-semibold mt-3">{imsg}</p>}
    </section>}

    {integ && <section className={adminCard+" p-5 mt-4 md:mt-6"}>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="text-xs font-extrabold tracking-wider text-[#7C3AED] dark:text-[#8B5CF6]">LIVE SEARCH (TAVILY)</h2>
        <StatusPill tone={integ.tavily_key_set?'ok':'warn'}>{integ.tavily_key_set?'Configured':'Not configured'}</StatusPill>
      </div>
      <p className="text-xs text-[#5B6472] dark:text-slate-400 mt-1">Roadmap days get real, exact-topic links and videos from live web search. Get a free key at tavily.com. Leave blank to keep the saved key.</p>
      <form onSubmit={saveInteg} className="mt-4 flex flex-col sm:flex-row gap-3">
        <input type="password" autoComplete="new-password" value={integ.tavily_api_key||''} onChange={e=>setI('tavily_api_key',e.target.value)}
          placeholder={integ.tavily_key_set?'Tavily API Key (saved — blank keeps it)':'Tavily API Key (tvly-...)'} className={adminInput+" flex-1"}/>
        <button className={btnPrimary}>Save Tavily key</button>
      </form>
      {imsg && <p className="text-emerald-600 text-sm font-semibold mt-3">{imsg}</p>}
    </section>}
  </AdminPage>
}
