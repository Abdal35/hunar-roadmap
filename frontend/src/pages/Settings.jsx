import { useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import api, { clearAuth, getUser } from '../api';
import { useTheme, useSettings } from '../theme';
import { CSBlock } from '../components/Shell';
import PlanCard from '../components/PlanCard';
import { useSavedPopup } from '../components/SavedPopup';
import I from '../components/icons';

function Toggle({on,onChange,label}){ return <button type="button" role="switch" aria-checked={on} aria-label={label||"Toggle setting"} onClick={()=>onChange(!on)} className={"w-12 h-7 rounded-full p-1 shrink-0 transition "+(on?'bg-[#7C3AED]':'bg-[#DDD6FE] dark:bg-white/20')}><span className={"block w-5 h-5 rounded-full bg-white shadow transition "+(on?'ml-5':'ml-0')}/></button> }
function Row({title,sub,value,onToggle,action}){
  return <div className="hunar-row flex items-center gap-3 py-3 px-2 -mx-2 border-b border-[#EDE9FE] dark:border-white/5 last:border-0">
    <div className="flex-1 min-w-0"><p className="text-sm font-semibold">{title}</p>{sub && <p className="text-xs text-[#5B6472] dark:text-slate-400 mt-0.5 break-words">{sub}</p>}</div>
    {onToggle!==undefined ? <Toggle on={!!value} onChange={onToggle} label={title}/> : action}
  </div>
}
// Every equal box ends the same way: an attractive theme-matched summary
// strip with the box's REAL current state (fills the empty space, no fake
// info) and one real action button for that box's settings.
function Card({title,icon,summary,actionLabel,onAction,actionTo,children}){
  const btn="w-full mt-3 bg-[#EDE9FE] dark:bg-[#2E1065] text-[#7C3AED] dark:text-[#8B5CF6] font-bold py-2.5 rounded-full text-sm hover:bg-[#DDD6FE] dark:hover:bg-[#3B1470] transition flex items-center justify-center gap-1.5";
  return <section className="bg-white dark:bg-[#151522] border border-[#DDD6FE] dark:border-[#262640] rounded-2xl p-5 md:p-6 shadow-sm hunar-card h-full flex flex-col">
    <div className="flex items-center gap-2.5 mb-1">
      <span className="w-9 h-9 rounded-xl bg-[#EDE9FE] dark:bg-[#2E1065] text-[#7C3AED] dark:text-[#8B5CF6] flex items-center justify-center shrink-0">{icon}</span>
      <h2 className="text-xs font-extrabold tracking-wider text-[#7C3AED] dark:text-[#8B5CF6]">{title}</h2>
    </div>
    <div className="flex-1">{children}</div>
    {summary && <div className="mt-4 flex items-center gap-2.5 bg-[#F5F3FF] dark:bg-white/5 border border-[#EDE9FE] dark:border-[#262640] rounded-xl px-3.5 py-2.5">
      <span className="text-[#7C3AED] dark:text-[#8B5CF6] shrink-0">{I.check({width:16,height:16})}</span>
      <p className="text-[12.5px] font-semibold text-[#5B6472] dark:text-slate-300">{summary}</p>
    </div>}
    {actionLabel && (actionTo
      ? <Link to={actionTo} className={btn}>{actionLabel} {I.chevronRight({width:15,height:15})}</Link>
      : <button type="button" onClick={onAction} className={btn}>{actionLabel} {I.chevronRight({width:15,height:15})}</button>)}
  </section>
}

export default function Settings(){
  const {theme,setTheme,fontSize,setFontSize}=useTheme(); const [s,updateRaw]=useSettings();
  const [savedNode,showSaved]=useSavedPopup();
  const update=(patch)=>{ updateRaw(patch); showSaved(); };
  const user=getUser(); const nav=useNavigate(); const [confirmDel,setConfirmDel]=useState(false);
  // Learning rows show the user's REAL profile values (not fixed defaults).
  const [profile,setProfile]=useState(null);
  useEffect(()=>{ api.getProfile().then(setProfile).catch(()=>{}) },[]);
  const t=(k,d=true)=> s[k]===undefined?d:!!s[k];
  const [showFaq,setShowFaq]=useState(false); const [permMsg,setPermMsg]=useState('');
  const notifKeys=['daily_report','assign_rem','suggest','streak_rem','weekly','sound'];
  const notifOn=notifKeys.filter(k=>t(k,k!=='sound')).length;
  const permKeys=['perm_notif','perm_cam','perm_mic'];
  const permOn=permKeys.filter(k=>t(k,true)).length;
  const planName=(user?.plan||'free')==='free'?'Free plan':'Pro plan';
  // Real download: the user's own account/profile/settings as a JSON file.
  const downloadData=()=>{
    const data={account:{name:user?.name||null,username:user?.username||null,plan:user?.plan||'free'},profile:profile||null,settings:s,appearance:{theme,fontSize},downloaded_at:new Date().toISOString()};
    const url=URL.createObjectURL(new Blob([JSON.stringify(data,null,2)],{type:'application/json'}));
    const a=document.createElement('a'); a.href=url; a.download='hunar-my-data.json'; a.click(); URL.revokeObjectURL(url);
  };
  // Real browser permission request for notifications.
  const requestNotif=async()=>{ try{ if('Notification' in window){ const r=await Notification.requestPermission(); update({perm_notif:r==='granted'}); if(r!=='granted') setPermMsg('Notifications are blocked in your browser. Allow them from the lock icon in the address bar.'); } }catch(e){} };
  // Turning a permission ON here also asks the BROWSER for it, so the
  // toggle and the real browser permission stay in step. If the browser
  // blocks it, the toggle goes back off with a clear message.
  const togglePerm=async(key,v)=>{
    if(!v){ update({[key]:false}); setPermMsg(''); return; }
    if(key==='perm_notif'){ requestNotif(); return; }
    try{
      const stream=await navigator.mediaDevices.getUserMedia(key==='perm_mic'?{audio:true}:{video:true});
      stream.getTracks().forEach(tr=>tr.stop()); update({[key]:true}); setPermMsg('');
    }catch(e){
      update({[key]:false});
      setPermMsg((key==='perm_mic'?'Microphone':'Camera')+' is blocked in your browser. Tap the lock icon in the address bar, allow it for this site, then turn it on again.');
    }
  };
  return <div className="w-full max-w-[1100px] mx-auto px-4 md:px-6 py-5 md:py-6">{savedNode}
    <div className="bg-white dark:bg-[#151522] border border-[#DDD6FE] dark:border-[#262640] border-l-4 border-l-[#5B21B6] rounded-2xl px-3 md:px-4 py-2.5 md:py-3.5 shadow-sm flex flex-wrap items-center gap-x-3 gap-y-2 mb-4 md:mb-6">
      <img src="/assets/hunar-logo-symbol.png" alt="" className="w-7 h-7 md:w-10 md:h-10 object-contain shrink-0"/>
      <div className="flex-1 min-w-0"><h1 className="text-[16px] md:text-[22px] font-extrabold leading-tight truncate">Settings</h1>
        <p className="text-xs md:text-[13px] text-[#5B6472] dark:text-slate-400 truncate">My account · Preferences — saved on this device</p></div>
    </div>
    <div className="grid md:grid-cols-2 gap-4 md:gap-6 md:items-stretch">
        <Card title="ACCOUNT" icon={I.user({width:18,height:18})} summary="Name, username, email and password settings" actionLabel="Edit profile" actionTo="/profile/complete">
          <Row title="Name" sub={user?.name||'Not set'} action={<Link to="/profile/complete" className="shrink-0 bg-[#EDE9FE] dark:bg-[#2E1065] text-[#7C3AED] dark:text-[#8B5CF6] text-[12.5px] font-bold rounded-full px-3 py-1.5 hover:bg-[#DDD6FE] dark:hover:bg-[#3B1470] transition">Edit</Link>}/>
          <Row title="Username" sub={user?.username||'Not set'} action={<Link to="/profile/complete" className="shrink-0 bg-[#EDE9FE] dark:bg-[#2E1065] text-[#7C3AED] dark:text-[#8B5CF6] text-[12.5px] font-bold rounded-full px-3 py-1.5 hover:bg-[#DDD6FE] dark:hover:bg-[#3B1470] transition">Edit</Link>}/>
          <Row title="Email" sub={user?.email||'Not set'} action={<Link to="/profile/complete" className="shrink-0 bg-[#EDE9FE] dark:bg-[#2E1065] text-[#7C3AED] dark:text-[#8B5CF6] text-[12.5px] font-bold rounded-full px-3 py-1.5 hover:bg-[#DDD6FE] dark:hover:bg-[#3B1470] transition">Edit</Link>}/>
          <Row title="Change password" sub="Reset it with an email code" action={<Link to="/forgot-password" className="shrink-0 bg-[#EDE9FE] dark:bg-[#2E1065] text-[#7C3AED] dark:text-[#8B5CF6] text-[12.5px] font-bold rounded-full px-3 py-1.5 hover:bg-[#DDD6FE] dark:hover:bg-[#3B1470] transition">Change</Link>}/>
          <div className="grid grid-cols-2 gap-3 mt-4">
            <div className="bg-[#F5F3FF] dark:bg-white/5 border border-[#EDE9FE] dark:border-[#262640] rounded-xl px-3.5 py-3">
              <p className="text-[11px] font-extrabold tracking-wider text-[#7C3AED] dark:text-[#8B5CF6]">SIGN-IN</p>
              <p className="text-sm font-extrabold mt-1">Username or email</p>
              <p className="text-[12px] text-[#5B6472] dark:text-slate-400 mt-0.5">Use either one to sign in</p>
            </div>
            <div className="bg-[#F5F3FF] dark:bg-white/5 border border-[#EDE9FE] dark:border-[#262640] rounded-xl px-3.5 py-3">
              <p className="text-[11px] font-extrabold tracking-wider text-[#7C3AED] dark:text-[#8B5CF6]">SECURITY</p>
              <p className="text-sm font-extrabold mt-1">Email code reset</p>
              <p className="text-[12px] text-[#5B6472] dark:text-slate-400 mt-0.5">A code is sent to your email</p>
            </div>
          </div>
          <ul className="mt-4 space-y-2">
            {['Your account details are saved with Hunar'].map(x=><li key={x} className="flex items-start gap-2 text-[13px] font-medium text-[#5B6472] dark:text-slate-300"><span className="mt-0.5 w-[18px] h-[18px] rounded-full bg-[#EDE9FE] dark:bg-[#2E1065] text-[#7C3AED] dark:text-[#8B5CF6] flex items-center justify-center shrink-0">{I.check({width:11,height:11})}</span><span>{x}</span></li>)}
          </ul>
        </Card>
        <Card title="PLAN" icon={I.sparkles({width:18,height:18})} summary={"Current plan: "+planName} actionLabel="View my profile" actionTo="/profile">
          <PlanCard plan={user?.plan}/>
        </Card>
        <Card title="NOTIFICATIONS" icon={I.bell({width:18,height:18})} summary={notifOn+" of "+notifKeys.length+" notifications on"} actionLabel={notifOn===notifKeys.length?"Turn all off":"Turn all on"} onAction={()=>update(Object.fromEntries(notifKeys.map(k=>[k,notifOn!==notifKeys.length])))}>
          <Row title="Daily progress report" sub="Every evening at 9:00 PM" value={t('daily_report')} onToggle={v=>update({daily_report:v})}/>
          <Row title="Assignment reminders" sub="When an assignment is due" value={t('assign_rem')} onToggle={v=>update({assign_rem:v})}/>
          <Row title="New roadmap suggestions" sub="Popular roadmaps picked for you" value={t('suggest')} onToggle={v=>update({suggest:v})}/>
          <Row title="Streak reminders" sub="Keep your daily streak alive" value={t('streak_rem')} onToggle={v=>update({streak_rem:v})}/>
          <Row title="Weekly summary" sub="Every Sunday evening" value={t('weekly')} onToggle={v=>update({weekly:v})}/>
          <Row title="Notification sound" sub="Play a sound with reminders" value={t('sound',false)} onToggle={v=>update({sound:v})}/>
        </Card>
        <Card title="PRIVACY" icon={I.lock({width:18,height:18})} summary={"Chat history "+(t('save_history')?"saved":"not saved")+" · Usage data "+(t('usage',false)?"shared":"not shared")} actionLabel="Download my data" onAction={downloadData}>
          <Row title="Save chat history" sub="Keep your past chats" value={t('save_history')} onToggle={v=>update({save_history:v})}/>
          <Row title="Share anonymous usage data" sub="Help improve Hunar" value={t('usage',false)} onToggle={v=>update({usage:v})}/>
          <Row title="Download my data" sub="Get a copy of your profile and settings" action={<button type="button" onClick={downloadData} className="text-[#7C3AED] dark:text-[#8B5CF6] text-[13px] font-bold">Download</button>}/>
          <div className="grid grid-cols-2 gap-3 mt-4">
            <div className="bg-[#F5F3FF] dark:bg-white/5 border border-[#EDE9FE] dark:border-[#262640] rounded-xl px-3.5 py-3">
              <p className="text-[11px] font-extrabold tracking-wider text-[#7C3AED] dark:text-[#8B5CF6]">CHAT HISTORY</p>
              <p className="text-sm font-extrabold mt-1">{t('save_history')?'Saved':'Not saved'}</p>
              <p className="text-[12px] text-[#5B6472] dark:text-slate-400 mt-0.5">{t('save_history')?'Past chats stay in your history':'Past chats are not kept'}</p>
            </div>
            <div className="bg-[#F5F3FF] dark:bg-white/5 border border-[#EDE9FE] dark:border-[#262640] rounded-xl px-3.5 py-3">
              <p className="text-[11px] font-extrabold tracking-wider text-[#7C3AED] dark:text-[#8B5CF6]">USAGE DATA</p>
              <p className="text-sm font-extrabold mt-1">{t('usage',false)?'Shared':'Not shared'}</p>
              <p className="text-[12px] text-[#5B6472] dark:text-slate-400 mt-0.5">{t('usage',false)?'Anonymous data helps improve Hunar':'Nothing is shared'}</p>
            </div>
          </div>
          <ul className="mt-4 space-y-2">
            {['Your settings are saved on this device','Download a copy of your data anytime','You control history and sharing above'].map(x=><li key={x} className="flex items-start gap-2 text-[13px] font-medium text-[#5B6472] dark:text-slate-300"><span className="mt-0.5 w-[18px] h-[18px] rounded-full bg-[#EDE9FE] dark:bg-[#2E1065] text-[#7C3AED] dark:text-[#8B5CF6] flex items-center justify-center shrink-0">{I.check({width:11,height:11})}</span><span>{x}</span></li>)}
          </ul>
        </Card>
        <Card title="LEARNING" icon={I.library({width:18,height:18})} summary={profile?.goal?("Goal: "+profile.goal):"No goal set yet"} actionLabel="Edit learning profile" actionTo="/profile/complete">
          <Row title="Daily goal" sub={profile?.time_per_day||'Not set'} action={<Link to="/profile/complete" className="text-[#7C3AED] dark:text-[#8B5CF6] text-[13px] font-bold">{profile?.time_per_day||'Set'}</Link>}/>
          <Row title="Reminder time" sub="Daily task reminder" action={<select value={s.reminder_time||'18:00'} onChange={e=>update({reminder_time:e.target.value})} className="bg-[#EDE9FE] dark:bg-[#2E1065] text-[#7C3AED] dark:text-[#8B5CF6] text-[13px] font-bold rounded-full px-2.5 py-1.5 outline-none">{['06:00','09:00','12:00','15:00','18:00','20:00','21:00'].map(x=><option key={x} value={x}>{x}</option>)}</select>}/>
          <Row title="Language" sub={profile?.language||'Not set'} action={<Link to="/profile/complete" className="text-[#7C3AED] dark:text-[#8B5CF6] text-[13px] font-bold">{profile?.language||'Set'}</Link>}/>
          <div className="grid grid-cols-2 gap-3 mt-4">
            <div className="bg-[#F5F3FF] dark:bg-white/5 border border-[#EDE9FE] dark:border-[#262640] rounded-xl px-3.5 py-3"><p className="text-[11px] font-extrabold tracking-wider text-[#7C3AED] dark:text-[#8B5CF6]">MY GOAL</p><p className="text-sm font-extrabold mt-1">{profile?.goal||'Not set'}</p><p className="text-[12px] text-[#5B6472] dark:text-slate-400 mt-0.5">Your roadmap is built for this goal</p></div><div className="bg-[#F5F3FF] dark:bg-white/5 border border-[#EDE9FE] dark:border-[#262640] rounded-xl px-3.5 py-3"><p className="text-[11px] font-extrabold tracking-wider text-[#7C3AED] dark:text-[#8B5CF6]">TIMELINE</p><p className="text-sm font-extrabold mt-1">{profile?.duration||'Not set'}</p><p className="text-[12px] text-[#5B6472] dark:text-slate-400 mt-0.5">Roadmap length from your profile</p></div>
          </div>
          <p className="text-[13px] font-medium text-[#5B6472] dark:text-slate-300 mt-4">✓ Daily reminder at {s.reminder_time||'18:00'} · {profile?.time_per_day||'daily time not set'} every day</p>
        </Card>
        <Card title="APPEARANCE" icon={I.palette({width:18,height:18})} summary={(theme==="dark"?"Dark":"Light")+" theme · "+fontSize+" font"} actionLabel="Reset appearance" onAction={()=>{setTheme('light'); setFontSize('medium'); showSaved();}} >
          <div className="flex items-center gap-3 py-3 border-b border-[#EDE9FE] dark:border-white/5"><div className="flex-1"><p className="text-sm font-semibold">Theme</p><p className="text-xs text-[#5B6472] dark:text-slate-400">Light or dark</p></div>
            <div className="flex rounded-full bg-[#EDE9FE] dark:bg-white/10 p-1">{['light','dark'].map(m=><button key={m} onClick={()=>{setTheme(m); showSaved();}} className={"px-3.5 py-1.5 rounded-full text-[13px] font-bold capitalize "+(theme===m?'bg-[#7C3AED] text-white':'text-[#5B6472] dark:text-slate-300')}>{m}</button>)}</div></div>
          <div className="flex items-center gap-3 py-3"><div className="flex-1"><p className="text-sm font-semibold">Font size</p></div>
            <div className="flex rounded-full bg-[#EDE9FE] dark:bg-white/10 p-1">{['small','medium','large'].map(m=><button key={m} onClick={()=>{setFontSize(m); showSaved();}} className={"px-3 py-1.5 rounded-full text-[13px] font-bold capitalize "+(fontSize===m?'bg-[#7C3AED] text-white':'text-[#5B6472] dark:text-slate-300')}>{m}</button>)}</div></div>
          <div className="grid grid-cols-2 gap-3 mt-3">
            <div className="bg-[#F5F3FF] dark:bg-white/5 border border-[#EDE9FE] dark:border-[#262640] rounded-xl px-3.5 py-3"><p className="text-[11px] font-extrabold tracking-wider text-[#7C3AED] dark:text-[#8B5CF6]">THEME</p><p className="text-sm font-extrabold mt-1">{theme==='dark'?'Dark':'Light'}</p><p className="text-[12px] text-[#5B6472] dark:text-slate-400 mt-0.5">Lavender & violet in both themes</p></div><div className="bg-[#F5F3FF] dark:bg-white/5 border border-[#EDE9FE] dark:border-[#262640] rounded-xl px-3.5 py-3"><p className="text-[11px] font-extrabold tracking-wider text-[#7C3AED] dark:text-[#8B5CF6]">FONT SIZE</p><p className="text-sm font-extrabold mt-1">{fontSize}</p><p className="text-[12px] text-[#5B6472] dark:text-slate-400 mt-0.5">Applies across the whole app</p></div>
          </div>
          <p className="text-[13px] font-medium text-[#5B6472] dark:text-slate-300 mt-4">✓ Appearance is saved on this device and applies instantly</p>
        </Card>
        <Card title="PERMISSIONS" icon={I.check({width:18,height:18})} summary={permOn+" of "+permKeys.length+" permissions allowed"} actionLabel="Allow notifications" onAction={requestNotif}>
          <Row title="Notifications" sub="Allow reminders and reports" value={t('perm_notif')} onToggle={v=>togglePerm('perm_notif',v)}/>
          <Row title="Camera" sub="For your profile photo" value={t('perm_cam')} onToggle={v=>togglePerm('perm_cam',v)}/>
          <Row title="Microphone" sub="For voice chat" value={t('perm_mic')} onToggle={v=>togglePerm('perm_mic',v)}/>
          {permMsg && <p className="text-[13px] font-semibold text-red-600 mt-2">{permMsg}</p>}
          <div className="grid grid-cols-2 gap-3 mt-4">
            <div className="bg-[#F5F3FF] dark:bg-white/5 border border-[#EDE9FE] dark:border-[#262640] rounded-xl px-3.5 py-3"><p className="text-[11px] font-extrabold tracking-wider text-[#7C3AED] dark:text-[#8B5CF6]">ALLOWED</p><p className="text-sm font-extrabold mt-1">{permOn+' of '+permKeys.length}</p><p className="text-[12px] text-[#5B6472] dark:text-slate-400 mt-0.5">Permissions you have allowed</p></div><div className="bg-[#F5F3FF] dark:bg-white/5 border border-[#EDE9FE] dark:border-[#262640] rounded-xl px-3.5 py-3"><p className="text-[11px] font-extrabold tracking-wider text-[#7C3AED] dark:text-[#8B5CF6]">VOICE CHAT</p><p className="text-sm font-extrabold mt-1">{t('perm_mic')?'On':'Off'}</p><p className="text-[12px] text-[#5B6472] dark:text-slate-400 mt-0.5">Microphone for speaking to Hunar</p></div>
          </div>
          <p className="text-[13px] font-medium text-[#5B6472] dark:text-slate-300 mt-4">✓ You can turn any permission off here anytime</p>
        </Card>
        <Card title="SUPPORT" icon={I.headset({width:18,height:18})} summary="Hunar version 1.0 · Customer Service available" actionLabel={showFaq?"Hide help & FAQs":"Help & FAQs"} onAction={()=>setShowFaq(!showFaq)}>
          <div className="py-1"><CSBlock/></div>
          <Row title="Help & FAQs" sub="Common questions" action={<button type="button" onClick={()=>setShowFaq(!showFaq)} className="text-[#7C3AED] dark:text-[#8B5CF6] text-[13px] font-bold">{showFaq?'Hide':'Open'}</button>}/>
          {showFaq && <div className="text-[13px] text-[#5B6472] dark:text-slate-300 space-y-2 py-2">
            <p><b className="text-[#1E1B4B] dark:text-slate-100">How do I get a roadmap?</b> Tell Hunar your goal in chat and it builds your day-by-day roadmap.</p>
            <p><b className="text-[#1E1B4B] dark:text-slate-100">Where are my chats?</b> Use the Chats button on Home before chatting, or the history button while chatting.</p>
            <p><b className="text-[#1E1B4B] dark:text-slate-100">Still stuck?</b> Contact Customer Service above.</p>
          </div>}
          <Row title="About Hunar" sub="Version 1.0"/>
        </Card>
        <div className="flex gap-3 md:col-span-2">
          <button onClick={()=>{ clearAuth(); nav('/login') }} className="flex-1 bg-[#DDD6FE] dark:bg-[#6D28D9]/50 border border-[#A78BFA] dark:border-[#8B5CF6]/60 text-[#4C1D95] dark:text-violet-100 hover:bg-[#CFC4FE] dark:hover:bg-[#6D28D9]/70 shadow-sm shadow-violet-300/50 font-bold py-3 rounded-full text-sm transition">Log out</button>
          <button onClick={async()=>{ if(confirmDel){ try{ await api.deleteMyAccount(); }catch(e){} clearAuth(); nav('/login') } else { setConfirmDel(true); setTimeout(()=>setConfirmDel(false),4000) } }} className="flex-1 bg-red-50 dark:bg-red-900/20 border border-red-200 dark:border-red-900/40 text-red-600 dark:text-red-300 hover:bg-red-100 dark:hover:bg-red-900/30 font-bold py-3 rounded-full text-sm transition">{confirmDel?'Tap again to confirm delete':'Delete account'}</button>
        </div>
    </div>
  </div>
}
