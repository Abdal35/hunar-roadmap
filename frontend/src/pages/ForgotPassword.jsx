import { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import api from '../api';
import AuthLayout, { Field, PasswordField, fieldInputCls, labelCls, submitBtnCls } from '../components/AuthLayout';
import I from '../components/icons';

// Forgot password: email -> 6-digit verification code on that email ->
// set a new password. Fully backed by /api/auth/forgot-password and
// /api/auth/reset-password.
export default function ForgotPassword() {
  const nav = useNavigate();
  const [step, setStep] = useState(1);
  const [email, setEmail] = useState('');
  const [code, setCode] = useState('');
  const [pw, setPw] = useState('');
  const [pw2, setPw2] = useState('');
  const [err, setErr] = useState('');
  const [msg, setMsg] = useState('');
  const [busy, setBusy] = useState(false);

  const sendCode = async (e) => {
    e.preventDefault(); setErr(''); setBusy(true);
    try {
      const d = await api.forgotPassword(email);
      setMsg(d.message || 'Code sent. Check your email.');
      setStep(2);
    } catch (e2) { setErr(e2.message || 'Could not send code'); }
    finally { setBusy(false) }
  };

  const reset = async (e) => {
    e.preventDefault(); setErr('');
    if (pw !== pw2) { setErr('New passwords do not match.'); return; }
    setBusy(true);
    try {
      await api.resetPassword(email, code, pw);
      setMsg('Password changed. Taking you to log in…');
      setTimeout(() => nav('/login'), 1200);
    } catch (e2) { setErr(e2.message || 'Could not reset password'); }
    finally { setBusy(false) }
  };

  return <AuthLayout title="Forgot" titleGrad="Password" formTitle="Reset password"
    formSub={step === 1 ? 'Enter your account email. We will send a verification code to it.'
      : 'Enter the 6-digit code from your email and choose a new password.'}
    switchText="Remember it?" switchLink="/login" switchLabel="Log in">
    {step === 1
      ? <form onSubmit={sendCode}>
          <label className={labelCls}>Email</label>
          <Field icon={I.mail({ width: 18, height: 18 })}>
            <input value={email} onChange={e => setEmail(e.target.value)} type="email" required
              placeholder="Enter your account email" className={fieldInputCls} />
          </Field>
          {err && <p className="text-red-600 text-sm font-semibold mt-3">{err}</p>}
          <button disabled={busy} className={submitBtnCls}
            style={{ background: 'linear-gradient(135deg,#A78BFA,#7C3AED)' }}>
            {busy ? 'Sending code…' : 'Send verification code'}</button>
        </form>
      : <form onSubmit={reset}>
          {msg && <p className="text-emerald-600 text-sm font-semibold mb-3">{msg}</p>}
          <label className={labelCls}>Verification code</label>
          <Field icon={I.lock({ width: 18, height: 18 })}>
            <input value={code} onChange={e => setCode(e.target.value.replace(/\D/g, '').slice(0, 6))}
              inputMode="numeric" required placeholder="6-digit code from your email" className={fieldInputCls} />
          </Field>
          <label className={labelCls}>New password</label>
          <PasswordField value={pw} onChange={e => setPw(e.target.value)} placeholder="Enter new password" required />
          <label className={labelCls}>Confirm new password</label>
          <PasswordField value={pw2} onChange={e => setPw2(e.target.value)} placeholder="Repeat new password" required />
          {err && <p className="text-red-600 text-sm font-semibold mt-3">{err}</p>}
          <button disabled={busy} className={submitBtnCls}
            style={{ background: 'linear-gradient(135deg,#A78BFA,#7C3AED)' }}>
            {busy ? 'Changing…' : 'Change password'}</button>
          <button type="button" onClick={() => { setStep(1); setErr(''); setMsg(''); }}
            className="w-full text-center text-[13px] font-semibold text-[#7C3AED] mt-3">
            Did not get the code? Send again</button>
        </form>}
  </AuthLayout>;
}
