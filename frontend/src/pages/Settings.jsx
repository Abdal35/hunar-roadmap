import { useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import api, { clearAuth, getUser } from '../api';
import { useTheme, useSettings } from '../theme';
import { CSBlock } from '../components/Shell';
import PlanCard from '../components/PlanCard';

function Toggle({on,onChange}){ return <button type="button" role="switch" aria-checked={on} onClick={()=>onChange(!on)} className={"w-12 h-7 rounded-full p-1 shrink-0 transition "+(on?'bg-[#7C3AED]':'bg-[#DDD6FE] dark:bg-white/20')}><span className={"block w-5 h-5 rounded-full bg-white shadow transition "+(on?'ml-5':'ml-0')}/></button> }
function Row({title,sub,value,onToggle,action}){
  return <div className="hunar-row flex items-center gap-3 py-3 px-2 -mx-2 border-b border-[#EDE9FE] dark:border-white/5 last:border-0">
    <div className="flex-1 min-w-0"><p className="text-sm font-semibold">{title}</p>{sub && <p className="text-xs text-[#5B6472] dark:text-slate-400 mt-0.5">{sub}</p>}</div>
    {onToggle!==undefined ? <Toggle on={!!value} onChange={onToggle}/> : action}
  </div>
}
function Card({title,children}){ return <section className="bg-white dark:bg-[#151522] border border-[#DDD6FE] dark:border-[#262640] rounded-2xl p-5 md:p-6 shadow-sm hunar-card md:h-full"><h2 className="text-xs font-extrabold tracking-wider text-[#7C3AED] dark:text-[#8B5CF6] mb-1">{title}</h2>{children}</section> }

export default function Settings(){
  const {theme,setTheme,fontSize,setFontSize}=useTheme(); const [s,update]=useSettings();
  const user=getUser(); const nav=useNavigate(); const [confirmDel,setConfirmDel]=useState(false);
  // Learning rows show the user's REAL profile values (not fixed defaults).
  const [profile,setProfile]=useState(null);
  useEffect(()=>{ api.getProfile().then(setProfile).catch(()=>{}) },[]);
  const t=(k,d=true)=> s[k]===undefined?d:!!s[k];
  return <div className="w-full max-w-[1100px] mx-auto px-4 md:px-6 py-5 md:py-6">
    <div className="md:hidden">
      <p className="text-[11.5px] font-extrabold tracking-[.12em] text-[#7C3AED] dark:text-[#8B5CF6]">MY ACCOUNT · PREFERENCES</p>
      <h1 className="text-[26px] font-extrabold mt-1 mb-4">Settings</h1>
      <p className="text-xs text-[#5B6472] dark:text-slate-400 -mt-2 mb-4">Settings are saved on this device (localStorage) — there is no backend for settings yet.</p>
    </div>
    <div className="hidden md:flex bg-white dark:bg-[#151522] border border-[#DDD6FE] dark:border-[#262640] border-l-4 border-l-[#5B21B6] rounded-2xl px-4 py-3.5 shadow-sm items-center gap-x-3 mb-6">
      <img src="/assets/hunar-logo-symbol.png" alt="" className="w-10 h-10 object-contain shrink-0"/>
      <div className="flex-1 min-w-0"><h1 className="text-[22px] font-extrabold leading-tight truncate">Settings</h1>
        <p className="text-[13px] text-[#5B6472] dark:text-slate-400 truncate">My account · Preferences — saved on this device</p></div>
    </div>
    <div className="grid md:grid-cols-2 gap-4 md:gap-6 md:items-stretch">
        <Card title="ACCOUNT">
          <Row title="Name" sub={user?.name||'Not set'} action={<Link to="/profile/complete" className="text-[#7C3AED] dark:text-[#8B5CF6] text-[13px] font-bold">Edit profile</Link>}/>
          <Row title="Username" sub={user?.username||'Not set'}/>
          <Row title="Plan" sub={(user?.plan||'free')==='free'?'Free plan':'Pro plan'}/>
          <Row title="Change password" sub="Update your sign-in password" action={<span className="text-[#7C3AED] dark:text-[#8B5CF6] text-[13px] font-bold cursor-pointer" onClick={()=>alert('Password change is not available from the backend yet.')}>Change</span>}/>
        </Card>
        <Card title="PLAN">
          <PlanCard plan={user?.plan}/>
        </Card>
        <Card title="NOTIFICATIONS">
          <Row title="Daily progress report" sub="Every evening at 9:00 PM" value={t('daily_report')} onToggle={v=>update({daily_report:v})}/>
          <Row title="Assignment reminders" sub="When an assignment is due" value={t('assign_rem')} onToggle={v=>update({assign_rem:v})}/>
          <Row title="New roadmap suggestions" sub="Popular roadmaps picked for you" value={t('suggest')} onToggle={v=>update({suggest:v})}/>
          <Row title="Streak reminders" sub="Keep your daily streak alive" value={t('streak_rem')} onToggle={v=>update({streak_rem:v})}/>
          <Row title="Weekly summary" sub="Every Sunday evening" value={t('weekly')} onToggle={v=>update({weekly:v})}/>
          <Row title="Notification sound" sub="Play a sound with reminders" value={t('sound',false)} onToggle={v=>update({sound:v})}/>
        </Card>
        <Card title="PRIVACY">
          <Row title="Save chat history" sub="Keep your past chats" value={t('save_history')} onToggle={v=>update({save_history:v})}/>
          <Row title="Share anonymous usage data" sub="Help improve Hunar" value={t('usage',false)} onToggle={v=>update({usage:v})}/>
          <Row title="Download my data" sub="Get a copy of your profile and progress" action={<span className="text-[#7C3AED] dark:text-[#8B5CF6] text-[13px] font-bold cursor-pointer" onClick={()=>alert('Data download is not available from the backend yet.')}>Download</span>}/>
        </Card>
        <Card title="LEARNING">
          <Row title="Daily goal" sub={profile?.time_per_day||'Not set'} action={<Link to="/profile/complete" className="text-[#7C3AED] dark:text-[#8B5CF6] text-[13px] font-bold">{profile?.time_per_day||'Set'}</Link>}/>
          <Row title="Reminder time" sub="6:00 PM" action={<span className="text-[#7C3AED] dark:text-[#8B5CF6] text-[13px] font-bold">6:00 PM</span>}/>
          <Row title="Language" sub={profile?.language||'Not set'} action={<Link to="/profile/complete" className="text-[#7C3AED] dark:text-[#8B5CF6] text-[13px] font-bold">{profile?.language||'Set'}</Link>}/>
        </Card>
        <Card title="APPEARANCE">
          <div className="flex items-center gap-3 py-3 border-b border-[#EDE9FE] dark:border-white/5"><div className="flex-1"><p className="text-sm font-semibold">Theme</p><p className="text-xs text-[#5B6472] dark:text-slate-400">Light or dark</p></div>
            <div className="flex rounded-full bg-[#EDE9FE] dark:bg-white/10 p-1">{['light','dark'].map(m=><button key={m} onClick={()=>setTheme(m)} className={"px-3.5 py-1.5 rounded-full text-[13px] font-bold capitalize "+(theme===m?'bg-[#7C3AED] text-white':'text-[#5B6472] dark:text-slate-300')}>{m}</button>)}</div></div>
          <div className="flex items-center gap-3 py-3"><div className="flex-1"><p className="text-sm font-semibold">Font size</p></div>
            <div className="flex rounded-full bg-[#EDE9FE] dark:bg-white/10 p-1">{['small','medium','large'].map(m=><button key={m} onClick={()=>setFontSize(m)} className={"px-3 py-1.5 rounded-full text-[13px] font-bold capitalize "+(fontSize===m?'bg-[#7C3AED] text-white':'text-[#5B6472] dark:text-slate-300')}>{m}</button>)}</div></div>
        </Card>
        <Card title="PERMISSIONS">
          <Row title="Notifications" sub="Allow reminders and reports" value={t('perm_notif')} onToggle={v=>update({perm_notif:v})}/>
          <Row title="Camera" sub="For your profile photo" value={t('perm_cam',false)} onToggle={v=>update({perm_cam:v})}/>
          <Row title="Microphone" sub="For voice chat" value={t('perm_mic',false)} onToggle={v=>update({perm_mic:v})}/>
        </Card>
        <Card title="SUPPORT">
          <div className="py-1"><CSBlock/></div>
          <Row title="Help & FAQs" action={<span className="text-[#7C3AED] dark:text-[#8B5CF6] text-[13px] font-bold">Open</span>}/>
          <Row title="About Hunar" sub="Version 1.0"/>
        </Card>
        <div className="flex gap-3 md:col-span-2">
          <button onClick={()=>{ clearAuth(); nav('/login') }} className="flex-1 bg-white dark:bg-[#151522] border border-[#DDD6FE] dark:border-[#262640] font-bold py-3 rounded-full text-sm">Log out</button>
          <button onClick={()=>{ if(confirmDel){ clearAuth(); nav('/login') } else { setConfirmDel(true); setTimeout(()=>setConfirmDel(false),4000) } }} className="flex-1 bg-red-600 text-white font-bold py-3 rounded-full text-sm">{confirmDel?'Tap again to confirm delete':'Delete account'}</button>
        </div>
    </div>
  </div>
}
