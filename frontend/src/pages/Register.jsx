import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import api, { saveAuth } from '../api';
import AuthLayout, { Field, PasswordField, fieldInputCls, labelClsCompact, submitBtnClsCompact } from '../components/AuthLayout';
import I from '../components/icons';
import GoogleSignIn from '../components/GoogleSignIn';

export default function Register() {
  const nav = useNavigate(); const [name, setName] = useState(''); const [username, setUsername] = useState(''); const [email, setEmail] = useState(''); const [password, setPassword] = useState(''); const [confirm, setConfirm] = useState('');
  const [err, setErr] = useState(''); const [busy, setBusy] = useState(false);
  const [regOpen, setRegOpen] = useState(true);
  useEffect(()=>{ api.authConfig().then(c=>setRegOpen(!c.site || c.site.registration_open !== false)).catch(()=>{}) },[]);
  const submit = async (e) => {
    e.preventDefault(); setErr('');
    if (password !== confirm) { setErr('Passwords do not match.'); return; }
    setBusy(true);
    try { const d = await api.register(name, username, email, password); saveAuth(d.token, d.user); nav('/') }
    catch (e2) { setErr(e2.network ? 'Backend is not running yet — check your connection and try again.' : (e2.message || 'Registration failed')) }
    finally { setBusy(false) }
  };
  return <AuthLayout compact title="Join" titleGrad="Hunar" formTitle="Create your account" formSub="It takes less than a minute — and it's free." switchText="Already have an account?" switchLink="/login" switchLabel="Log in">
    {!regOpen && <p className="text-sm font-semibold text-[#5B21B6] bg-[#EDE9FE] rounded-xl px-3.5 py-3 mb-3">Registration is currently closed by the admin. Please log in if you already have an account.</p>}
    <form onSubmit={submit}>
      <label className={labelClsCompact}>Your name</label>
      <Field compact icon={I.user({ width: 18, height: 18 })}>
        <input value={name} onChange={e => setName(e.target.value)} required placeholder="Enter your name" className={fieldInputCls} />
      </Field>
      <label className={labelClsCompact}>Username</label>
      <Field compact icon={I.user({ width: 18, height: 18 })}>
        <input value={username} onChange={e => setUsername(e.target.value)} required placeholder="Enter your username" className={fieldInputCls} />
      </Field>
      <label className={labelClsCompact}>Email address</label>
      <Field compact icon={I.mail({ width: 18, height: 18 })}>
        <input value={email} onChange={e => setEmail(e.target.value)} type="email" required placeholder="Enter your email address" className={fieldInputCls} />
      </Field>
      <label className={labelClsCompact}>Password</label>
      <PasswordField compact value={password} onChange={e => setPassword(e.target.value)} placeholder="Enter your password" required />
      <label className={labelClsCompact}>Confirm password</label>
      <PasswordField compact value={confirm} onChange={e => setConfirm(e.target.value)} placeholder="Repeat your password" required />
      {err && <p className="text-red-600 text-sm font-semibold mt-3">{err}</p>}
      <button disabled={busy || !regOpen} className={submitBtnClsCompact} style={{ background: 'linear-gradient(135deg,#A78BFA,#7C3AED)' }}>{busy ? 'Creating…' : 'Create account'}</button>
    </form>
    <GoogleSignIn compact label="Sign up with Google" onError={setErr} />
  </AuthLayout>;
}
