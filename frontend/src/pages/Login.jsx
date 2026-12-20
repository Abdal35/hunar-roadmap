import { useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import api, { saveAuth } from '../api';
import AuthLayout, { Field, PasswordField, fieldInputCls, labelCls, submitBtnCls } from '../components/AuthLayout';
import I from '../components/icons';
import GoogleSignIn from '../components/GoogleSignIn';

export default function Login() {
  const nav = useNavigate(); const [username, setUsername] = useState(''); const [password, setPassword] = useState('');
  const [err, setErr] = useState(''); const [busy, setBusy] = useState(false);
  const [site, setSite] = useState(null);
  useEffect(()=>{ api.authConfig().then(c=>setSite(c.site||{})).catch(()=>{}) },[]);
  const forgotOn = !site || site.forgot_password_enabled !== false;
  const regOpen = !site || site.registration_open !== false;
  const submit = async (e) => {
    e.preventDefault(); setErr(''); setBusy(true);
    try { const d = await api.login(username, password); saveAuth(d.token, d.user); nav('/') }
    catch (e2) { setErr(e2.network ? 'Backend is not running yet — check your connection and try again.' : (e2.message || 'Login failed')) }
    finally { setBusy(false) }
  };
  return <AuthLayout title="Welcome" titleGrad="Back" formTitle="Log in" formSub="Enter your details to continue." switchText={regOpen?"Don't have an account?":''} switchLink="/register" switchLabel={regOpen?"Sign up":''}>
    <form onSubmit={submit}>
      <label className={labelCls}>Email or username</label>
      <Field icon={I.user({ width: 18, height: 18 })}>
        <input value={username} onChange={e => setUsername(e.target.value)} required placeholder="Enter your email or username" className={fieldInputCls} />
      </Field>
      <label className={labelCls}>Password</label>
      <PasswordField value={password} onChange={e => setPassword(e.target.value)} placeholder="Enter your password" required />
      {forgotOn && <div className="text-right mt-2.5"><Link to="/forgot-password" className="text-[#7C3AED] text-[13px] font-semibold">Forgot password?</Link></div>}
      {err && <p className="text-red-600 text-sm font-semibold mt-3">{err}</p>}
      <button disabled={busy} className={submitBtnCls} style={{ background: 'linear-gradient(135deg,#A78BFA,#7C3AED)' }}>{busy ? 'Logging in…' : 'Log in'}</button>
    </form>
    <GoogleSignIn label="Sign in with Google" onError={setErr} />
  </AuthLayout>;
}
