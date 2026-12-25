import { useEffect, useState } from 'react';
import api, { getUser } from '../../api';
import { useTheme } from '../../theme';
import { AdminPage, AdminHeader, StatusPill, adminCard, adminInput, adminLabel, btnPrimary } from '../../components/AdminUI';
import { useSavedPopup } from '../../components/SavedPopup';
import PasswordInput from '../../components/PasswordInput';

// One consistent pattern for every settings card:
// header (title + one-line description) -> settings -> footer
// (current-state summary on the left, the card's Save button bottom-right).
function Field({ label, children }) { return <div><label className={adminLabel}>{label}</label>{children}</div> }
function Toggle({ on, onChange, label }) { return <button type="button" role="switch" aria-checked={on} aria-label={label || "Toggle setting"} onClick={() => onChange(!on)} className={"w-12 h-7 rounded-full p-1 shrink-0 transition " + (on ? 'bg-[#7C3AED]' : 'bg-[#DDD6FE] dark:bg-white/20')}><span className={"block w-5 h-5 rounded-full bg-white shadow transition " + (on ? 'ml-5' : 'ml-0')} /></button> }
function Row({ title, sub, children }) {
  return <div className="flex items-center gap-3 py-3 border-b border-[#EDE9FE] dark:border-white/5 last:border-0">
    <div className="flex-1 min-w-0"><p className="text-sm font-semibold">{title}</p>{sub && <p className="text-xs text-[#5B6472] dark:text-slate-400 mt-0.5 break-words">{sub}</p>}</div>
    {children}
  </div>
}
function Card({ title, desc, summary, action, children, asForm, onSubmit }) {
  const inner = <>
    <h2 className="text-xs font-extrabold tracking-wider text-[#7C3AED] dark:text-[#8B5CF6]">{title}</h2>
    <p className="text-xs text-[#5B6472] dark:text-slate-400 mt-1 leading-relaxed">{desc}</p>
    <div className="flex-1 mt-2">{children}</div>
    <div className="mt-4 pt-4 border-t border-[#EDE9FE] dark:border-white/5 flex items-center gap-3">
      <p className="flex-1 min-w-0 text-xs font-semibold text-[#5B21B6] dark:text-slate-300 leading-relaxed">{summary}</p>
      {action}
    </div>
  </>;
  const cls = adminCard + " p-5 h-full flex flex-col";
  return asForm
    ? <form onSubmit={onSubmit} className={cls}>{inner}</form>
    : <section className={cls}>{inner}</section>;
}
const saveBtn = <button type="submit" className={btnPrimary + " shrink-0"}>Save</button>;
const onOff = v => v ? 'On' : 'Off';
const pageName = p => ({ '/admin': 'Dashboard', '/admin/users': 'Users', '/admin/roadmaps': 'Library', '/admin/providers': 'Providers', '/admin/reports': 'Reports', '/admin/settings': 'Settings' })[p] || 'Dashboard';

