import { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import api from '../api';
function ChipGroup({label,options,value,onChange,multi}){
  const toggle=(o)=>{ if(multi){ onChange(value.includes(o)?value.filter(x=>x!==o):[...value,o]) } else onChange(o) };
  const active=(o)=> multi? value.includes(o) : value===o;
  return <div className="mt-5"><p className="text-xs font-extrabold tracking-wider text-[#5B6472] dark:text-slate-400">{label}</p>
    <div className="flex flex-wrap gap-2 mt-2">{options.map(o=><button key={o} type="button" onClick={()=>toggle(o)} className={"px-3.5 py-2 rounded-full text-[13px] font-bold border "+(active(o)?'bg-[#7C3AED] text-white border-[#7C3AED]':'bg-white dark:bg-[#151522] border-[#DDD6FE] dark:border-[#262640] text-[#5B6472] dark:text-slate-300')}>{o}</button>)}</div></div>
}
export default function CompleteProfile(){
  const nav=useNavigate(); const [mode,setMode]=useState('myself');
  const [name,setName]=useState(''); const [goal,setGoal]=useState('Web Developer');
  const [level,setLevel]=useState('Beginner'); const [time,setTime]=useState('2 hours');
  const [skills,setSkills]=useState([]); const [finish,setFinish]=useState('2 months');
  const [style,setStyle]=useState('Videos'); const [lang,setLang]=useState('English');
  const [interests,setInterests]=useState(['Web Development']); const [exp,setExp]=useState('');
  const [err,setErr]=useState(''); const [busy,setBusy]=useState(false);
  const submit=async(e)=>{ e.preventDefault(); setBusy(true); setErr('');
    try{ await api.saveProfile({name,goal,level,skills,time_per_day:time,duration:finish,learning_style:style,language:lang,interests,experience:exp}); nav('/') }
    catch(e2){ setErr(e2.network?'Backend is not reachable — your profile was not saved yet.':(e2.message||'Could not save profile')) }
    finally{ setBusy(false) } };
  return <div className="w-full max-w-[780px] mx-auto px-4 md:px-6 py-5 md:py-6">
    <p className="text-[11.5px] font-extrabold tracking-[.12em] text-[#7C3AED] dark:text-[#8B5CF6]">GETTING STARTED · STEP 1 OF 2</p>
    <h1 className="text-[26px] font-extrabold mt-1">Complete your profile</h1>
    <p className="text-sm text-[#5B6472] dark:text-slate-400 mt-1">Fill in everything your roadmap needs — or let Hunar ask you in chat.</p>
    <div className="grid grid-cols-2 gap-3 mt-4">
      <button onClick={()=>setMode('myself')} className={"rounded-2xl p-4 text-left border-2 font-bold "+(mode==='myself'?'border-[#7C3AED] bg-white dark:bg-[#151522]':'border-[#DDD6FE] dark:border-[#262640] bg-white/60 dark:bg-[#151522]/60')}>Fill it myself</button>
      <Link to="/" className="rounded-2xl p-4 text-left border-2 border-[#DDD6FE] dark:border-[#262640] bg-white/60 dark:bg-[#151522]/60 font-bold hover:border-[#7C3AED]">Let Hunar ask me in chat →</Link>
    </div>
    <form onSubmit={submit} className="bg-white dark:bg-[#151522] border border-[#DDD6FE] dark:border-[#262640] rounded-2xl p-5 mt-4 shadow-sm">
      <p className="text-xs font-extrabold tracking-wider text-[#7C3AED] dark:text-[#8B5CF6]">YOUR DETAILS</p>
      <label className="block text-sm font-bold mt-3 mb-1.5">Your name</label>
      <input value={name} onChange={e=>setName(e.target.value)} required placeholder="Muhammad" className="w-full border border-[#DDD6FE] dark:border-[#262640] bg-white dark:bg-[#0A0A14] rounded-xl px-4 py-3 text-[15px]"/>
      <label className="block text-sm font-bold mt-4 mb-1.5">I want to become a...</label>
      <input value={goal} onChange={e=>setGoal(e.target.value)} required placeholder="Web Developer" className="w-full border border-[#DDD6FE] dark:border-[#262640] bg-white dark:bg-[#0A0A14] rounded-xl px-4 py-3 text-[15px]"/>
      <ChipGroup label="YOUR LEVEL" options={['Beginner','Intermediate','Advanced']} value={level} onChange={setLevel}/>
      <ChipGroup label="TIME EVERY DAY" options={['1 hour','2 hours','3 hours','4+ hours']} value={time} onChange={setTime}/>
      <ChipGroup label="SKILLS YOU ALREADY HAVE" options={['HTML','CSS','Python','JavaScript','None yet']} value={skills} onChange={setSkills} multi/>
      <ChipGroup label="FINISH IN" options={['1 month','2 months','3 months','6 months']} value={finish} onChange={setFinish}/>
      <ChipGroup label="HOW DO YOU LIKE TO LEARN?" options={['Videos','Reading','Practice & projects']} value={style} onChange={setStyle}/>
      <ChipGroup label="LANGUAGE" options={['English','Urdu','Both']} value={lang} onChange={setLang}/>
      <ChipGroup label="INTERESTS" options={['Web Development','Python','UI Design','Freelancing']} value={interests} onChange={setInterests} multi/>
      <label className="block text-sm font-bold mt-5 mb-1.5">Your experience so far... (optional)</label>
      <textarea value={exp} onChange={e=>setExp(e.target.value)} rows={3} placeholder="Tell us what you have tried before..." className="w-full border border-[#DDD6FE] dark:border-[#262640] bg-white dark:bg-[#0A0A14] rounded-xl p-3 text-sm"/>
      {err && <p className="text-red-600 text-sm font-semibold mt-3">{err}</p>}
      <button disabled={busy} className="w-full mt-5 bg-[#7C3AED] text-white font-bold py-3.5 rounded-full disabled:opacity-60">Save profile &amp; build my roadmap →</button>
    </form>
  </div>
}
