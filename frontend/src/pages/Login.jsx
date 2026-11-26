import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import api, { saveAuth } from '../api';
import AuthLayout, { Divider, Field, GoogleButton, PasswordField, fieldInputCls, labelCls, submitBtnCls } from '../components/AuthLayout';
import I from '../components/icons';

export default function Login() {
  const nav = useNavigate(); const [username, setUsername] = useState(''); const [password, setPassword] = useState('');
  const [err, setErr] = useState(''); const [busy, setBusy] = useState(false);
  const submit = async (e) => {
    e.preventDefault(); setErr(''); setBusy(true);
    try { const d = await api.login(username, password); saveAuth(d.token, d.user); nav('/') }
    catch (e2) { setErr(e2.network ? 'Backend is not running yet — check your connection and try again.' : (e2.message || 'Login failed')) }
    finally { setBusy(false) }
  };
  return <AuthLayout title="Welcome" titleGrad="Back" formTitle="Log in" formSub="Enter your details to continue." switchText="Don't have an account?" switchLink="/register" switchLabel="Sign up">
    <form onSubmit={submit}>
      <label className={labelCls}>Email or username</label>
      <Field icon={I.user({ width: 18, height: 18 })}>
        <input value={username} onChange={e => setUsername(e.target.value)} required placeholder="Enter your email or username" className={fieldInputCls} />
      </Field>
      <label className={labelCls}>Password</label>
      <PasswordField value={password} onChange={e => setPassword(e.target.value)} placeholder="Enter your password" required />
      <div className="flex justify-between items-center mt-2.5 md:mt-[15px] text-[13px] md:text-sm"><label className="flex items-center gap-2 text-[#374151]"><input type="checkbox" defaultChecked className="accent-[#7C3AED]" /> Remember me</label><span className="text-[#7C3AED] font-semibold cursor-pointer">Forgot password?</span></div>
      {err && <p className="text-red-600 text-sm font-semibold mt-3">{err}</p>}
      <button disabled={busy} className={submitBtnCls} style={{ background: 'linear-gradient(135deg,#A78BFA,#7C3AED)' }}>{busy ? 'Logging in…' : 'Log in'}</button>
    </form>
    <Divider />
    <GoogleButton label="Sign in with Google" onClick={() => setErr('Google sign-in is not available yet.')} />
  </AuthLayout>;
}