export default function AdminSettings() {
  const { theme, setTheme } = useTheme(); const user = getUser();
  const [pw, setPw] = useState({ current: '', next: '', confirm: '' }); const [msg, setMsg] = useState('');
  const [integ, setInteg] = useState(null); const [imsg, setImsg] = useState(''); const [integErr, setIntegErr] = useState(false);
  const [site, setSite] = useState(null); const [smsg, setSmsg] = useState(''); const [amsg, setAmsg] = useState('');
  const [savedNode, showSaved] = useSavedPopup();
  useEffect(() => {
    api.adminIntegrations().then(setInteg).catch(() => setIntegErr(true));
    api.adminSiteSettings().then(setSite).catch(() => {})
  }, []);
  const setS = (k, v) => setSite(x => ({ ...x, [k]: v }));
  const setI = (k, v) => setInteg(x => ({ ...x, [k]: v }));
  const validateSite = () => {
    if (!site) return '';
    const ranges = { min_password_length: [4, 32], login_max_tries: [1, 10],
      login_lockout_minutes: [1, 1440], reset_code_minutes: [5, 120] };
    for (const [k, [lo, hi]] of Object.entries(ranges)) {
      const v = Number(site[k]);
      if (!Number.isInteger(v) || v < lo || v > hi)
        return `${k.replaceAll('_', ' ')} must be between ${lo} and ${hi}.`;
    }
    if (site.support_email && !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(site.support_email))
      return 'Support email must be a valid email address.';
    if (!String(site.site_name || '').trim()) return 'Site name must not be empty.';
    return '';
  };
  const saveSite = async (e) => {
    e?.preventDefault(); setSmsg('');
    const bad = validateSite(); if (bad) { setSmsg(bad); return }
    try { const d = await api.adminSaveSiteSettings(site); setSite(d); setSmsg('Saved — the website and admin panel use these settings now.'); showSaved() }
    catch (e2) { setSmsg(e2.message || 'Save failed') }
  };
  const saveInteg = async (e) => {
    e?.preventDefault(); setImsg('');
    try { const d = await api.adminSaveIntegrations(integ); setInteg({ ...d, smtp_password: '', tavily_api_key: '', brevo_api_key: '' }); setImsg('Saved. Email reset, Google sign-in and live search use these settings now.'); showSaved() }
    catch (e2) { setImsg(e2.message || 'Save failed') }
  };
  const changePw = async (e) => {
    e.preventDefault();
    if (pw.next !== pw.confirm) { setMsg('New passwords do not match.'); return }
    try { await api.adminChangePassword(pw.current, pw.next); setMsg('Password changed on the server.'); setPw({ current: '', next: '', confirm: '' }) }
    catch (e2) { setMsg(e2.message || 'Change failed') }
  };
  const saveAll = async () => {
    setAmsg('');
    const bad = validateSite(); if (bad) { setAmsg(bad); return }
    try {
      if (site) { const d = await api.adminSaveSiteSettings(site); setSite(d) }
      if (integ) { const d = await api.adminSaveIntegrations(integ); setInteg({ ...d, smtp_password: '', tavily_api_key: '', brevo_api_key: '' }) }
      setAmsg('All settings saved — the website and admin panel use them now.'); showSaved()
    } catch (e2) { setAmsg(e2.message || 'Save failed') }
  };

  return <AdminPage>{savedNode}
    <AdminHeader eyebrow="ADMIN · SETTINGS" title="Admin Settings" subtitle="Every system setting is handled from here — security, email, Google sign-in, live search and appearance.">
      <span className="flex items-center gap-2">
        <StatusPill tone={integ?.tavily_key_set ? 'ok' : 'warn'}>Live search {integ?.tavily_key_set ? 'on' : 'off'}</StatusPill>
        <button type="button" onClick={saveAll} className={btnPrimary}>Save all settings</button>
      </span>
    </AdminHeader>
    {amsg && <p className="text-emerald-600 text-sm font-semibold mt-3">{amsg}</p>}
    {smsg && <p className="text-emerald-600 text-sm font-semibold mt-3">{smsg}</p>}
    {integErr && <p className="text-xs text-amber-600 font-semibold mt-3">Backend not reachable — integration settings could not be loaded.</p>}

    <div className="grid md:grid-cols-2 gap-4 md:gap-6 mt-4 md:mt-6 items-stretch">
      <Card asForm onSubmit={changePw} title="SECURITY · CHANGE PASSWORD"
        desc="Change the password for this admin account."
        summary={<>Signed in as {user?.email || 'admin'} · login locks after {site?.login_max_tries || 4} wrong tries for {site?.login_lockout_minutes || 60} minutes.</>}
        action={<button type="submit" className={btnPrimary + " shrink-0"}>Change password</button>}>
        <div className="space-y-3 mt-2">
          <Field label="Current password"><PasswordInput autoComplete="current-password" value={pw.current} onChange={e => setPw({ ...pw, current: e.target.value })} placeholder="Current password" required className={adminInput} /></Field>
          <div className="grid sm:grid-cols-2 gap-3">
            <Field label="New password"><PasswordInput autoComplete="new-password" value={pw.next} onChange={e => setPw({ ...pw, next: e.target.value })} placeholder="New password" required minLength={8} className={adminInput} /></Field>
            <Field label="Confirm new password"><PasswordInput autoComplete="new-password" value={pw.confirm} onChange={e => setPw({ ...pw, confirm: e.target.value })} placeholder="Confirm new password" required className={adminInput} /></Field>
          </div>
        </div>
        {msg && <p className="text-amber-600 text-sm font-semibold mt-3">{msg}</p>}
      </Card>

      <Card title="APPEARANCE & ACCOUNT"
        desc="Panel theme and the signed-in admin account."
        summary={<>Theme: {theme} · same lavender/violet theme as the user website.</>}
        action={<button type="button" onClick={() => { setTheme(theme); setAmsg('Appearance saved.'); showSaved() }} className={btnPrimary + " shrink-0"}>Save</button>}>
        <Row title="Theme" sub="Same theme as the user app">
          <div className="flex rounded-full bg-[#EDE9FE] dark:bg-white/10 p-1 shrink-0">{['light', 'dark'].map(m => <button key={m} type="button" onClick={() => setTheme(m)} className={"px-3.5 py-1.5 rounded-full text-[13px] font-bold capitalize " + (theme === m ? 'bg-[#7C3AED] text-white' : 'text-[#5B6472] dark:text-slate-300')}>{m}</button>)}</div>
        </Row>
        <Row title={user?.name || user?.username || 'Admin'} sub={`${user?.email || 'Administrator'} · Admin account`}>
          <span className="w-10 h-10 rounded-full bg-[#7C3AED] text-white flex items-center justify-center font-extrabold shrink-0">{String(user?.name || user?.username || 'A')[0].toUpperCase()}</span>
        </Row>
        <Row title="Page after admin login" sub="Set in the Admin Panel box below">
          <span className="text-sm font-extrabold shrink-0">{pageName(site?.admin_default_page)}</span>
        </Row>
      </Card>
    </div>

    {site && <form onSubmit={saveSite}>
      <div className="grid md:grid-cols-2 gap-4 md:gap-6 mt-4 md:mt-6 items-stretch">
        <Card title="WEBSITE (USER SIDE)" desc="Site identity and which sign-in options users see."
          summary={<>“{site.site_name || 'Hunar'}” · registration {site.registration_open ? 'open' : 'closed'} · Google {onOff(site.google_signin_enabled).toLowerCase()} · forgot password {onOff(site.forgot_password_enabled).toLowerCase()}.</>}
          action={saveBtn}>
          <div className="grid sm:grid-cols-2 gap-3 mt-2">
            <Field label="Site name"><input value={site.site_name || ''} onChange={e => setS('site_name', e.target.value)} className={adminInput} /></Field>
            <Field label="Support email (blank = current)"><input value={site.support_email || ''} onChange={e => setS('support_email', e.target.value)} placeholder="support@example.com" className={adminInput} /></Field>
          </div>
          <div className="mt-3"><Field label="Announcement banner (blank = hidden)"><input value={site.announcement_text || ''} onChange={e => setS('announcement_text', e.target.value)} placeholder="Shown at the top of the user website" className={adminInput} /></Field></div>
          <Row title="Registration open" sub="New users can create an account"><Toggle on={!!site.registration_open} onChange={v => setS('registration_open', v)} /></Row>
          <Row title="Google sign-in" sub="Show and allow the Google button"><Toggle on={!!site.google_signin_enabled} onChange={v => setS('google_signin_enabled', v)} /></Row>
          <Row title="Forgot password" sub="Email reset codes for users"><Toggle on={!!site.forgot_password_enabled} onChange={v => setS('forgot_password_enabled', v)} /></Row>
        </Card>

        <Card title="NOTIFICATIONS & SEARCH" desc="Pending-task reminders and real topic links in roadmaps."
          summary={<>Reminders {onOff(site.reminders_enabled).toLowerCase()} · live search {onOff(site.live_search_enabled).toLowerCase()} · Tavily key {integ?.tavily_key_set ? 'saved' : 'not saved'}.</>}
          action={saveBtn}>
          <Row title="Pending-task reminders" sub="Reminder bar/popup on the user website"><Toggle on={!!site.reminders_enabled} onChange={v => setS('reminders_enabled', v)} /></Row>
          <Row title="Live search (Tavily)" sub="Real topic links in new roadmaps"><Toggle on={!!site.live_search_enabled} onChange={v => setS('live_search_enabled', v)} /></Row>
          <Row title="Reminder audience" sub="Who sees the reminder"><span className="text-sm font-semibold text-right shrink-0">Logged-in, task pending</span></Row>
          <Row title="If search is off or fails" sub="Roadmaps still generate"><span className="text-sm font-semibold text-right shrink-0">Prepared link pools</span></Row>
          <Row title="Tavily key" sub="Saved in the Live Search box below">
            <StatusPill tone={integ?.tavily_key_set ? 'ok' : 'warn'}>{integ?.tavily_key_set ? 'Saved' : 'Not saved'}</StatusPill>
          </Row>
        </Card>

        <Card title="NEW USER DEFAULTS" desc="Starting values for new accounts — users can change their own later."
          summary={<>{site.default_theme} theme · {site.default_font_size} font · {site.default_language} · {site.default_duration} · {site.default_time_per_day} / day.</>}
          action={saveBtn}>
          <div className="grid sm:grid-cols-2 gap-3 mt-2">
            <Field label="Default theme"><select value={site.default_theme} onChange={e => setS('default_theme', e.target.value)} className={adminInput}><option value="light">Light</option><option value="dark">Dark</option></select></Field>
            <Field label="Default font size"><select value={site.default_font_size} onChange={e => setS('default_font_size', e.target.value)} className={adminInput}><option value="small">Small</option><option value="medium">Medium</option><option value="large">Large</option></select></Field>
            <Field label="Default language"><select value={site.default_language} onChange={e => setS('default_language', e.target.value)} className={adminInput}><option>English</option><option>Urdu</option><option>Roman Urdu</option></select></Field>
            <Field label="Default roadmap duration"><select value={site.default_duration} onChange={e => setS('default_duration', e.target.value)} className={adminInput}><option>1 month</option><option>2 months</option><option>3 months</option><option>6 months</option></select></Field>
            <Field label="Default study time / day"><select value={site.default_time_per_day} onChange={e => setS('default_time_per_day', e.target.value)} className={adminInput}><option>30 minutes</option><option>1 hour</option><option>2 hours</option><option>3 hours</option><option>4 hours</option></select></Field>
          </div>
        </Card>

        <Card title="SECURITY & SYSTEM" desc="Login protection rules for user and admin accounts."
          summary={<>Password {site.min_password_length}+ chars · lock after {site.login_max_tries} tries for {site.login_lockout_minutes} min · reset code {site.reset_code_minutes} min.</>}
          action={saveBtn}>
          <div className="grid sm:grid-cols-2 gap-3 mt-2">
            <Field label="Minimum password length"><input type="number" min="4" max="32" value={site.min_password_length} onChange={e => setS('min_password_length', Number(e.target.value))} className={adminInput} /></Field>
            <Field label="Login tries before lock"><input type="number" min="1" max="10" value={site.login_max_tries} onChange={e => setS('login_max_tries', Number(e.target.value))} className={adminInput} /></Field>
            <Field label="Login lock (minutes)"><input type="number" min="1" max="1440" value={site.login_lockout_minutes} onChange={e => setS('login_lockout_minutes', Number(e.target.value))} className={adminInput} /></Field>
            <Field label="Reset code valid (minutes)"><input type="number" min="5" max="120" value={site.reset_code_minutes} onChange={e => setS('reset_code_minutes', Number(e.target.value))} className={adminInput} /></Field>
          </div>
          <Row title="During a lock" sub="Even the correct password waits until the lock ends">
            <span className="text-sm font-semibold shrink-0">{site.login_lockout_minutes} min</span>
          </Row>
        </Card>

        <Card title="ADMIN PANEL" desc="How the admin panel opens for the signed-in admin."
          summary={<>After login opens {pageName(site.admin_default_page)} · theme {theme}.</>}
          action={saveBtn}>
          <div className="mt-2"><Field label="Page after admin login"><select value={site.admin_default_page} onChange={e => setS('admin_default_page', e.target.value)} className={adminInput}>
            <option value="/admin">Dashboard</option><option value="/admin/users">Users</option>
            <option value="/admin/roadmaps">Roadmaps</option><option value="/admin/providers">Providers</option>
            <option value="/admin/reports">Reports</option><option value="/admin/settings">Settings</option>
          </select></Field></div>
          <Row title="Admin account" sub={user?.email || 'Administrator'}><span className="text-sm font-semibold shrink-0">{user?.name || user?.username || 'Admin'}</span></Row>
          <Row title="Panel theme" sub="Same lavender/violet theme as the website"><span className="text-sm font-semibold capitalize shrink-0">{theme}</span></Row>
        </Card>

        <Card title="SYSTEM STATUS" desc="Current state of the main switches — change each one in its own box."
          summary={<>Registration {site.registration_open ? 'open' : 'closed'} · reminders {onOff(site.reminders_enabled).toLowerCase()} · live search {onOff(site.live_search_enabled).toLowerCase()}.</>}
          action={saveBtn}>
          {[
            ['Registration', site.registration_open ? 'Open' : 'Closed', site.registration_open],
            ['Google sign-in', site.google_signin_enabled ? (integ?.google_client_id ? 'On' : 'On — no Client ID') : 'Off', site.google_signin_enabled && !!integ?.google_client_id],
            ['Email reset', site.forgot_password_enabled ? ((integ?.brevo_key_set || integ?.smtp_password_set) ? 'On' : 'On — email not set') : 'Off', site.forgot_password_enabled && !!(integ?.brevo_key_set || integ?.smtp_password_set)],
            ['Live search', site.live_search_enabled ? (integ?.tavily_key_set ? 'On' : 'On — no key') : 'Off', site.live_search_enabled && !!integ?.tavily_key_set],
          ].map(([label, value, ok]) => (
            <Row key={label} title={label}>
              <StatusPill tone={ok ? 'ok' : 'warn'}>{value}</StatusPill>
            </Row>
          ))}
        </Card>
      </div>
    </form>}

    {integ && <div className="grid md:grid-cols-2 gap-4 md:gap-6 mt-4 md:mt-6 items-stretch">
      <Card asForm onSubmit={saveInteg} title="EMAIL + GOOGLE SIGN-IN"
        desc="Forgot-password codes are sent by Brevo (free, no domain needed — verify one sender email at brevo.com) or SMTP. Blank key/password keeps the saved one — secrets are never shown."
        summary={<>Email {(integ.brevo_key_set || integ.smtp_password_set) ? 'configured' : 'not set'} · Google {integ.google_client_id ? 'configured' : 'not set'}.</>}
        action={saveBtn}>
        <div className="grid sm:grid-cols-2 gap-3 mt-2">
          <Field label="SMTP host"><input value={integ.smtp_host || ''} onChange={e => setI('smtp_host', e.target.value)} placeholder="smtp.gmail.com" className={adminInput} /></Field>
          <Field label="SMTP port"><input value={integ.smtp_port || ''} onChange={e => setI('smtp_port', e.target.value)} placeholder="587" className={adminInput} /></Field>
          <Field label="Email address"><input value={integ.smtp_user || ''} onChange={e => setI('smtp_user', e.target.value)} placeholder="you@gmail.com" className={adminInput} /></Field>
          <Field label="From address (optional)"><input value={integ.smtp_from || ''} onChange={e => setI('smtp_from', e.target.value)} placeholder="From address" className={adminInput} /></Field>
          <Field label="Email app password"><PasswordInput autoComplete="new-password" value={integ.smtp_password || ''} onChange={e => setI('smtp_password', e.target.value)}
            placeholder={integ.smtp_password_set ? 'Saved — blank keeps it' : 'Email app password'} className={adminInput} /></Field>
          <Field label="Brevo API key"><PasswordInput autoComplete="new-password" value={integ.brevo_api_key || ''} onChange={e => setI('brevo_api_key', e.target.value)}
            placeholder={integ.brevo_key_set ? 'Saved — blank keeps it' : 'Brevo API key (xkeysib-...)'} className={adminInput} /></Field>
          <Field label="Brevo sender email"><input value={integ.brevo_sender_email || ''} onChange={e => setI('brevo_sender_email', e.target.value)} placeholder="Verified sender email" className={adminInput} /></Field>
          <Field label="Google Client ID"><input value={integ.google_client_id || ''} onChange={e => setI('google_client_id', e.target.value)} placeholder="Google OAuth Client ID" className={adminInput} /></Field>
        </div>
      </Card>

      <Card asForm onSubmit={saveInteg} title="LIVE SEARCH (TAVILY)"
        desc="Roadmap days get real, exact-topic links and videos from live web search. Free key at tavily.com; blank keeps the saved key."
        summary={<>Live search {site?.live_search_enabled ? (integ.tavily_key_set ? 'on' : 'on — no key yet') : 'off'} · fallback: prepared link pools.</>}
        action={saveBtn}>
        <div className="mt-2">
          <Field label="Tavily API key">
            <PasswordInput autoComplete="new-password" value={integ.tavily_api_key || ''} onChange={e => setI('tavily_api_key', e.target.value)}
              placeholder={integ.tavily_key_set ? 'Saved — blank keeps it' : 'Tavily API Key (tvly-...)'} className={adminInput} />
          </Field>
        </div>
        <Row title="Live search switch" sub="Set in Notifications & Search above">
          <StatusPill tone={site?.live_search_enabled ? 'ok' : 'warn'}>{onOff(site?.live_search_enabled)}</StatusPill>
        </Row>
        <Row title="Key status" sub="Saved keys are never shown">
          <StatusPill tone={integ.tavily_key_set ? 'ok' : 'warn'}>{integ.tavily_key_set ? 'Saved' : 'Not saved'}</StatusPill>
        </Row>
        <Row title="If search fails" sub="Roadmaps still generate">
          <span className="text-sm font-semibold shrink-0">Prepared link pools</span>
        </Row>
      </Card>
    </div>}
    {imsg && <p className="text-emerald-600 text-sm font-semibold mt-3">{imsg}</p>}
  </AdminPage>
}
