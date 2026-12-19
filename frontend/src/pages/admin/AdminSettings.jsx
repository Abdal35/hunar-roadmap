import { useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import api, { clearAuth, getUser } from '../../api';
import { useTheme } from '../../theme';
import { AdminPage, AdminHeader, StatusPill, adminCard, adminInput, adminLabel, btnPrimary, btnGhost } from '../../components/AdminUI';

function Field({label,children}){ return <div><label className={adminLabel}>{label}</label>{children}</div> }
function Toggle({on,onChange}){ return <button type="button" role="switch" aria-checked={on} onClick={()=>onChange(!on)} className={"w-12 h-7 rounded-full p-1 shrink-0 transition "+(on?'bg-[#7C3AED]':'bg-[#DDD6FE] dark:bg-white/20')}><span className={"block w-5 h-5 rounded-full bg-white shadow transition "+(on?'ml-5':'ml-0')}/></button> }
function SRow({title,sub,value,onToggle}){ return <div className="flex items-center gap-3 py-3 border-b border-[#EDE9FE] dark:border-white/5 last:border-0">
  <div className="flex-1 min-w-0"><p className="text-sm font-semibold">{title}</p><p className="text-xs text-[#5B6472] dark:text-slate-400 mt-0.5">{sub}</p></div>
  <Toggle on={!!value} onChange={onToggle}/></div> }
function Section({title,children}){ return <section className={adminCard+" p-5 h-full flex flex-col"}>
  <h2 className="text-xs font-extrabold tracking-wider text-[#7C3AED] dark:text-[#8B5CF6]">{title}</h2>
  <div className="flex-1">{children}</div>
  <button type="submit" className={btnPrimary+" mt-4 self-start"}>Save</button></section> }

export default function AdminSettings(){
  const {theme,setTheme}=useTheme(); const user=getUser(); const nav=useNavigate();
  const [pw,setPw]=useState({current:'',next:'',confirm:''}); const [msg,setMsg]=useState('');
  const [integ,setInteg]=useState(null); const [imsg,setImsg]=useState(''); const [integErr,setIntegErr]=useState(false);
  const [site,setSite]=useState(null); const [smsg,setSmsg]=useState('');
  useEffect(()=>{ api.adminIntegrations().then(setInteg).catch(()=>setIntegErr(true));
    api.adminSiteSettings().then(setSite).catch(()=>{}) },[]);
  const setS=(k,v)=>setSite(x=>({...x,[k]:v}));
  const saveSite=async(e)=>{ e?.preventDefault(); setSmsg('');
    try{ const d=await api.adminSaveSiteSettings(site); setSite(d);
      setSmsg('Saved — the website and admin panel use these settings now.'); }
    catch(e2){ setSmsg(e2.message||'Save failed') } };
  const saveInteg=async(e)=>{ e?.preventDefault(); setImsg('');
    try{ const d=await api.adminSaveIntegrations(integ); setInteg({...d,smtp_password:'',tavily_api_key:''});
      setImsg('Saved. Email reset, Google sign-in and live search use these settings now.'); }
    catch(e2){ setImsg(e2.message||'Save failed') } };
  const changePw=async(e)=>{ e.preventDefault();
    if(pw.next!==pw.confirm){ setMsg('New passwords do not match.'); return }
    try{ await api.adminChangePassword(pw.current,pw.next);
      setMsg('Password changed on the server.'); setPw({current:'',next:'',confirm:''}); }
    catch(e2){ setMsg(e2.message||'Change failed') } };
  const setI=(k,v)=>setInteg(x=>({...x,[k]:v}));
  const [amsg,setAmsg]=useState('');
  const saveAll=async()=>{ setAmsg('');
    try{ if(site){ const d=await api.adminSaveSiteSettings(site); setSite(d); }
      if(integ){ const d=await api.adminSaveIntegrations(integ); setInteg({...d,smtp_password:'',tavily_api_key:''}); }
      setAmsg('All settings saved — the website and admin panel use them now.'); }
    catch(e2){ setAmsg(e2.message||'Save failed') } };
  return <AdminPage>
    <AdminHeader eyebrow="ADMIN · SETTINGS" title="Admin Settings" subtitle="Every system setting is handled from here — security, email, Google sign-in, live search and appearance.">
      <span className="flex items-center gap-2">
        <StatusPill tone={integ?.tavily_key_set?'ok':'warn'}>Live search {integ?.tavily_key_set?'on':'off'}</StatusPill>
        <button type="button" onClick={saveAll} className={btnPrimary}>Save all settings</button>
      </span>
    </AdminHeader>
    {amsg && <p className="text-emerald-600 text-sm font-semibold mt-3">{amsg}</p>}
    {smsg && <p className="text-emerald-600 text-sm font-semibold mt-3">{smsg}</p>}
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
        <button type="button" onClick={()=>{ setTheme(theme); setAmsg('Appearance saved.'); }} className={btnPrimary+" mt-4 self-start"}>Save</button>
        <div className="flex gap-3 mt-auto pt-4">
          <Link to="/" className={btnGhost+" flex-1"}>← Back to user app</Link>
          <button onClick={()=>{ clearAuth(); nav('/admin/login') }} className={btnPrimary+" flex-1"}>Log out of admin</button>
        </div>
      </section>
    </div>

    {site && <form onSubmit={saveSite}>
      <div className="grid md:grid-cols-2 gap-4 md:gap-6 mt-4 md:mt-6 items-stretch">
        <Section title="WEBSITE (USER SIDE)">
          <div className="grid sm:grid-cols-2 gap-3 mt-4">
            <Field label="Site name"><input value={site.site_name||''} onChange={e=>setS('site_name',e.target.value)} className={adminInput}/></Field>
            <Field label="Support email (blank = current)"><input value={site.support_email||''} onChange={e=>setS('support_email',e.target.value)} placeholder="support@example.com" className={adminInput}/></Field>
          </div>
          <div className="mt-3"><Field label="Announcement banner (blank = hidden)"><input value={site.announcement_text||''} onChange={e=>setS('announcement_text',e.target.value)} placeholder="Shown at the top of the user website" className={adminInput}/></Field></div>
          <div className="mt-1">
            <SRow title="Registration open" sub="New users can create an account" value={site.registration_open} onToggle={v=>setS('registration_open',v)}/>
            <SRow title="Google sign-in" sub="Show and allow the Google button" value={site.google_signin_enabled} onToggle={v=>setS('google_signin_enabled',v)}/>
            <SRow title="Forgot password" sub="Email reset codes for users" value={site.forgot_password_enabled} onToggle={v=>setS('forgot_password_enabled',v)}/>
          </div>
        </Section>
        <Section title="NOTIFICATIONS & SEARCH">
          <div className="mt-1">
            <SRow title="Pending-task reminders" sub="Reminder bar/popup on the user website" value={site.reminders_enabled} onToggle={v=>setS('reminders_enabled',v)}/>
            <SRow title="Live search (Tavily)" sub="Real topic links in new roadmaps" value={site.live_search_enabled} onToggle={v=>setS('live_search_enabled',v)}/>
          </div>
          <div className="grid grid-cols-2 gap-3 mt-4">
            <div className="rounded-2xl bg-[#F5F3FF] dark:bg-white/5 border border-[#EDE9FE] dark:border-white/10 p-3.5">
              <p className="text-[11px] font-extrabold tracking-wide text-[#7C3AED] dark:text-[#8B5CF6]">REMINDERS</p>
              <p className="text-lg font-extrabold mt-1">{site.reminders_enabled?'On':'Off'}</p>
              <p className="text-xs text-[#5B6472] dark:text-slate-400 mt-0.5">{site.reminders_enabled?'Users see the pending-task reminder bar and popup.':'No reminder bar or popup is shown to users.'}</p>
            </div>
            <div className="rounded-2xl bg-[#F5F3FF] dark:bg-white/5 border border-[#EDE9FE] dark:border-white/10 p-3.5">
              <p className="text-[11px] font-extrabold tracking-wide text-[#7C3AED] dark:text-[#8B5CF6]">LIVE SEARCH</p>
              <p className="text-lg font-extrabold mt-1">{site.live_search_enabled?'On':'Off'}</p>
              <p className="text-xs text-[#5B6472] dark:text-slate-400 mt-0.5">{integ?.tavily_key_set?'Tavily key is saved — new roadmaps get real topic links.':'No Tavily key saved yet — add it in Live Search below.'}</p>
            </div>
          </div>
          <div className="mt-4 space-y-2.5 text-xs text-[#5B6472] dark:text-slate-400">
            <p className="flex gap-2"><span className="w-1.5 h-1.5 rounded-full bg-[#7C3AED] mt-1.5 shrink-0"/><span>Reminders only appear for a logged-in user with a pending task — never for guests or when all tasks are done.</span></p>
            <p className="flex gap-2"><span className="w-1.5 h-1.5 rounded-full bg-[#7C3AED] mt-1.5 shrink-0"/><span>Turning live search off keeps the Tavily key saved below — roadmaps then use the prepared link pools.</span></p>
          </div>
          <p className="mt-4 rounded-xl bg-[#EDE9FE] dark:bg-white/10 px-3.5 py-2.5 text-xs font-semibold text-[#5B21B6] dark:text-slate-200">Now: reminders {site.reminders_enabled?'on':'off'} · live search {site.live_search_enabled?'on':'off'} · Tavily key {integ?.tavily_key_set?'saved':'not saved'}</p>
        </Section>
        <Section title="NEW USER DEFAULTS">
          <div className="grid sm:grid-cols-2 gap-3 mt-4">
            <Field label="Default theme"><select value={site.default_theme} onChange={e=>setS('default_theme',e.target.value)} className={adminInput}><option value="light">Light</option><option value="dark">Dark</option></select></Field>
            <Field label="Default font size"><select value={site.default_font_size} onChange={e=>setS('default_font_size',e.target.value)} className={adminInput}><option value="small">Small</option><option value="medium">Medium</option><option value="large">Large</option></select></Field>
            <Field label="Default language"><select value={site.default_language} onChange={e=>setS('default_language',e.target.value)} className={adminInput}><option>English</option><option>Urdu</option><option>Roman Urdu</option></select></Field>
            <Field label="Default roadmap duration"><select value={site.default_duration} onChange={e=>setS('default_duration',e.target.value)} className={adminInput}><option>1 month</option><option>2 months</option><option>3 months</option><option>6 months</option></select></Field>
            <Field label="Default study time / day"><select value={site.default_time_per_day} onChange={e=>setS('default_time_per_day',e.target.value)} className={adminInput}><option>30 minutes</option><option>1 hour</option><option>2 hours</option><option>3 hours</option><option>4 hours</option></select></Field>
          </div>
          <p className="text-xs text-[#5B6472] dark:text-slate-400 mt-3">Theme/font apply until a user picks their own. Language, duration and study time pre-fill the Complete Profile form.</p>
        </Section>
        <Section title="SECURITY & SYSTEM">
          <div className="grid sm:grid-cols-2 gap-3 mt-4">
            <Field label="Minimum password length"><input type="number" min="4" max="32" value={site.min_password_length} onChange={e=>setS('min_password_length',Number(e.target.value))} className={adminInput}/></Field>
            <Field label="Login tries before lock"><input type="number" min="1" max="10" value={site.login_max_tries} onChange={e=>setS('login_max_tries',Number(e.target.value))} className={adminInput}/></Field>
            <Field label="Login lock (minutes)"><input type="number" min="1" max="1440" value={site.login_lockout_minutes} onChange={e=>setS('login_lockout_minutes',Number(e.target.value))} className={adminInput}/></Field>
            <Field label="Reset code valid (minutes)"><input type="number" min="5" max="120" value={site.reset_code_minutes} onChange={e=>setS('reset_code_minutes',Number(e.target.value))} className={adminInput}/></Field>
          </div>
          <div className="grid grid-cols-2 gap-3 mt-4">
            <div className="rounded-2xl bg-[#F5F3FF] dark:bg-white/5 border border-[#EDE9FE] dark:border-white/10 p-3.5">
              <p className="text-[11px] font-extrabold tracking-wide text-[#7C3AED] dark:text-[#8B5CF6]">LOGIN PROTECTION</p>
              <p className="text-lg font-extrabold mt-1">{site.login_max_tries} tries</p>
              <p className="text-xs text-[#5B6472] dark:text-slate-400 mt-0.5">Then login locks for {site.login_lockout_minutes} minutes — even the correct password waits.</p>
            </div>
            <div className="rounded-2xl bg-[#F5F3FF] dark:bg-white/5 border border-[#EDE9FE] dark:border-white/10 p-3.5">
              <p className="text-[11px] font-extrabold tracking-wide text-[#7C3AED] dark:text-[#8B5CF6]">PASSWORD RULE</p>
              <p className="text-lg font-extrabold mt-1">{site.min_password_length}+ characters</p>
              <p className="text-xs text-[#5B6472] dark:text-slate-400 mt-0.5">New and reset passwords must be at least this long.</p>
            </div>
          </div>
          <div className="mt-4 space-y-2.5 text-xs text-[#5B6472] dark:text-slate-400">
            <p className="flex gap-2"><span className="w-1.5 h-1.5 rounded-full bg-[#7C3AED] mt-1.5 shrink-0"/><span>Forgot-password codes stay valid for {site.reset_code_minutes} minutes, then a new code must be requested.</span></p>
            <p className="flex gap-2"><span className="w-1.5 h-1.5 rounded-full bg-[#7C3AED] mt-1.5 shrink-0"/><span>These rules protect both user and admin logins, and apply as soon as you save.</span></p>
          </div>
          <p className="mt-4 rounded-xl bg-[#EDE9FE] dark:bg-white/10 px-3.5 py-2.5 text-xs font-semibold text-[#5B21B6] dark:text-slate-200">Now: password {site.min_password_length}+ chars · lock after {site.login_max_tries} tries for {site.login_lockout_minutes} min · reset code {site.reset_code_minutes} min</p>
        </Section>
        <Section title="ADMIN PANEL">
          <div className="mt-4"><Field label="Page after admin login"><select value={site.admin_default_page} onChange={e=>setS('admin_default_page',e.target.value)} className={adminInput}>
            <option value="/admin">Dashboard</option><option value="/admin/users">Users</option>
            <option value="/admin/roadmaps">Roadmaps</option><option value="/admin/providers">Providers</option>
            <option value="/admin/reports">Reports</option><option value="/admin/settings">Settings</option>
          </select></Field></div>
          <p className="text-xs text-[#5B6472] dark:text-slate-400 mt-3">Admin appearance uses the theme control above — the same lavender/violet theme as the website.</p>
          <div className="grid grid-cols-2 gap-3 mt-4">
            <div className="rounded-2xl bg-[#F5F3FF] dark:bg-white/5 border border-[#EDE9FE] dark:border-white/10 p-3.5">
              <p className="text-[11px] font-extrabold tracking-wide text-[#7C3AED] dark:text-[#8B5CF6]">ADMIN ACCOUNT</p>
              <p className="text-lg font-extrabold mt-1 truncate">{user?.name||user?.username||'Admin'}</p>
              <p className="text-xs text-[#5B6472] dark:text-slate-400 mt-0.5 truncate">{user?.email||'Administrator'}</p>
            </div>
            <div className="rounded-2xl bg-[#F5F3FF] dark:bg-white/5 border border-[#EDE9FE] dark:border-white/10 p-3.5">
              <p className="text-[11px] font-extrabold tracking-wide text-[#7C3AED] dark:text-[#8B5CF6]">PANEL THEME</p>
              <p className="text-lg font-extrabold mt-1 capitalize">{theme}</p>
              <p className="text-xs text-[#5B6472] dark:text-slate-400 mt-0.5">Same lavender/violet theme as the user website.</p>
            </div>
          </div>
          <p className="mt-4 rounded-xl bg-[#EDE9FE] dark:bg-white/10 px-3.5 py-2.5 text-xs font-semibold text-[#5B21B6] dark:text-slate-200">Now: after login opens {({'/admin':'Dashboard','/admin/users':'Users','/admin/roadmaps':'Library','/admin/providers':'Providers','/admin/reports':'Reports','/admin/settings':'Settings'})[site.admin_default_page]||'Dashboard'} · theme {theme}</p>
        </Section>
        <Section title="SYSTEM STATUS">
          <div className="grid grid-cols-2 gap-3 mt-4">
            {[
              ['REGISTRATION', site.registration_open?'Open':'Closed', site.registration_open?'New users can create an account.':'New account creation is blocked.'],
              ['GOOGLE SIGN-IN', site.google_signin_enabled?(integ?.google_client_id?'On':'On — no Client ID'):'Off', integ?.google_client_id?'Google Client ID is saved below.':'Add the Google Client ID below to enable it.'],
              ['EMAIL RESET', site.forgot_password_enabled?(integ?.smtp_password_set?'On':'On — email not set'):'Off', integ?.smtp_password_set?'Email app password is saved below.':'Add email settings below to send codes.'],
              ['LIVE SEARCH', site.live_search_enabled?(integ?.tavily_key_set?'On':'On — no key'):'Off', integ?.tavily_key_set?'Tavily key is saved below.':'Add the Tavily key below for real links.'],
            ].map(([k,v,sub])=><div key={k} className="rounded-2xl bg-[#F5F3FF] dark:bg-white/5 border border-[#EDE9FE] dark:border-white/10 p-3.5">
              <p className="text-[11px] font-extrabold tracking-wide text-[#7C3AED] dark:text-[#8B5CF6]">{k}</p>
              <p className="text-lg font-extrabold mt-1">{v}</p>
              <p className="text-xs text-[#5B6472] dark:text-slate-400 mt-0.5">{sub}</p>
            </div>)}
          </div>
          <div className="mt-4 space-y-2.5 text-xs text-[#5B6472] dark:text-slate-400">
            <p className="flex gap-2"><span className="w-1.5 h-1.5 rounded-full bg-[#7C3AED] mt-1.5 shrink-0"/><span>Every switch here is real — change it in its own box above, then Save. This box shows the current state at a glance.</span></p>
            <p className="flex gap-2"><span className="w-1.5 h-1.5 rounded-full bg-[#7C3AED] mt-1.5 shrink-0"/><span>Saved keys and passwords are never shown — blank fields keep the saved secret.</span></p>
          </div>
          <p className="mt-4 rounded-xl bg-[#EDE9FE] dark:bg-white/10 px-3.5 py-2.5 text-xs font-semibold text-[#5B21B6] dark:text-slate-200">Now: registration {site.registration_open?'open':'closed'} · reminders {site.reminders_enabled?'on':'off'} · live search {site.live_search_enabled?'on':'off'} · site “{site.site_name||'Hunar'}”</p>
        </Section>
      </div>
    </form>}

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
        <button className={btnPrimary+" mt-4"}>Save</button>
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
        <button className={btnPrimary}>Save</button>
      </form>
      {imsg && <p className="text-emerald-600 text-sm font-semibold mt-3">{imsg}</p>}
    </section>}
  </AdminPage>
}
