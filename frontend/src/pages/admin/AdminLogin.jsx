import { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import api, { saveAuth } from '../../api';
import I from '../../components/icons';
export default function AdminLogin(){
  const nav=useNavigate(); const [username,setUsername]=useState(''); const [password,setPassword]=useState('');
  const [err,setErr]=useState(''); const [busy,setBusy]=useState(false); const [showPw,setShowPw]=useState(false);
  const submit=async(e)=>{ e.preventDefault(); setErr(''); setBusy(true);
    try{
      const d=await api.adminLogin(username,password);
      const u=d.user||{};
      if(!(u.is_admin===true || u.is_staff===true || u.role==='admin')){ setErr('Not an admin account — this account cannot enter the admin panel.'); setBusy(false); return }
      saveAuth(d.token,u); let dest='/admin'; try{ const c=await api.authConfig(); if(c.site?.admin_default_page) dest=c.site.admin_default_page }catch{} nav(dest);
    }catch(e2){ setErr(e2.network?'Backend is not running yet — check your connection and try again.':(e2.message||'Login failed')) }
    finally{ setBusy(false) } };
  return <div className="relative min-h-dvh md:min-h-screen overflow-hidden">
    <img src="/assets/hunar-login-fullbleed.webp" alt="" className="absolute inset-0 w-full h-full object-cover"/>
    <div className="absolute inset-0" style={{background:'linear-gradient(100deg, rgba(26,16,60,.85) 0%, rgba(76,29,149,.6) 45%, rgba(30,27,75,.65) 100%)'}}/>
    <div className="relative z-10 min-h-dvh md:min-h-screen w-full md:max-w-[1380px] md:mx-auto flex flex-col md:flex-row items-center justify-center md:justify-between gap-6 md:gap-16 px-4 md:px-14 py-6">
      <div className="text-white text-center md:text-left md:flex-1 md:max-w-[600px]">
        <img src="/assets/hunar-logo-symbol.png" alt="Hunar" className="w-14 h-14 object-contain mx-auto md:mx-0"/>
        <span className="inline-block mt-3 text-xs font-extrabold tracking-widest bg-[#7C3AED] px-3 py-1 rounded-full">ADMIN PANEL</span>
        <h1 className="font-serif-display text-[44px] md:text-[64px] font-bold leading-[1.02] mt-2 whitespace-nowrap" style={{textShadow:'0 2px 20px rgba(0,0,0,.35)'}}>Admin Login</h1>
        <div className="h-1 rounded-full mt-4 mx-auto md:mx-0 max-w-[420px]" style={{background:'linear-gradient(90deg,#FBBF24,#8B5CF6)'}}/>
        <p className="text-[15px] md:text-xl font-bold tracking-[2px] mt-3" style={{textShadow:'0 1px 12px rgba(0,0,0,.6)'}}>Learn. Grow. Succeed.</p>
        <p className="text-sm text-white/80 mt-3 max-w-md mx-auto md:mx-0">Separate from the user login. Only admin accounts can enter the panel.</p>
      </div>
      <div className="w-full md:w-[470px] shrink-0 rounded-3xl border border-white/50 p-5 md:p-[34px] text-[#1E1B4B] shadow-2xl" style={{background:'linear-gradient(160deg, rgba(237,233,254,.55), rgba(221,214,254,.5))',backdropFilter:'blur(16px)'}}>
        <h2 className="text-[24px] md:text-[28px] font-extrabold">Admin sign in</h2>
        <p className="text-[#4B5563] text-[15px] mt-1.5">Enter your admin details to continue.</p>
        <form onSubmit={submit}>
          <label className="block text-sm font-bold mt-4 mb-1.5">Username</label>
          <input value={username} onChange={e=>setUsername(e.target.value)} required placeholder="Enter your username" className="w-full bg-white/90 border border-[#A78BFA] rounded-xl px-4 py-3 text-[15px]"/>
          <label className="block text-sm font-bold mt-4 mb-1.5">Password</label>
          <div className="relative">
            <input value={password} onChange={e=>setPassword(e.target.value)} type={showPw?'text':'password'} required placeholder="Enter your password" className="w-full bg-white/90 border border-[#A78BFA] rounded-xl px-4 py-3 pr-11 text-[15px]"/>
            <button type="button" tabIndex={-1} onClick={()=>setShowPw(!showPw)} aria-label={showPw?'Hide password':'Show password'} title={showPw?'Hide password':'Show password'} className="absolute right-3.5 top-1/2 -translate-y-1/2 text-[#94A3B8] hover:text-[#7C3AED] transition-colors flex cursor-pointer">{showPw?I.eye({width:18,height:18}):I.eyeOff({width:18,height:18})}</button>
          </div>
          {err && <p className="text-red-600 text-sm font-semibold mt-3">{err}</p>}
          <button disabled={busy} className="w-full mt-5 py-3.5 rounded-full text-white font-bold text-base shadow-lg disabled:opacity-60" style={{background:'linear-gradient(135deg,#A78BFA,#7C3AED)'}}>{busy?'Signing in…':'Sign in to admin'}</button>
        </form>
        <p className="text-sm text-[#4B5563] mt-4 text-center">Not an admin? <Link to="/login" className="text-[#7C3AED] font-bold">Go to user login</Link></p>
      </div>
    </div>
  </div>
}
