import { useEffect, useState } from 'react';
import api from '../../api';
export default function AdminProviders(){
  const [p,setP]=useState({provider:'Groq',model:'openai/gpt-oss-120b',key_set:true}); const [offline,setOffline]=useState(false);
  const [result,setResult]=useState(null); const [busy,setBusy]=useState(false);
  useEffect(()=>{ api.adminProviders().then(setP).catch(()=>setOffline(true)) },[]);
  const test=async()=>{ setBusy(true); setResult(null);
    try{ const r=await api.adminTestProvider(); setResult(r) }catch(e){ setResult({ok:false,error:e.network?'Backend not reachable':(e.message||'Test failed')}) }
    finally{ setBusy(false) } };
  return <div className="w-full max-w-[780px] mx-auto px-4 md:px-6 py-5 md:py-6">
    <p className="text-[11.5px] font-extrabold tracking-[.12em] text-[#7C3AED] dark:text-[#8B5CF6]">ADMIN · LLM</p>
    <h1 className="text-[26px] font-extrabold mt-1">Providers</h1>
    {offline && <p className="text-xs text-amber-600 font-semibold mt-1">Backend not reachable — showing the configured defaults.</p>}
    <div className="bg-white dark:bg-[#151522] border border-[#DDD6FE] dark:border-[#262640] rounded-2xl p-5 mt-4 shadow-sm">
      <div className="space-y-3 text-sm">
        <div className="flex justify-between gap-4 py-2 border-b border-[#EDE9FE] dark:border-white/5"><span className="text-[#5B6472] dark:text-slate-400">Active provider</span><b>{p.provider||'Groq'}</b></div>
        <div className="flex justify-between gap-4 py-2 border-b border-[#EDE9FE] dark:border-white/5"><span className="text-[#5B6472] dark:text-slate-400">Model</span><b>{p.model||'openai/gpt-oss-120b'}</b></div>
        <div className="flex justify-between gap-4 py-2"><span className="text-[#5B6472] dark:text-slate-400">API key status</span><b className={p.key_set?'text-green-600':'text-red-600'}>{p.key_set?'Set':'Not set'}</b></div>
      </div>
      <p className="text-[13px] text-[#5B6472] dark:text-slate-400 mt-3 bg-[#F5F3FF] dark:bg-white/5 rounded-xl p-3">The key comes from the <code className="font-mono font-bold text-[#1E1B4B] dark:text-slate-100">GROQ_API_KEY</code> environment variable on the server. Key values are never displayed in this panel, and there is no key entry field in the UI for v1 — rotate the key in the server environment instead.</p>
      <button onClick={test} disabled={busy} className="mt-4 bg-[#7C3AED] text-white font-bold px-6 py-3 rounded-full text-sm disabled:opacity-60">{busy?'Testing…':'Test connection'}</button>
      {result && <div className={"mt-3 rounded-xl p-3.5 text-sm font-semibold "+(result.ok?'bg-green-50 dark:bg-green-900/20 text-green-700 dark:text-green-300':'bg-red-50 dark:bg-red-900/20 text-red-700 dark:text-red-300')}>
        {result.ok ? `Connection OK — latency ${result.latency_ms ?? '?'} ms` : `Connection failed — ${result.error||'unknown error'}`}</div>}
    </div>
  </div>
}
