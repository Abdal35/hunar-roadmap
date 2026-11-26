import { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import api, { saveAuth } from '../api';

function AuthLayout({title,sub,children,switchText,switchLink,switchLabel}){
  return <div className="relative min-h-screen md:min-h-[100dvh] overflow-hidden">
    <img src="/assets/hunar-login-fullbleed.webp" alt="" className="absolute inset-0 w-full h-full object-cover"/>
    <div className="absolute inset-0" style={{background:'linear-gradient(100deg, rgba(26,16,60,.78) 0%, rgba(76,29,149,.5) 45%, rgba(30,27,75,.55) 100%)'}}/>
    <div className="relative z-10 min-h-screen md:min-h-[100dvh] flex flex-col md:flex-row items-center justify-center gap-6 md:gap-12 px-4 md:px-16 py-4 md:py-10">
      <div className="text-white text-center md:text-left md:flex-1 md:max-w-[600px] md:self-start md:mt-8">
        <img src="/assets/hunar-logo-symbol.png" alt="Hunar" className="w-14 h-14 md:w-16 md:h-16 object-contain mx-auto md:mx-0"/>
        <h1 className="font-serif-display text-[48px] md:text-[88px] font-bold leading-[1.02] tracking-tight mt-2" style={{textShadow:'0 2px 20px rgba(0,0,0,.35)'}}>{title}</h1>
        <div className="h-1 rounded-full mt-3 md:mt-5 mx-auto md:mx-0 max-w-[420px]" style={{background:'linear-gradient(90deg,#FBBF24,#8B5CF6)'}}/>
        <p className="text-[15px] md:text-xl font-bold tracking-[2px] md:tracking-[2.5px] mt-2.5 md:mt-4" style={{textShadow:'0 1px 12px rgba(0,0,0,.6)'}}>Learn. Grow. Succeed.</p>
      </div>
      <div className="w-full md:w-[470px] shrink-0 rounded-3xl border border-white/50 p-5 md:p-[34px] text-[#1E1B4B] shadow-2xl" style={{background:'linear-gradient(160deg, rgba(237,233,254,.55), rgba(221,214,254,.5))',backdropFilter:'blur(16px)'}}>
        <h2 className="text-[24px] md:text-[28px] font-extrabold">{sub}</h2>
        {children}
        <p className="text-sm text-[#4B5563] mt-4 text-center">{switchText} <Link to={switchLink} className="text-[#7C3AED] font-bold">{switchLabel}</Link></p>
      </div>
    </div>
  </div>
}
export default function Login(){
  const nav=useNavigate(); const [email,setEmail]=useState(''); const [password,setPassword]=useState('');
  const [err,setErr]=useState(''); const [busy,setBusy]=useState(false);
  const submit=async(e)=>{ e.preventDefault(); setErr(''); setBusy(true);
    try{ const d=await api.login(email,password); saveAuth(d.token,d.user); nav('/') }
    catch(e2){ setErr(e2.network?'Backend is not running yet — check your connection and try again.':(e2.message||'Login failed')) }
    finally{ setBusy(false) } };
  return <AuthLayout title="Welcome Back" sub="Log in" switchText="Don't have an account?" switchLink="/register" switchLabel="Sign up">
    <p className="text-[#4B5563] text-[15px] mt-1.5">Enter your details to continue.</p>
    <form onSubmit={submit}>
      <label className="block text-sm font-bold mt-4 mb-1.5">Email address</label>
      <input value={email} onChange={e=>setEmail(e.target.value)} type="email" required placeholder="you@example.com" className="w-full bg-white/90 border border-[#A78BFA] rounded-xl px-4 py-3 text-[15px]"/>
      <label className="block text-sm font-bold mt-4 mb-1.5">Password</label>
      <input value={password} onChange={e=>setPassword(e.target.value)} type="password" required placeholder="Enter 8 characters or more" className="w-full bg-white/90 border border-[#A78BFA] rounded-xl px-4 py-3 text-[15px]"/>
      <div className="flex justify-between items-center mt-3.5 text-sm"><label className="flex items-center gap-2 text-[#374151]"><input type="checkbox" defaultChecked className="accent-[#7C3AED]"/> Remember me</label><span className="text-[#7C3AED] font-semibold cursor-pointer">Forgot password?</span></div>
      {err && <p className="text-red-600 text-sm font-semibold mt-3">{err}</p>}
      <button disabled={busy} className="w-full mt-5 py-3.5 rounded-full text-white font-bold text-base shadow-lg disabled:opacity-60" style={{background:'linear-gradient(135deg,#A78BFA,#7C3AED)'}}>{busy?'Logging in…':'Log in'}</button>
    </form>
    <div className="flex items-center gap-3 my-4 text-[13px] text-[#4B5563]"><span className="flex-1 h-px bg-[#C4B5FD]"/><span>or continue with</span><span className="flex-1 h-px bg-[#C4B5FD]"/></div>
    <button type="button" onClick={()=>setErr('Google sign-in is not available yet.')} className="w-full flex items-center justify-center gap-2.5 bg-white/90 border border-[#C4B5FD] rounded-full py-3 text-[15px] font-bold">Sign in with Google</button>
  </AuthLayout>
}
