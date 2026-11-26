import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import api, { saveAuth } from '../api';
import AuthLayout, { Divider, Field, GoogleButton, PasswordField, fieldInputCls, labelCls, submitBtnCls } from '../components/AuthLayout';
import I from '../components/icons';

export default function Register() {
  const nav = useNavigate(); const [name, setName] = useState(''); const [username, setUsername] = useState(''); const [email, setEmail] = useState(''); const [password, setPassword] = useState(''); const [confirm, setConfirm] = useState('');
  const [err, setErr] = useState(''); const [busy, setBusy] = useState(false);
  const submit = async (e) => {
    e.preventDefault(); setErr('');
    if (password !== confirm) { setErr('Passwords do not match.'); return; }
    setBusy(true);
    try { const d = await api.register(name, username, email, password); saveAuth(d.token, d.user); nav('/profile/complete') }
    catch (e2) { setErr(e2.network ? 'Backend is not running yet — check your connection and try again.' : (e2.message || 'Registration failed')) }
    finally { setBusy(false) }
  };
  return <AuthLayout title="Join" titleGrad="Hunar" formTitle="Create your account" formSub="It takes less than a minute — and it's free." switchText="Already have an account?" switchLink="/login" switchLabel="Log in">
    <form onSubmit={submit}>
      <label className={labelCls}>Your name</label>
      <Field icon={I.user({ width: 18, height: 18 })}>
        <input value={name} onChange={e => setName(e.target.value)} required placeholder="Enter your name" className={fieldInputCls} />
      </Field>
      <label className={labelCls}>Username</label>
      <Field icon={I.user({ width: 18, height: 18 })}>
        <input value={username} onChange={e => setUsername(e.target.value)} required placeholder="Enter your username" className={fieldInputCls} />
      </Field>
      <label className={labelCls}>Email address</label>
      <Field icon={I.mail({ width: 18, height: 18 })}>
        <input value={email} onChange={e => setEmail(e.target.value)} type="email" required placeholder="Enter your email address" className={fieldInputCls} />
      </Field>
      <label className={labelCls}>Password</label>
      <PasswordField value={password} onChange={e => setPassword(e.target.value)} placeholder="Enter your password" required />
      <label className={labelCls}>Confirm password</label>
      <PasswordField value={confirm} onChange={e => setConfirm(e.target.value)} placeholder="Repeat your password" required />
      {err && <p className="text-red-600 text-sm font-semibold mt-3">{err}</p>}
      <button disabled={busy} className={submitBtnCls} style={{ background: 'linear-gradient(135deg,#A78BFA,#7C3AED)' }}>{busy ? 'Creating…' : 'Create account'}</button>
    </form>
    <Divider />
    <GoogleButton label="Sign up with Google" onClick={() => setErr('Google sign-in is not available yet.')} />
  </AuthLayout>;
}
