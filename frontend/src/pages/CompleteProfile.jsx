import { useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import api from '../api';
import I from '../components/icons';

/** Chip group with a manual-write option: besides the predefined chips the
user can type their own value and add it as a chip. Custom values are part
of the saved profile, not just shown in the UI. */
function ChipGroup({label,options,value,onChange,multi}){
  const [custom,setCustom]=useState('');
  const [showCustom,setShowCustom]=useState(false);
  const [extra,setExtra]=useState([]);
  const all=[...options,...extra.filter(o=>!options.includes(o))];
  const toggle=(o)=>{ if(multi){ onChange(value.includes(o)?value.filter(x=>x!==o):[...value,o]) } else onChange(o) };
  const active=(o)=> multi? value.includes(o) : value===o;
  const addCustom=()=>{
    const v=custom.trim();
    if(!v) return;
    if(!all.includes(v)) setExtra(x=>[...x,v]);
    if(multi){ if(!value.includes(v)) onChange([...value,v]) }
    else onChange(v);
    setCustom(''); setShowCustom(false);
  };
  return <div className="mt-5"><p className="text-xs font-extrabold tracking-wider text-[#5B6472] dark:text-slate-400">{label}</p>
    <div className="flex flex-wrap gap-2 mt-2">{all.map(o=><button key={o} type="button" onClick={()=>toggle(o)} className={"px-3.5 py-2 rounded-full text-[13px] font-bold border "+(active(o)?'bg-[#7C3AED] text-white border-[#7C3AED]':'bg-white dark:bg-[#151522] border-[#DDD6FE] dark:border-[#262640] text-[#5B6472] dark:text-slate-300')}>{o}</button>)}
      {!showCustom
        ? <button type="button" onClick={()=>setShowCustom(true)} className="px-3.5 py-2 rounded-full text-[13px] font-bold border border-dashed border-[#7C3AED] text-[#7C3AED] dark:text-[#8B5CF6]">+ Add your own</button>
        : <span className="flex items-center gap-1.5">
            <input value={custom} onChange={e=>setCustom(e.target.value)} onKeyDown={e=>{ if(e.key==='Enter'){ e.preventDefault(); addCustom() } }} placeholder="Type your own…" className="w-36 border border-[#7C3AED] bg-white dark:bg-[#0A0A14] rounded-full px-3.5 py-2 text-[13px] font-bold"/>
            <button type="button" onClick={addCustom} className="px-3.5 py-2 rounded-full text-[13px] font-bold bg-[#7C3AED] text-white">Add</button>
          </span>}
    </div></div>
}

// Equal attractive box, same pattern as Profile/Settings cards: icon chip +
// title, fields, then a lavender summary strip with the REAL current state.
function Card({title,icon,summary,children}){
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
  </section>
}
function Tiles({items}){
  return <div className="grid grid-cols-2 gap-2.5 mt-4">{items.map(([k,v])=>
    <div key={k} className="bg-[#F5F3FF] dark:bg-white/5 border border-[#EDE9FE] dark:border-[#262640] rounded-xl px-3.5 py-3">
      <p className="text-[10.5px] font-extrabold tracking-wider text-[#7C3AED] dark:text-[#8B5CF6]">{k}</p>
      <p className="text-[13px] font-bold mt-0.5 truncate">{v}</p>
    </div>)}</div>
}

export default function CompleteProfile(){
  const nav=useNavigate(); const [mode,setMode]=useState('myself');
  const [name,setName]=useState(''); const [goal,setGoal]=useState('');
  const [level,setLevel]=useState(''); const [time,setTime]=useState('');
  const [skills,setSkills]=useState([]); const [finish,setFinish]=useState('');
  const [style,setStyle]=useState(''); const [lang,setLang]=useState('');
  const [interests,setInterests]=useState([]); const [exp,setExp]=useState('');
  const [err,setErr]=useState(''); const [busy,setBusy]=useState(false);
  useEffect(()=>{ api.getProfile().then(d=>{ if(!d || !d.goal) return;
    if(d.name) setName(d.name); if(d.goal) setGoal(d.goal);
    if(d.level) setLevel(d.level); if(d.time_per_day) setTime(d.time_per_day);
    if(Array.isArray(d.skills)) setSkills(d.skills);
    if(d.duration) setFinish(d.duration);
    if(d.learning_style) setStyle(d.learning_style);
    if(d.language) setLang(d.language);
    if(Array.isArray(d.interests)) setInterests(d.interests);
    if(d.experience) setExp(d.experience);
  }).catch(()=>{}) },[]);
  const submit=async(e)=>{ e.preventDefault(); setBusy(true); setErr('');
    try{ await api.saveProfile({name,goal,level,skills,time_per_day:time,duration:finish,learning_style:style,language:lang,interests,experience:exp});
      try{ await api.generateRoadmap(goal); nav('/roadmap') }
      catch(e3){ nav('/') } }
    catch(e2){ setErr(e2.network?'Backend is not reachable — your profile was not saved yet.':(e2.message||'Could not save profile')) }
    finally{ setBusy(false) } };
  const filled=[name,goal,level,time,finish,style,lang].filter(Boolean).length + (skills.length?1:0) + (interests.length?1:0);
  return <div className="w-full max-w-[1100px] mx-auto px-4 md:px-6 py-5 md:py-6">
    <div className="bg-white dark:bg-[#151522] border border-[#DDD6FE] dark:border-[#262640] border-l-4 border-l-[#5B21B6] rounded-2xl px-3 md:px-4 py-2.5 md:py-3.5 shadow-sm flex flex-wrap items-center gap-x-3 gap-y-2 mb-4 md:mb-6">
      <img src="/assets/hunar-logo-symbol.png" alt="" className="w-7 h-7 md:w-10 md:h-10 object-contain shrink-0"/>
      <div className="flex-1 min-w-0"><h1 className="text-[16px] md:text-[22px] font-extrabold leading-tight truncate">Edit Profile</h1>
        <p className="text-xs md:text-[13px] text-[#5B6472] dark:text-slate-400 truncate">Complete your profile · {filled} of 9 details filled</p></div>
      <span className="shrink-0 bg-[#EDE9FE] dark:bg-[#2E1065] text-[#7C3AED] dark:text-[#8B5CF6] text-[12px] font-extrabold rounded-full px-3 py-1.5">Step 1 of 2</span>
    </div>
    <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 md:gap-4">
      <button onClick={()=>setMode('myself')} className={"rounded-2xl p-4 text-left border-2 font-bold flex items-center gap-2.5 hunar-card "+(mode==='myself'?'border-[#7C3AED] bg-white dark:bg-[#151522]':'border-[#DDD6FE] dark:border-[#262640] bg-white/60 dark:bg-[#151522]/60')}>
        <span className="w-9 h-9 rounded-xl bg-[#EDE9FE] dark:bg-[#2E1065] text-[#7C3AED] dark:text-[#8B5CF6] flex items-center justify-center shrink-0">{I.edit({width:17,height:17})}</span>
        <span>Fill it myself<span className="block text-xs font-semibold text-[#5B6472] dark:text-slate-400 mt-0.5">Choose everything below, then save</span></span>
      </button>
      <Link to="/" className="rounded-2xl p-4 text-left border-2 border-[#DDD6FE] dark:border-[#262640] bg-white/60 dark:bg-[#151522]/60 font-bold hover:border-[#7C3AED] flex items-center gap-2.5 hunar-card">
        <span className="w-9 h-9 rounded-xl bg-[#EDE9FE] dark:bg-[#2E1065] text-[#7C3AED] dark:text-[#8B5CF6] flex items-center justify-center shrink-0">{I.messageCircle({width:17,height:17})}</span>
        <span>Let Hunar ask me in chat →<span className="block text-xs font-semibold text-[#5B6472] dark:text-slate-400 mt-0.5">Answer questions in chat instead</span></span>
      </Link>
    </div>
    <form onSubmit={submit} className="mt-4 md:mt-6">
      <div className="grid md:grid-cols-2 gap-4 md:gap-6 md:items-stretch">
        <Card title="YOUR DETAILS" icon={I.user({width:18,height:18})} summary={goal?("Goal: "+goal+(level?" · "+level:"")):"Your name and goal build your roadmap"}>
          <label className="block text-sm font-bold mt-3 mb-1.5">Your name</label>
          <input value={name} onChange={e=>setName(e.target.value)} required placeholder="Enter your name" className="w-full border border-[#DDD6FE] dark:border-[#262640] bg-white dark:bg-[#0A0A14] rounded-xl px-4 py-3 text-[15px]"/>
          <label className="block text-sm font-bold mt-4 mb-1.5">I want to become a...</label>
          <input value={goal} onChange={e=>setGoal(e.target.value)} required placeholder="Enter your goal" className="w-full border border-[#DDD6FE] dark:border-[#262640] bg-white dark:bg-[#0A0A14] rounded-xl px-4 py-3 text-[15px]"/>
          <ChipGroup label="YOUR LEVEL" options={['Beginner','Intermediate','Advanced']} value={level} onChange={setLevel}/>
          <ChipGroup label="TIME EVERY DAY" options={['1 hour','2 hours','3 hours','4+ hours']} value={time} onChange={setTime}/>
        </Card>
        <Card title="LEARNING PLAN" icon={I.roadmap({width:18,height:18})} summary={(finish||'Timeline not set')+" · "+(style||'Style not set')+" · "+(lang||'Language not set')}>
          <ChipGroup label="FINISH IN" options={['1 month','2 months','3 months','6 months']} value={finish} onChange={setFinish}/>
          <ChipGroup label="HOW DO YOU LIKE TO LEARN?" options={['Videos','Reading','Practice & projects']} value={style} onChange={setStyle}/>
          <ChipGroup label="LANGUAGE" options={['English','Urdu','Both']} value={lang} onChange={setLang}/>
          <Tiles items={[['EVERY DAY',time||'Not set yet'],['FINISH IN',finish||'Not set yet']]}/>
        </Card>
        <Card title="SKILLS & INTERESTS" icon={I.sparkles({width:18,height:18})} summary={skills.length+" skill"+(skills.length===1?"":"s")+" · "+interests.length+" interest"+(interests.length===1?"":"s")+" selected"}>
          <ChipGroup label="SKILLS YOU ALREADY HAVE" options={['HTML','CSS','Python','JavaScript','None yet']} value={skills} onChange={setSkills} multi/>
          <ChipGroup label="INTERESTS" options={['Web Development','Python','UI Design','Freelancing']} value={interests} onChange={setInterests} multi/>
          <Tiles items={[['SKILLS',skills.length?skills.join(', '):'None selected'],['INTERESTS',interests.length?interests.join(', '):'None selected']]}/>
        </Card>
        <Card title="YOUR EXPERIENCE" icon={I.reports({width:18,height:18})} summary={exp.trim()?"Experience added — your roadmap will skip what you know":"Optional — tell Hunar what you have tried before"}>
          <label className="block text-sm font-bold mt-3 mb-1.5">Your experience so far... (optional)</label>
          <textarea value={exp} onChange={e=>setExp(e.target.value)} rows={4} placeholder="Tell us what you have tried before..." className="w-full border border-[#DDD6FE] dark:border-[#262640] bg-white dark:bg-[#0A0A14] rounded-xl p-3 text-sm"/>
          <div className="mt-4 space-y-2">{['Your roadmap is built from these details','You can change them any time from here','Nothing is shared — it stays on your account'].map(t=>
            <p key={t} className="flex items-center gap-2 text-[13px] font-semibold text-[#5B6472] dark:text-slate-300"><span className="text-[#7C3AED] dark:text-[#8B5CF6] shrink-0">{I.check({width:15,height:15})}</span>{t}</p>)}</div>
        </Card>
      </div>
      {err && <p className="text-red-600 text-sm font-semibold mt-4">{err}</p>}
      <button disabled={busy} className="w-full mt-4 md:mt-6 bg-[#7C3AED] text-white font-bold py-3.5 rounded-full disabled:opacity-60 hover:bg-[#6D28D9] transition">Save profile &amp; build my roadmap →</button>
    </form>
  </div>
}
