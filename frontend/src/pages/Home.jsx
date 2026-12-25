import { useEffect, useLayoutEffect, useRef, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import api, { getToken, getUser } from '../api';
import I from '../components/icons';
import ProviderLogo from '../components/ProviderLogo';
import { useSettings } from '../theme';

const ROTATING=['Building your day-by-day plan…','Picking the best videos for you…','Lining up your first week…','Checking the links still work…','Almost there — your roadmap is taking shape…'];
// Same explicit phrases as the backend router: only these start a roadmap.
// Anything else gets a plain "typing" indicator while it waits.
const ROADMAP_REQ=/(build|create|make|generate|change|switch|update)\s+(my\s+|a\s+|the\s+)?roadmap|roadmap\s+(banao|bana|change|badlo|badal)|banao\s+roadmap|new roadmap|another roadmap|banna chahta|banna chahti|ban.na hai|mera goal change/i;
const isRoadmapRequest=(t)=>ROADMAP_REQ.test(t||'');
const SUGGESTIONS=[{label:'Web Developer',prompt:'Become a Web Developer',icon:'code'},{label:'Python in 3 months',prompt:'Learn Python in 3 months',icon:'library'},{label:'Data Analyst',prompt:'Data Analyst roadmap',icon:'reports'},{label:'UI/UX Designer',prompt:'UI/UX Designer roadmap',icon:'palette'}];
const WEEK=['Mon','Tue','Wed','Thu','Fri','Sat','Sun'];
// The thread the user was last chatting in, so returning to Home restores
// THAT thread — not just the most recent one.
const ACTIVE_THREAD_KEY='hunar_active_thread';
const CHAT_SCROLL_KEY='hunar_chat_scroll';
// "26 Nov 2026 · Thu" — readable date and weekday for each chat.
const formatThreadDate=(iso)=>{ try{ const d=new Date(iso); if(isNaN(d)) return ''; return d.toLocaleDateString('en-GB',{day:'numeric',month:'short',year:'numeric'})+' · '+d.toLocaleDateString('en-GB',{weekday:'short'}); }catch(e){ return '' } };

export default function Home(){
  // A guest has no token: the Home page is public for them (welcome only,
  // no personal data), and any use of a feature shows the login prompt.
  const isGuest=!getToken(); const [settings]=useSettings(); const showSuggestions=settings.suggest!==false;
  const user=getUser(); const name=user ? (user.name||'there').split(' ')[0] : '';
  const [msgs,setMsgs]=useState([]); const [input,setInput]=useState('');
  // Synchronous mirror of the typing box: rapid stop -> tap must read the
  // LATEST box text (incl. words just committed by stopVoice), never a
  // stale render-state value that would lose or duplicate words.
  const inputValueRef=useRef('');
  const setInputText=(v)=>{ inputValueRef.current=v; setInput(v); };
  const [generating,setGenerating]=useState(false); const [buildingRoadmap,setBuildingRoadmap]=useState(false); const [rot,setRot]=useState(0);
  const [engaging,setEngaging]=useState([]); const [roadmapReady,setRoadmapReady]=useState(null);
  const [historyOpen,setHistoryOpen]=useState(false); const [threads,setThreads]=useState([]);
  const [threadId,setThreadId]=useState(null);
  // Login/register prompt shown when a guest tries to use a feature.
  const [showAuthPrompt,setShowAuthPrompt]=useState(false);
  const [profile,setProfile]=useState(null); const [progress,setProgress]=useState(null);
  const [roadmap,setRoadmap]=useState(null); const [todayTask,setTodayTask]=useState(null);
  const [error,setError]=useState(''); const bottomRef=useRef(null); const restoredScrollRef=useRef(false); const nav=useNavigate(); const inputRef=useRef(null);
  // Message actions: a small 3-dots (⋯) button under each message;
  // clicking it opens a Copy / Reply menu (like ChatGPT / Muse).
  const [copiedIdx,setCopiedIdx]=useState(null); const [menuMsg,setMenuMsg]=useState(null); const [replyTo,setReplyTo]=useState(null);
  // Outside click / Esc closes the 3-dots menu.
  useEffect(()=>{ if(menuMsg===null) return; const h=()=>setMenuMsg(null); const k=(e)=>{ if(e.key==='Escape') setMenuMsg(null); }; document.addEventListener('mousedown',h); document.addEventListener('touchstart',h); document.addEventListener('keydown',k); return ()=>{ document.removeEventListener('mousedown',h); document.removeEventListener('touchstart',h); document.removeEventListener('keydown',k); } },[menuMsg]);
  // "Your profile is ready" card: shown ONLY in the session where the
  // profile was just completed (the turn that finishes it). It never
  // reappears on later visits — the profile is edited on the Profile page.
  const [showProfileCard,setShowProfileCard]=useState(false);
  // History actions: delete (with confirmation) and rename (inline edit).
  const [plusOpen,setPlusOpen]=useState(false); const fileRef=useRef(null); const picRef=useRef(null);
  // Model switcher: only admin-added/configured models from the backend.
  const [modelOpen,setModelOpen]=useState(false); const [models,setModels]=useState([]);
  const [providerId,setProviderId]=useState(()=>{ try{ return localStorage.getItem('hunar_provider_id')||null }catch(e){ return null } });
  const plusRef=useRef(null); const modelRef=useRef(null);
  // Outside click closes the plus/model popups (never left stuck open).
  useEffect(()=>{ if(!plusOpen&&!modelOpen) return; const h=(e)=>{ if(plusOpen&&plusRef.current&&!plusRef.current.contains(e.target)) setPlusOpen(false); if(modelOpen&&modelRef.current&&!modelRef.current.contains(e.target)) setModelOpen(false); }; document.addEventListener('mousedown',h); document.addEventListener('touchstart',h); return ()=>{ document.removeEventListener('mousedown',h); document.removeEventListener('touchstart',h); } },[plusOpen,modelOpen]);
  useEffect(()=>{ if(!plusOpen&&!modelOpen&&!historyOpen&&!showAuthPrompt) return;
    const h=(e)=>{ if(e.key==='Escape'){ setPlusOpen(false); setModelOpen(false); setHistoryOpen(false); setShowAuthPrompt(false); } };
    document.addEventListener('keydown',h); return ()=>document.removeEventListener('keydown',h) },[plusOpen,modelOpen,historyOpen,showAuthPrompt]);
  useEffect(()=>{ if(isGuest) return; api.chatModels().then(d=>{ const list=d.models||[]; setModels(list);
    setProviderId(prev=>{ if(prev&&list.some(m=>m.id===prev)) return prev; const act=list.find(m=>m.is_active)||list[0]; return act?act.id:null; }); }).catch(()=>{}); },[]);
  const pickModel=(id)=>{ setProviderId(id); setModelOpen(false); try{ localStorage.setItem('hunar_provider_id',id); }catch(e){} };
  const [listening,setListening]=useState(false); const recogRef=useRef(null); const listeningRef=useRef(false);
  const setMic=(v)=>{ listeningRef.current=v; setListening(v); };
  // Voice session state (like the Muse app): listening continues until
  // the USER taps stop — silence never ends it. The browser recogniser
  // stops on its own after a pause, so it is auto-restarted while the
  // user still wants to listen, and every new segment APPENDS to the
  // text already in the box. Stopping and tapping the mic again (before
  // sending) continues the same prompt where it was left; sending is
  // what starts a fresh prompt.
  const voiceWantRef=useRef(false);       // user intent: keep listening
  const voiceBaseRef=useRef('');          // box text before this mic session
  const voiceCommittedRef=useRef('');     // final text from earlier recogniser runs in this session
  const voiceInstanceFinalRef=useRef(''); // final text from the current recogniser run
  const voiceInterimRef=useRef('');       // latest interim words of the current run
  const voiceSkipRef=useRef(0);           // results to ignore after a manual edit while listening
  const voiceResultCountRef=useRef(0);
  const voiceRestartTimerRef=useRef(null);
  const voiceWatchdogRef=useRef(null);   // restarts a recogniser that never starts / hangs
  const voiceStartedRef=useRef(false);   // current run's onstart has fired
  const voiceInstantEndsRef=useRef(0);   // consecutive runs that died instantly, hearing nothing
  const voiceFailRef=useRef(0);
  const voiceSessionRef=useRef(0);       // increments per mic session; late results from an old session are ignored
  const voiceDiscardRef=useRef(false); // true after send: late transcript must not refill the box
  const voiceRunRef=useRef(0);           // increments per recogniser run; stale onend/onerror are ignored
  const voiceEndingRef=useRef(null);     // recogniser still shutting down after a manual stop
  const voicePendingStartRef=useRef(null); // start queued until the old recogniser has fully ended
  const voiceEndTimerRef=useRef(null);
  const stopVoice=(discard=false)=>{ voiceWantRef.current=false; voicePendingStartRef.current=null; if(discard) voiceDiscardRef.current=true;
    // Commit everything heard so far into the typing box right now:
    // Android frequently delivers no final result after stop(), so
    // waiting for onend/onresult would lose the transcript entirely.
    if(!discard){
      const heard=[voiceBaseRef.current,voiceCommittedRef.current,voiceInstanceFinalRef.current,voiceInterimRef.current]
        .map(s=>(s||'').trim()).filter(Boolean).join(' ');
      if(heard) setInputText(heard.charAt(0).toUpperCase()+heard.slice(1));
    }
    if(voiceRestartTimerRef.current){ clearTimeout(voiceRestartTimerRef.current); voiceRestartTimerRef.current=null; }
    if(voiceWatchdogRef.current){ clearTimeout(voiceWatchdogRef.current); voiceWatchdogRef.current=null; }
    voiceStartedRef.current=false;
    const r=recogRef.current; recogRef.current=null; voiceRunRef.current+=1; setMic(false);
    if(r){
      // The old recogniser takes a moment to actually end. Starting a new
      // one before that (stop -> tap mic again quickly) makes Android
      // Chrome hand back a dead recogniser that never records — the
      // "second prompt sometimes does not record" bug. Track the ending
      // recogniser so the next start queues behind its onend instead.
      voiceEndingRef.current=r;
      r.onerror=null; r.onstart=null;
      r.onend=()=>{ if(voiceEndingRef.current!==r) return; voiceEndingRef.current=null;
        if(voiceEndTimerRef.current){ clearTimeout(voiceEndTimerRef.current); voiceEndTimerRef.current=null; }
        const pending=voicePendingStartRef.current; voicePendingStartRef.current=null; if(pending) pending(); };
      // If onend never arrives, a stale "ending" recogniser must not
      // block or delay the next tap: clear it (and run any queued start)
      // after a short fallback.
      if(voiceEndTimerRef.current) clearTimeout(voiceEndTimerRef.current);
      voiceEndTimerRef.current=setTimeout(()=>{ voiceEndTimerRef.current=null; if(voiceEndingRef.current!==r) return; voiceEndingRef.current=null;
        const pending=voicePendingStartRef.current; voicePendingStartRef.current=null; if(pending) pending(); },600);
      try{ r.stop(); }catch(e){ try{ r.abort(); }catch(err){} }
    } };
  useEffect(()=>()=>{ voiceWantRef.current=false; voicePendingStartRef.current=null;
    if(voiceRestartTimerRef.current) clearTimeout(voiceRestartTimerRef.current);
    if(voiceWatchdogRef.current) clearTimeout(voiceWatchdogRef.current);
    if(voiceEndTimerRef.current) clearTimeout(voiceEndTimerRef.current);
    try{ recogRef.current?.abort(); }catch(e){} },[]);
  const [deletingId,setDeletingId]=useState(null);
  const [renamingId,setRenamingId]=useState(null); const [renameValue,setRenameValue]=useState('');

  const openThread=async(id,restoreScroll=false)=>{
    try{
      const t=await api.getChatThread(id);
      const list=(t.messages||[]).map(m=>{ const q=/^Replying to "([\s\S]*?)":\n\n([\s\S]*)$/.exec(m.content||''); return q?{role:m.role,text:q[2],quote:q[1],meta:m.meta||{}}:{role:m.role,text:m.content,meta:m.meta||{}}; });
      restoredScrollRef.current=false; if(!restoreScroll){ try{ sessionStorage.removeItem(CHAT_SCROLL_KEY); }catch(e){} } setMsgs(list); setThreadId(t.id); setEngaging([]); setError(''); setShowProfileCard(false);
      try{ localStorage.setItem(ACTIVE_THREAD_KEY,String(t.id)); }catch(e){}
      const rm=[...list].reverse().find(m=>m.role==='agent'&&m.meta&&m.meta.roadmap_ready);
      setRoadmapReady(rm?(rm.meta.roadmap_slug||'web-developer'):null);
      return true;
    }catch(e){ /* keep the current view when a thread cannot be loaded */ return false; }
  };
  const refreshThreads=()=>api.listChatThreads().then(d=>setThreads((d.threads||[]).filter(t=>t.message_count>0))).catch(()=>{});

  // On mount, restore the thread the user was last in (stored locally).
  // If that thread is gone, fall back to the most recent thread with
  // messages. Returning to Home therefore shows the SAME chat.
  // A guest makes NO API calls here — the welcome page is public.
  useEffect(()=>{ if(isGuest) return; api.getProfile().then(setProfile).catch(()=>{}); api.getProgress().then(setProgress).catch(()=>{}); api.getRoadmap().then(d=>setRoadmap(d.roadmap||null)).catch(()=>{}); api.getTasksToday().then(setTodayTask).catch(()=>{});
    api.listChatThreads().then(async d=>{ const all=d.threads||[]; const list=all.filter(t=>t.message_count>0); setThreads(list);
      let active=null; try{ active=parseInt(localStorage.getItem(ACTIVE_THREAD_KEY)||'',10)||null; }catch(e){}
      // The chat the user last chose stays open — including a brand-new
      // empty chat. Never jump back to an old chat on return.
      if(active && all.some(t=>t.id===active)){ await openThread(active,true); return; }
      if(list.length>0) await openThread(list[0].id,true); }).catch(()=>{}) },[]);
  useEffect(()=>{ if(generating){ const t=setInterval(()=>setRot(r=>(r+1)%ROTATING.length),2600); return ()=>clearInterval(t) } },[generating]);
  // Chat scroll: returning to Home (or opening a thread) jumps INSTANTLY
  // to where the user left the chat — saved scroll position, else the
  // latest message — never a slow smooth-scroll from the top. Smooth
  // scrolling is only for new messages while already on the page.
  useLayoutEffect(()=>{
    if(!msgs.length) return;
    const main=bottomRef.current?.closest('main');
    if(!restoredScrollRef.current){
      restoredScrollRef.current=true;
      let saved=null; try{ saved=sessionStorage.getItem(CHAT_SCROLL_KEY); }catch(e){}
      if(main) main.scrollTop = saved!==null ? parseInt(saved,10)||0 : main.scrollHeight;
      else bottomRef.current?.scrollIntoView();
      return;
    }
    bottomRef.current?.scrollIntoView({behavior:'smooth'});
  },[msgs,generating]);
  // Remember the chat scroll position so leaving and coming back lands
  // exactly where the user stopped reading.
  useEffect(()=>{
    const main=document.querySelector('main'); if(!main) return;
    const save=()=>{ if(!restoredScrollRef.current) return; try{ sessionStorage.setItem(CHAT_SCROLL_KEY,String(main.scrollTop)); }catch(e){} };
    main.addEventListener('scroll',save,{passive:true});
    return ()=>{ main.removeEventListener('scroll',save); };
  },[]);
  const chatting = msgs.length>0;
  const goalLine = profile?.goal ? `${profile.goal} · ${profile.level||'Beginner'} · ${profile.duration||'2 months'}` : 'No goal set yet';
  const profileComplete = !!(profile && profile.goal && profile.level && profile.time_per_day && profile.duration);
  // Real progress values only — nothing is shown until the API answers.
  const fmtMinutes=(m)=>{ m=Math.round(m||0); if(m<=0) return '0m'; const h=Math.floor(m/60); const r=m%60; return h? (r? `${h}h ${r}m` : `${h}h`) : `${r}m` };
  const todayIdx=(new Date().getDay()+6)%7; // Monday-first index of today
  const weekDays=progress?.week_days||[];
  const curDay=progress?.current_day||todayTask?.day||1;
  const totalDays=progress?.total_days||roadmap?.total_days||0;
  const todayDone=progress?.today_done||0; const todayTotal=progress?.today_total||0;
  const todayPct=todayTotal? Math.round(todayDone/todayTotal*100) : 0;

  const send=async(text)=>{
    // A guest cannot chat: show the login/register prompt instead. No API
    // call is made (it would 401) and the typed text stays in the input,
    // so the user can send it right after logging in.
    if(!getToken()){ setShowAuthPrompt(true); return; }
    const msg=(text||input).trim(); if(!msg||generating) return;
    stopVoice(true); // sending ends the voice prompt — the next one starts fresh
    const quote=!text&&replyTo?replyTo.text:null;
    setInputText(''); setReplyTo(null); setMenuMsg(null); setError(''); setRoadmapReady(null); setShowProfileCard(false);
    const wasComplete=profileComplete;
    const next=[...msgs,{role:'user',text:msg,...(quote?{quote}:{})}]; setMsgs(next);
    setGenerating(true); setBuildingRoadmap(isRoadmapRequest(msg)); const startedAt=Date.now();
    try{
      let tid=threadId;
      if(!tid){ const t=await api.createChatThread(); tid=t.id; setThreadId(tid); try{ localStorage.setItem(ACTIVE_THREAD_KEY,String(tid)); }catch(e){} }
      const d=await api.sendChatThreadMessage(tid,quote?`Replying to "${quote}":\n\n${msg}`:msg,providerId,settings.save_history!==false);
      const wait=900-(Date.now()-startedAt); if(wait>0) await new Promise(r=>setTimeout(r,wait));
      const reply=d.reply||'Got it — let me build that for you.';
      setMsgs([...next,{role:'agent',text:reply,meta:{stage:d.stage,roadmap_ready:!!d.roadmap_ready,roadmap_slug:d.roadmap_slug||null,model_label:d.model_label||null}}]);
      if(d.engaging_questions?.length) setEngaging(d.engaging_questions);
      if(d.roadmap_ready){ setRoadmapReady(d.roadmap_slug||'web-developer'); }
      // The profile card shows ONLY on the turn that completes the profile
      // (stage becomes profile_ready and it was not complete before).
      if(d.stage==='profile_ready' && !wasComplete){
        setShowProfileCard(true);
        api.getProfile().then(setProfile).catch(()=>{});
      }
      refreshThreads();
    }catch(e){
      setError(e.network?'Could not reach the server. Your message was not sent — please try again when the backend is running.':(e.message||'Something went wrong.'));
      setMsgs([...next,{role:'agent',text:'Sorry — I could not reach the server right now. Please try again in a moment.'}]);
    }finally{ setGenerating(false); setBuildingRoadmap(false) }
  };
  // Start a new chat: a NEW thread on the backend. The previous thread is
  // never deleted or cleared — it stays in "Your chats". A guest is asked
  // to log in instead (no thread can be created without an account).
  const startNew=async()=>{ if(!getToken()){ setShowAuthPrompt(true); return; } setHistoryOpen(false); setReplyTo(null); setMenuMsg(null); setMsgs([]); setRoadmapReady(null); setEngaging([]); setError(''); setThreadId(null); setShowProfileCard(false);
    try{ localStorage.removeItem(ACTIVE_THREAD_KEY); sessionStorage.removeItem(CHAT_SCROLL_KEY); }catch(e){}
    try{ const t=await api.createChatThread(); setThreadId(t.id); try{ localStorage.setItem(ACTIVE_THREAD_KEY,String(t.id)); }catch(e){} }catch(e){ /* send() creates one on demand */ } };
  // Copy a message (real clipboard, with fallback for older browsers).
  const copyMsg=async(i,text)=>{ try{ await navigator.clipboard.writeText(text); }
    catch(e){ const ta=document.createElement('textarea'); ta.value=text; document.body.appendChild(ta); ta.select(); try{ document.execCommand('copy'); }catch(err){} ta.remove(); }
    setCopiedIdx(i); setTimeout(()=>setCopiedIdx(c=>c===i?null:c),1600); };
  // Reply to a message: quote bar above the input, focus the input.
  const startReply=(m)=>{ setReplyTo({role:m.role,text:m.text}); setMenuMsg(null); setTimeout(()=>inputRef.current?.focus(),30); };
  // Plus menu upload: text files are read and sent as chat context;
  // other files are announced by name (same as the CV upload note).
  const onUpload=async(file)=>{ setPlusOpen(false); if(!file) return;
    if(/\.(txt|md|csv|json)$/i.test(file.name) && file.size<200000){
      try{ const text=(await file.text()).slice(0,4000); send('I uploaded a file: '+file.name+'\n\n'+text); return; }catch(e){}
    }
    send('I uploaded a file: '+file.name);
  };
  // Voice input: browser speech-to-text (Urdu/English). Real transcription
  // into the input box; honest message when the browser cannot do it.
  // Behaviour (like the Muse app): tap mic -> listens until the USER taps
  // stop. Pausing to think never ends it: when the browser recogniser
  // stops on silence it is restarted automatically and the new words
  // append to the same prompt. Stop, then tap mic again before sending,
  // and dictation continues where it was left. Only sending starts a
  // fresh prompt.
  const toggleMic=()=>{ if(settings.perm_mic===false){ setError('Microphone is off in Settings \u2192 Permissions. Turn it on to use voice input.'); return; }
    const SR=window.SpeechRecognition||window.webkitSpeechRecognition;
    if(!SR){ setError('Voice input is not supported in this browser. Please type your message.'); return; }
    if(voiceWantRef.current){ stopVoice(); return; } // manual stop: no error, text stays
    // NOTE: do NOT grab the mic with getUserMedia first. On Android
    // Chrome, acquiring and immediately releasing the microphone right
    // before webkitSpeechRecognition.start() races the recogniser: the
    // mic looks like it is listening but no transcript ever arrives.
    // SpeechRecognition asks for mic permission itself, inside the same
    // tap, and onerror below explains a blocked permission.
    // Whatever is already in the box is the start of this prompt — new
    // dictation appends to it instead of replacing it.
    const session=++voiceSessionRef.current;
    // Base text from the synchronous ref, not render state: on a rapid
    // stop -> tap the state may not have caught up with the words
    // stopVoice just committed, and dictation must continue exactly
    // where the prompt left off.
    voiceBaseRef.current=inputValueRef.current.trim();
    voiceCommittedRef.current=''; voiceInstanceFinalRef.current='';
    voiceSkipRef.current=0; voiceResultCountRef.current=0; voiceFailRef.current=0; voiceInstantEndsRef.current=0; voiceDiscardRef.current=false;
    // Language: English (en-US) by default. Urdu (ur-PK) ONLY when the
    // box already contains Urdu script or Roman Urdu words. A saved
    // preference / browser language must never trap English dictation
    // in ur-PK, where English words get missed or garbled.
    const romanUrdu=/\b(mujhe|mujy|mera|meri|hai|hain|karo|ker|bana|bna|chahiye|roadmap bana|seekhna|sikhna|kaise|kaisy|kya|aur|nahi|theek)\b/i;
    let lang=/[\u0600-\u06FF]/.test(voiceBaseRef.current)||romanUrdu.test(voiceBaseRef.current)?'ur-PK':'en-US';
    const toRoman=(t)=>{ if(!/[\u0600-\u06FF]/.test(t)) return t;
      const words={'مجھے':'mujhe','میرا':'mera','میری':'meri','ہے':'hai','ہیں':'hain','کرو':'karo','بناؤ':'banao','بنا':'bana','چاہیے':'chahiye','روڈ':'road','میپ':'map','سیکھنا':'seekhna','کیسے':'kaise','کیا':'kya','اور':'aur','نہیں':'nahi','ٹھیک':'theek','میں':'mein','کو':'ko','کا':'ka','کی':'ki','کے':'ke','سے':'se','پر':'par','بھی':'bhi','اب':'ab','یہ':'yeh','وہ':'woh','ایک':'ek','تین':'teen','مہینے':'mahine','مہینہ':'mahina','ہفتے':'hafte','دن':'din','سال':'saal','ویب':'web','ڈویلپر':'developer','ڈیٹا':'data','تجزیہ':'tajziya','انگریزی':'English','اردو':'Urdu','مجھ':'mujh','ہونا':'hona','بنا':'bana','بنانا':'banana','کرنا':'karna','کر':'kar','دیں':'dein','دو':'do','بتاؤ':'batao','بتائیں':'batayein'};
      const chars={'ا':'a','آ':'aa','ب':'b','پ':'p','ت':'t','ٹ':'t','ث':'s','ج':'j','چ':'ch','ح':'h','خ':'kh','د':'d','ڈ':'d','ذ':'z','ر':'r','ڑ':'r','ز':'z','ژ':'zh','س':'s','ش':'sh','ص':'s','ض':'z','ط':'t','ظ':'z','ع':'','غ':'gh','ف':'f','ق':'q','ک':'k','گ':'g','ل':'l','م':'m','ن':'n','ں':'n','و':'o','ہ':'h','ھ':'h','ء':'','ی':'i','ے':'e','ؤ':'o','ئ':'i','َ':'a','ِ':'i','ُ':'u','ّ':'','ْ':''};
      return t.split(/\s+/).map(w=>words[w]||[...w].map(c=>chars[c]??c).join('')).join(' ');
    };
    // Transcription cleanup (free browser recognition, no paid API):
    // pick the most confident alternative, fix common domain spellings
    // (road map -> roadmap), tidy spacing/punctuation and capitalise
    // sentence starts — words themselves are never invented or changed.
    const cleanSegment=(t)=>{
      let out=(t||'').replace(/\s+/g,' ').trim();
      const fixes=[[/\broad\s+map\b/gi,'roadmap'],[/\byou\s+tube\b/gi,'YouTube'],
        [/\bwhats\s+app\b/gi,'WhatsApp'],[/\bjava\s+script\b/gi,'JavaScript'],
        [/\btype\s+script\b/gi,'TypeScript'],[/\bdata\s+base\b/gi,'database'],
        [/\bweb\s+site\b/gi,'website'],[/\bsoft\s+ware\b/gi,'software']];
      for(const [re,rep] of fixes) out=out.replace(re,rep);
      out=out.replace(/\s+([,.!?;:])/g,'$1').replace(/([,.!?;:])(\S)/g,'$1 $2');
      return out;
    };
    const capitalise=(t)=>t.replace(/(^|[.!?]\s+)([a-z])/g,(m,pre,c)=>pre+c.toUpperCase());
    // Join dictation segments without repeating words: after an
    // auto-restart the recogniser sometimes repeats the last words, so
    // an overlapping start (2+ words, or one long word) is dropped.
    const joinParts=(...parts)=>{
      let out='';
      for(const raw of parts){
        let part=(raw||'').trim(); if(!part) continue;
        if(!out){ out=part; continue; }
        const prevWords=out.toLowerCase().replace(/[^a-z0-9\s]/gi,'').split(/\s+/).filter(Boolean);
        const partWords=part.split(/\s+/);
        const partLower=partWords.map(w=>w.toLowerCase().replace(/[^a-z0-9]/gi,''));
        let drop=0;
        for(let k=Math.min(prevWords.length,partLower.length);k>=1;k--){
          if(prevWords.slice(-k).join(' ')===partLower.slice(0,k).join(' ')){
            if(k>=2||partLower[0].length>=4) drop=k;
            break;
          }
        }
        part=partWords.slice(drop).join(' ');
        if(part) out+=' '+part;
      }
      return out;
    };
    const showTranscript=(interim)=>{
      // Dedupe only inside the dictated text (auto-restart repeats).
      // Never dedupe against the base text: saying the same words again
      // after stop/resume ("what are you doing" ... "what are you
      // feeling") must append, not be eaten as a repeat.
      const dictated=joinParts(voiceCommittedRef.current,voiceInstanceFinalRef.current,interim);
      setInputText(capitalise([voiceBaseRef.current,dictated].map(s=>(s||'').trim()).filter(Boolean).join(' ')));
    };
    const startRecognition=()=>{
      if(!voiceWantRef.current||session!==voiceSessionRef.current) return;
      if(voiceEndingRef.current){
        // Old recogniser still ending after a manual stop: start the
        // instant it finishes (queued in stopVoice's onend). The fallback
        // timer armed in stopVoice guarantees a missing onend can never
        // leave the mic dead; arm one here too if somehow none is running.
        voicePendingStartRef.current=startRecognition;
        if(!voiceEndTimerRef.current){
          voiceEndTimerRef.current=setTimeout(()=>{ voiceEndTimerRef.current=null; voiceEndingRef.current=null;
            const pending=voicePendingStartRef.current; voicePendingStartRef.current=null; if(pending) pending(); },400);
        }
        return;
      }
      const run=++voiceRunRef.current;
      const r=new SR(); recogRef.current=r;
      r.lang=lang; r.interimResults=true; r.maxAlternatives=3; r.continuous=!/Android/i.test(navigator.userAgent);
      voiceInstanceFinalRef.current=''; voiceInterimRef.current=''; voiceSkipRef.current=0; voiceResultCountRef.current=0;
      voiceStartedRef.current=false;
      let gotResult=false; let erroredAt=0;
      const startedAt=Date.now(); let lastActivity=startedAt;
      const stale=()=>session!==voiceSessionRef.current||run!==voiceRunRef.current;
      const clearWatchdog=()=>{ if(voiceWatchdogRef.current){ clearTimeout(voiceWatchdogRef.current); voiceWatchdogRef.current=null; } };
      // Restart delay after a run ends. A normal silence end (the
      // recogniser listened for a few seconds) or any heard word means
      // restart IMMEDIATELY, synchronously — on Android (continuous=false)
      // every millisecond of restart gap eats the first words of the next
      // sentence. Only consecutive instant deaths (ended <2s, heard
      // nothing — or a recogniser that never started / hung) back off,
      // and after repeated failures the user gets a clear error instead
      // of a silently dead mic.
      const restartDelay=(forceFailure=false)=>{
        if(!forceFailure&&(gotResult||Date.now()-startedAt>2000)){ voiceInstantEndsRef.current=0; return 0; }
        voiceInstantEndsRef.current+=1;
        const n=voiceInstantEndsRef.current;
        if(n>=6) return -1;
        return n<=2?0:Math.min(300*Math.pow(2,n-3),3000);
      };
      const restartOrGiveUp=(forceFailure=false)=>{
        const delay=restartDelay(forceFailure);
        if(delay<0){ stopVoice(); setError('Voice input keeps stopping on this device — please tap the mic and try again.'); return; }
        if(delay===0) startRecognition();
        else voiceRestartTimerRef.current=setTimeout(startRecognition,delay);
      };
      const commitRun=()=>{
        voiceCommittedRef.current=joinParts(voiceCommittedRef.current,voiceInstanceFinalRef.current,voiceInterimRef.current);
        voiceInstanceFinalRef.current=''; voiceInterimRef.current='';
      };
      // Watchdog: while the user wants to listen, a recogniser that never
      // starts (no onstart), hangs after an error with no onend, or goes
      // silent for a long stretch must not leave a dead mic behind a
      // pulsing icon. Abort it and restart; heard words stay committed.
      const armWatchdog=()=>{
        clearWatchdog();
        voiceWatchdogRef.current=setTimeout(()=>{
          if(stale()||!voiceWantRef.current) return;
          const now=Date.now();
          const dead=!voiceStartedRef.current&&now-startedAt>=2000;
          const hungAfterError=!!erroredAt&&now-erroredAt>=1200;
          const silentTooLong=voiceStartedRef.current&&now-lastActivity>=12000;
          if(dead||hungAfterError||silentTooLong){
            voiceRunRef.current+=1; // this run's late events are ignored
            commitRun();
            if(recogRef.current===r) recogRef.current=null;
            r.onresult=null; r.onend=null; r.onerror=null; r.onstart=null;
            try{ r.abort(); }catch(e){}
            // A long healthy silence is not a failure: restart at once.
            // Never-started / hung counts toward backoff + final error.
            restartOrGiveUp(dead||hungAfterError);
            return;
          }
          armWatchdog();
        },500);
      };
      r.onstart=()=>{ if(stale()) return; voiceStartedRef.current=true; lastActivity=Date.now(); };
      r.onresult=(e)=>{ if(voiceDiscardRef.current||stale()) return; voiceFailRef.current=0; voiceInstantEndsRef.current=0;
        gotResult=true; erroredAt=0; lastActivity=Date.now(); voiceResultCountRef.current=e.results.length;
        let finalText=''; let interimText='';
        for(let i=voiceSkipRef.current;i<e.results.length;i++){
          const res=e.results[i];
          // Most confident alternative wins (better spelling accuracy).
          let best=res[0];
          for(let a=1;a<res.length;a++) if((res[a].confidence||0)>(best.confidence||0)) best=res[a];
          if(res.isFinal) finalText+=' '+best.transcript; else interimText+=' '+best.transcript;
        }
        const conv=(t)=>cleanSegment(lang==='ur-PK'?toRoman(t):t);
        voiceInstanceFinalRef.current=conv(finalText);
        voiceInterimRef.current=conv(interimText);
        // Interim words appear in the box as they are spoken.
        showTranscript(voiceInterimRef.current);
      };
      const endRun=()=>{
        if(stale()) return; voiceRunRef.current+=1; clearWatchdog(); voiceStartedRef.current=false;
        // The recogniser stopped by itself (silence / pause). If the user
        // has not tapped stop, keep listening: commit this run's words
        // and restart synchronously, in this same tick — a timer gap
        // here is exactly where the next sentence's first words vanish,
        // and thinking time never ends listening.
        commitRun();
        if(recogRef.current===r) recogRef.current=null;
        if(!voiceWantRef.current){ if(!voiceDiscardRef.current) showTranscript(''); return; }
        restartOrGiveUp();
      };
      r.onend=endRun;
      r.onerror=(e)=>{
        if(stale()||!voiceWantRef.current||e?.error==='aborted') return; // manual stop: silent
        if(e?.error==='no-speech'){ endRun(); return; } // silence: restart right now, never auto-off
        if(e?.error==='language-not-supported'&&lang!=='en-US'){ lang='en-US'; erroredAt=Date.now(); return; } // onend (or watchdog) restarts in English
        if(e?.error==='network'&&voiceFailRef.current<3){ voiceFailRef.current+=1; erroredAt=Date.now(); return; } // brief drop: onend (or watchdog) restarts
        stopVoice();
        if(e?.error==='not-allowed'||e?.error==='service-not-allowed') setError('Microphone permission is blocked in your browser. Tap the lock icon in the address bar, allow Microphone for this site, then try again.');
        else if(e?.error==='audio-capture') setError('No microphone was found on this device.');
        else if(e?.error==='network') setError('Voice input needs internet for speech recognition. Check your connection and try again.');
        else setError('Voice input stopped \u2014 please try again.');
      };
      armWatchdog();
      try{ r.start(); }
      catch(err){
        if(err&&err.name==='InvalidStateError'){
          // Already started — not a failure, and not a reason to churn
          // recognisers. The watchdog still guards against it never
          // producing anything.
          voiceStartedRef.current=true; lastActivity=Date.now(); return;
        }
        clearWatchdog();
        if(recogRef.current===r) recogRef.current=null;
        voiceRunRef.current+=1;
        if(!voiceWantRef.current) return;
        const delay=restartDelay(true);
        if(delay<0){ stopVoice(); setError('Voice input could not start — please try again.'); return; }
        voiceRestartTimerRef.current=setTimeout(startRecognition,Math.max(delay,150));
      }
    };
    setError(''); voiceWantRef.current=true; setMic(true); startRecognition();
  };
  // History + New Chat on the heading: both open from the header card,
  // side by side, on desktop and mobile. A guest gets the login prompt.
  const openHistory=()=>{ if(!getToken()){ setShowAuthPrompt(true); return; } setHistoryOpen(true); };
  const deleteThread=async(id)=>{
    try{ await api.deleteChatThread(id); setDeletingId(null); refreshThreads();
      if(threadId===id){ setMsgs([]); setThreadId(null); setRoadmapReady(null); try{ localStorage.removeItem(ACTIVE_THREAD_KEY); }catch(e){} }
    }catch(e){ setError('Could not delete that chat — please try again.'); }
  };
  // Rename a chat: save the new name, then refresh the list.
  const saveRename=async(id)=>{
    const title=renameValue.trim(); if(!title){ setRenamingId(null); return; }
    try{ await api.renameChatThread(id,title); setRenamingId(null); refreshThreads(); }catch(e){ setError('Could not rename that chat — please try again.'); }
  };

  // Expose "+ New" to the Shell top bar via a custom event bridge.
  // A guest gets the login prompt instead of the history panel.
  useEffect(()=>{ const h=()=>{ startNew(); }; window.addEventListener('hunar:newchat',h); return ()=>window.removeEventListener('hunar:newchat',h) },[]);
  useEffect(()=>{ const h=()=>openHistory(); window.addEventListener('hunar:history',h); return ()=>window.removeEventListener('hunar:history',h) },[]);
  useEffect(()=>{ const fire=()=>window.dispatchEvent(new CustomEvent('hunar:chatting',{detail:{chatting}})); fire(); const id=setTimeout(fire,50); return ()=>clearTimeout(id) },[chatting]);

  return <div className={"relative w-full max-w-[940px] mx-auto px-4 md:px-6 flex flex-col min-h-full "+(!chatting?'justify-center':'')}>
    {!chatting ? <>
      <div className="text-center pb-1">
        <img src="/assets/hunar-logo-symbol.png" alt="Hunar" className="w-14 h-14 object-contain mx-auto mb-3.5"/>
        <div className="w-16 h-1 rounded-full mx-auto mb-2.5" style={{background:'linear-gradient(90deg,#7C3AED,#A78BFA)'}}/>
        <h1 className="text-[26px] md:text-[30px] font-extrabold tracking-tight break-words max-w-full">{isGuest ? <>WELCOME TO <span className="text-[#7C3AED] dark:text-[#8B5CF6]">HUNAR</span></> : <>WELCOME BACK, <span className="text-[#7C3AED] dark:text-[#8B5CF6]">{name.toUpperCase()}</span></>}</h1>
        <p className="text-[#1E1B4B] dark:text-slate-100 text-[19px] md:text-[21px] font-semibold mt-2.5">What is your goal today?</p>
        <p className="text-[#5B6472] dark:text-slate-400 text-[13.5px] mt-1">Tell me your goal. I will build your personal roadmap — day by day.</p>
        {isGuest && <p className="text-sm mt-2.5"><button onClick={()=>nav('/login')} className="font-bold text-[#7C3AED] dark:text-[#8B5CF6]">Log in</button><span className="text-[#5B6472] dark:text-slate-400"> or </span><button onClick={()=>nav('/register')} className="font-bold text-[#7C3AED] dark:text-[#8B5CF6]">sign up — it's free</button><span className="text-[#5B6472] dark:text-slate-400"> to start chatting.</span></p>}
      </div>
      {/* Suggested prompts — only before the first chat message */}
      {showSuggestions && <div className="grid grid-cols-2 md:grid-cols-4 gap-2 w-full pt-6 pb-4">
        {SUGGESTIONS.map(sg=><button key={sg.label} onClick={()=>send(sg.prompt)} className="flex items-center justify-center gap-1.5 bg-white dark:bg-[#151522] border border-[#DDD6FE] dark:border-[#262640] rounded-full px-2 py-3 text-[11.5px] md:text-[12.5px] font-semibold text-[#1E1B4B] dark:text-slate-100 shadow-sm hover:border-[#7C3AED] hover:shadow transition whitespace-nowrap overflow-hidden"><span className="text-[#7C3AED] dark:text-[#8B5CF6] shrink-0">{I[sg.icon]({width:16,height:16})}</span><span className="truncate">{sg.label}</span></button>)}
      </div>}
    </> : <>
      {/* Chatting state */}
      {/* Sticky heading: stays fixed at the top while the messages scroll
          underneath it (desktop + mobile). The input stays pinned at the
          bottom, so only the message list scrolls. */}
      <div className="sticky top-0 z-20 -mx-4 md:-mx-6 px-4 md:px-6 pt-2 md:pt-4 pb-2 bg-[#EDE9FE] dark:bg-[#0A0A14]">
        <div className="mx-1 md:mx-0 bg-white dark:bg-[#151522] border border-[#DDD6FE] dark:border-[#262640] border-l-4 border-l-[#5B21B6] rounded-2xl px-3 md:px-4 py-2.5 md:py-3.5 shadow-sm flex flex-wrap items-center gap-x-2 md:gap-3 gap-y-1">
          <img src="/assets/hunar-logo-symbol.png" alt="" className="w-7 h-7 md:w-10 md:h-10 object-contain shrink-0"/>
          <div className="flex-1 min-w-0"><h1 className="text-[16px] md:text-[22px] font-extrabold leading-tight truncate">Roadmap Agent</h1>
            <p className="hidden sm:block text-[13px] text-[#5B6472] dark:text-slate-400 truncate"><span className="text-green-500">●</span> Online — replies instantly <span className="hidden sm:inline">· Goal: {goalLine}</span></p></div>
          <button onClick={openHistory} title="Chat history" aria-label="Chat history" className="shrink-0 w-10 h-10 rounded-full bg-[#EDE9FE] dark:bg-[#2E1065] text-[#7C3AED] dark:text-[#8B5CF6] flex items-center justify-center">{I.history({width:19,height:19})}</button>
          <p className="sm:hidden w-full text-xs text-[#5B6472] dark:text-slate-400 truncate"><span className="text-green-500">●</span> Online · Goal: {goalLine}</p>
        </div>
      </div>
      <div className="flex-1 py-4 space-y-5 overflow-y-auto">
        {msgs.map((m,i)=><div key={i} className={"flex "+(m.role==='user'?'justify-end':'justify-start')}>
          <div className="relative max-w-[85%]">
            <div className={"rounded-2xl px-4 py-3 text-[15px] leading-relaxed whitespace-pre-wrap break-words "+(m.role==='user'?'bg-[#7C3AED] text-white rounded-br-md':'bg-white dark:bg-[#151522] border border-[#DDD6FE] dark:border-[#262640] rounded-bl-md shadow-sm')}>
              {m.quote && <span className={"block mb-2 pl-2.5 border-l-[3px] text-[13px] leading-snug line-clamp-2 "+(m.role==='user'?'border-white/50 text-white/85':'border-[#C4B5FD] text-[#5B6472] dark:text-slate-400')}>{m.quote}</span>}
              {m.text}{m.role==='agent' && m.meta?.model_label && <span className="block mt-1.5 text-[11px] font-semibold text-[#7C3AED] dark:text-[#8B5CF6]">{m.meta.model_label}</span>}
            </div>
            {/* 3-dots (⋯) button under the message — click opens the
                Copy / Reply menu, like ChatGPT / Muse. */}
            <div className={"relative flex mt-0.5 "+(m.role==='user'?'justify-end':'justify-start')} onMouseDown={e=>e.stopPropagation()} onTouchStart={e=>e.stopPropagation()}>
              <button type="button" title="More" aria-label="Message options" aria-haspopup="menu" aria-expanded={menuMsg===i} onClick={()=>setMenuMsg(v=>v===i?null:i)} className={"w-8 h-6 rounded-full flex items-center justify-center transition "+(menuMsg===i?'bg-[#DDD6FE] dark:bg-[#2E1065] text-[#7C3AED] dark:text-[#8B5CF6]':'text-[#9AA3B2] dark:text-slate-500 hover:bg-[#EDE9FE] dark:hover:bg-white/10 hover:text-[#7C3AED] dark:hover:text-[#8B5CF6]')}>{I.dots({width:18,height:18})}</button>
              {menuMsg===i && <div role="menu" className={"absolute top-8 z-30 w-44 bg-white dark:bg-[#1E1E30] border border-[#DDD6FE] dark:border-[#34344E] rounded-2xl shadow-2xl p-1.5 "+(m.role==='user'?'right-0':'left-0')}>
                {/* Tail (chonch) on the top edge, pointing up at the
                    3-dots button that opened this menu. Dots button is
                    32px wide, so its centre is 16px from the menu edge;
                    the 14px tail is offset 9px to centre on it. */}
                <span data-testid="dots-menu-tail" aria-hidden="true" className={"absolute -top-[7px] w-3.5 h-3.5 bg-white dark:bg-[#1E1E30] border-l border-t border-[#DDD6FE] dark:border-[#34344E] rotate-45 "+(m.role==='user'?'right-[9px]':'left-[9px]')}/>
                <button type="button" role="menuitem" onClick={()=>{ copyMsg(i,m.text); setTimeout(()=>setMenuMsg(null),700); }} className={"w-full flex items-center gap-2.5 text-left px-3 py-2.5 rounded-xl text-[14px] font-semibold transition "+(copiedIdx===i?'text-green-600 bg-green-50 dark:bg-green-500/10':'text-[#1E1B4B] dark:text-slate-100 hover:bg-[#EDE9FE] dark:hover:bg-white/10')}>
                  <span className={copiedIdx===i?'text-green-600':'text-[#7C3AED] dark:text-[#8B5CF6]'}>{copiedIdx===i?I.check({width:16,height:16}):I.copy({width:16,height:16})}</span>{copiedIdx===i?'Copied':'Copy'}
                </button>
                <button type="button" role="menuitem" onClick={()=>startReply(m)} className="w-full flex items-center gap-2.5 text-left px-3 py-2.5 rounded-xl text-[14px] font-semibold text-[#1E1B4B] dark:text-slate-100 hover:bg-[#EDE9FE] dark:hover:bg-white/10 transition">
                  <span className="text-[#7C3AED] dark:text-[#8B5CF6]">{I.reply({width:16,height:16})}</span>Reply
                </button>
              </div>}
            </div>
          </div></div>)}
        {showProfileCard && <div className="bg-white dark:bg-[#151522] border border-[#DDD6FE] dark:border-[#262640] rounded-2xl p-4 shadow-sm">
          <p className="text-sm font-bold">Your profile is ready</p>
          <p className="text-[13px] text-[#5B6472] dark:text-slate-400 mt-1">Goal: {goalLine}</p>
          <div className="flex flex-wrap gap-2 mt-3">
            <Link to="/profile/complete" className="flex items-center gap-1.5 text-[13px] font-bold text-[#7C3AED] dark:text-[#8B5CF6] bg-[#EDE9FE] dark:bg-[#2E1065] px-3 py-2 rounded-full">{I.edit({width:14,height:14})} Edit my profile</Link>
            <label className="flex items-center gap-1.5 text-[13px] font-bold text-[#7C3AED] dark:text-[#8B5CF6] bg-[#EDE9FE] dark:bg-[#2E1065] px-3 py-2 rounded-full cursor-pointer">{I.upload({width:14,height:14})} Upload my CV<input type="file" accept=".pdf" className="hidden" onChange={e=>{ if(e.target.files?.[0]) send('I uploaded my CV: '+e.target.files[0].name) }}/></label>
          </div></div>}
        {generating && <div className="flex justify-start"><div className="bg-white dark:bg-[#151522] border border-[#DDD6FE] dark:border-[#262640] rounded-2xl rounded-bl-md px-4 py-3 shadow-sm">
          {buildingRoadmap ? <>
            <p className="text-[15px]"><span className="inline-block animate-pulse text-[#7C3AED]">●</span> {ROTATING[rot]}</p>
            {engaging.length>0 && <p className="text-[13px] text-[#5B6472] dark:text-slate-400 mt-1.5">{engaging[rot % engaging.length]}</p>}
          </> : <p className="text-[15px]">Hunar is typing<span className="inline-flex gap-1 ml-1.5 align-middle">{[0,1,2].map(i=><span key={i} className="w-1.5 h-1.5 rounded-full bg-[#7C3AED] animate-bounce" style={{animationDelay:(i*0.18)+'s'}}/>)}</span></p>}
        </div></div>}
        {roadmapReady && <div className="bg-[#EDE9FE] dark:bg-[#2E1065] border border-[#C4B5FD] dark:border-[#5B21B6] rounded-2xl p-4">
          <p className="font-bold text-[15px]">Your roadmap has been generated — see it on the Roadmap page.</p>
          <Link to="/roadmap" className="inline-block mt-2 bg-[#7C3AED] text-white text-[13px] font-bold px-4 py-2 rounded-full">Open my roadmap →</Link></div>}
        {error && <p className="text-red-600 text-sm font-semibold">{error}</p>}
        <div ref={bottomRef}/>
      </div>
    </>}
    {/* Input pinned at bottom */}
    <form onSubmit={e=>{e.preventDefault(); send()}} className={chatting?"sticky bottom-0 pt-2 pb-4 md:pb-5 bg-[#EDE9FE] dark:bg-[#0A0A14]":"pt-1 pb-6"}>
      {replyTo && <div className="flex items-center gap-2.5 bg-white dark:bg-[#151522] border border-[#DDD6FE] dark:border-[#262640] border-l-4 border-l-[#7C3AED] rounded-2xl px-3.5 py-2.5 mb-2 shadow-sm">
        <span className="text-[#7C3AED] dark:text-[#8B5CF6] shrink-0">{I.reply({width:16,height:16})}</span>
        <span className="flex-1 min-w-0"><span className="block text-[11px] font-bold uppercase tracking-wide text-[#7C3AED] dark:text-[#8B5CF6]">Replying to {replyTo.role==='user'?'your message':'Hunar'}</span>
        <span className="block text-[13px] text-[#5B6472] dark:text-slate-400 truncate">{replyTo.text}</span></span>
        <button type="button" aria-label="Cancel reply" onClick={()=>setReplyTo(null)} className="shrink-0 w-8 h-8 rounded-full bg-[#EDE9FE] dark:bg-white/10 text-[#5B6472] dark:text-slate-300 flex items-center justify-center">{I.x({width:15,height:15})}</button>
      </div>}
      <div className="flex items-center gap-1.5 md:gap-2 bg-white dark:bg-[#151522] border border-[#DDD6FE] dark:border-[#262640] rounded-full pl-1.5 pr-1.5 py-1.5 shadow-sm">
        <div className="relative shrink-0" ref={plusRef}>
          <button type="button" onClick={()=>{setPlusOpen(!plusOpen); setModelOpen(false);}} title="Upload" aria-label="Upload" className="w-11 h-11 rounded-full bg-[#EDE9FE] dark:bg-[#2E1065] text-[#5B6472] dark:text-slate-200 flex items-center justify-center hover:bg-[#DDD6FE] transition shrink-0">{I.plus({width:21,height:21})}</button>
          {plusOpen && <div className="absolute bottom-[52px] left-0 w-[min(280px,78vw)] bg-white dark:bg-[#151522] border border-[#DDD6FE] dark:border-[#262640] rounded-2xl shadow-2xl p-1.5 z-50">
            <span className="absolute -bottom-[7px] left-[18px] w-3.5 h-3.5 bg-white dark:bg-[#151522] border-r border-b border-[#DDD6FE] dark:border-[#262640] rotate-45"/>
            <button type="button" onClick={()=>{setPlusOpen(false); if(settings.perm_cam===false){ setError('Camera / picture upload is off in Settings \u2192 Permissions.'); return; } picRef.current?.click();}} className="w-full flex items-center gap-3 text-left px-3 py-2 rounded-xl hover:bg-[#EDE9FE] dark:hover:bg-white/10">
              <span className="w-8 h-8 rounded-full bg-[#EDE9FE] dark:bg-[#2E1065] text-[#7C3AED] dark:text-[#8B5CF6] flex items-center justify-center shrink-0">{I.image({width:17,height:17})}</span>
              <span className="text-[14px] font-bold">Upload picture</span>
            </button>
            <button type="button" onClick={()=>{setPlusOpen(false); fileRef.current?.click();}} className="w-full flex items-center gap-3 text-left px-3 py-2 rounded-xl hover:bg-[#EDE9FE] dark:hover:bg-white/10">
              <span className="w-8 h-8 rounded-full bg-[#EDE9FE] dark:bg-[#2E1065] text-[#7C3AED] dark:text-[#8B5CF6] flex items-center justify-center shrink-0">{I.upload({width:17,height:17})}</span>
              <span className="text-[14px] font-bold">Upload file</span>
            </button>
          </div>}
          <input ref={picRef} type="file" accept="image/*" className="hidden" onChange={e=>{ onUpload(e.target.files?.[0]); e.target.value=''; }}/>
          <input ref={fileRef} type="file" className="hidden" onChange={e=>{ onUpload(e.target.files?.[0]); e.target.value=''; }}/>
        </div>
        <input ref={inputRef} value={input} onChange={e=>{ const v=e.target.value;
          // Typing while listening edits the same prompt: the edited text
          // becomes the base and dictation continues appending after it.
          if(voiceWantRef.current){ voiceBaseRef.current=v.trim(); voiceCommittedRef.current=''; voiceInstanceFinalRef.current=''; voiceSkipRef.current=voiceResultCountRef.current; }
          setInputText(v); }} placeholder={replyTo?"Type your reply...":"Tell me your goal..."} className="chat-input flex-1 min-w-0 bg-transparent px-1.5 py-2 text-[15px] outline-none border-none shadow-none focus:ring-0"/>
        <div className="relative shrink-0" ref={modelRef}>
          <button type="button" onClick={()=>{ if(!getToken()){ setShowAuthPrompt(true); return; } setModelOpen(!modelOpen); setPlusOpen(false); }} title="Switch model" aria-label="Switch model" className="w-11 h-11 rounded-full bg-[#EDE9FE] dark:bg-[#2E1065] text-[#7C3AED] dark:text-[#8B5CF6] flex items-center justify-center hover:bg-[#DDD6FE] transition shrink-0">{I.sparkles({width:20,height:20})}</button>
          {modelOpen && <div className="absolute bottom-[52px] max-md:-right-[106px] md:right-0 w-[min(300px,calc(100vw-32px))] md:w-[270px] bg-white dark:bg-[#151522] border border-[#DDD6FE] dark:border-[#262640] rounded-2xl shadow-2xl p-1.5 z-50">
            <span data-testid="model-tail" className="absolute -bottom-[7px] right-[120px] md:right-[14px] w-3.5 h-3.5 bg-white dark:bg-[#151522] border-r border-b border-[#DDD6FE] dark:border-[#262640] rotate-45"/>
            <p className="px-3 pt-2 pb-1.5 text-xs font-bold uppercase tracking-wide text-[#5B6472] dark:text-slate-400">Model</p>
            {models.length===0 ? <p className="px-3 pb-2.5 text-[13px] text-[#5B6472] dark:text-slate-400">No model is configured yet. Add one in the Admin Panel.</p> :
              models.map(m=><button key={m.id} type="button" onClick={()=>pickModel(m.id)} className={"w-full flex items-center gap-2.5 text-left px-3 py-2.5 rounded-xl hover:bg-[#EDE9FE] dark:hover:bg-white/10 "+(m.id===providerId?'bg-[#EDE9FE]/70 dark:bg-white/10':'')}>
                <ProviderLogo m={m}/>
                <span className="flex-1 min-w-0"><span className="block text-[14px] font-bold truncate">{m.label}</span>{m.model && <span className="block text-xs text-[#5B6472] dark:text-slate-400 truncate">{m.model}</span>}</span>
                {m.id===providerId && <><span className="text-[11px] font-bold text-[#7C3AED] dark:text-[#8B5CF6] bg-[#EDE9FE] dark:bg-[#2E1065] px-2 py-0.5 rounded-full shrink-0">Active</span><span className="text-[#7C3AED] dark:text-[#8B5CF6] shrink-0">{I.check({width:17,height:17})}</span></>}
              </button>)}
          </div>}
        </div>
        <button type="button" onPointerDown={(e)=>{e.preventDefault();toggleMic();}} onClick={(e)=>{if(e.detail===0)toggleMic();}} title={listening?"Stop voice input":"Voice input"} aria-label={listening?"Stop voice input":"Voice input"} className={"w-11 h-11 rounded-full flex items-center justify-center shrink-0 transition "+(listening?'bg-[#DDD6FE] dark:bg-[#3B1470] ring-2 ring-[#7C3AED]/40 animate-pulse':'bg-[#EDE9FE] dark:bg-[#2E1065] text-[#5B6472] dark:text-slate-200 hover:bg-[#DDD6FE]')}>{listening?<span className="w-[15px] h-[15px] rounded-[3px] bg-black dark:bg-white block shadow"/>:I.mic({width:21,height:21})}</button>
                <button disabled={generating} aria-label="Send" className="w-11 h-11 rounded-full bg-[#7C3AED] text-white flex items-center justify-center shrink-0 shadow disabled:opacity-60">{I.send({width:19,height:19})}</button>
      </div>
      {error && !chatting && <p className="text-center text-red-600 text-sm font-semibold mt-2">{error}</p>}
    </form>
    {/* History: desktop right slide-in / mobile bottom sheet */}
    {historyOpen && <>
      <div className="fixed inset-0 bg-black/25 z-40" onClick={()=>setHistoryOpen(false)}/>
      <div className="fixed z-50 bg-[#E0D9F7] dark:bg-[#151522] shadow-2xl max-md:inset-x-0 max-md:bottom-0 max-md:rounded-t-3xl max-md:max-h-[70vh] md:right-0 md:top-0 md:bottom-0 md:w-[320px] md:rounded-l-[28px] p-5 flex flex-col">
        <div className="shrink-0 pb-3 flex items-center justify-between"><h2 className="text-lg font-extrabold">Your chats</h2><button aria-label="Close chats" title="Close" onClick={()=>setHistoryOpen(false)} className="w-9 h-9 rounded-full bg-[#EDE9FE] dark:bg-white/10 text-[#5B6472] dark:text-slate-300 flex items-center justify-center shrink-0 active:scale-95 transition">{I.x({width:18,height:18})}</button></div>
        <button onClick={startNew} className="shrink-0 w-full bg-[#7C3AED] text-white font-bold py-3 rounded-full mb-4">Start a new chat</button>
        <div className="flex-1 min-h-0 overflow-y-auto">
        {threads.length===0 ? <p className="text-sm text-[#5B6472] dark:text-slate-400">No past chats yet. Your chats will appear here.</p> :
          threads.map(t=><div key={t.id} className="bg-transparent dark:bg-transparent border border-[#B8A6E8] dark:border-[#262640] rounded-2xl px-3.5 py-3 mb-2.5 hover:border-[#7C3AED] transition">
            {renamingId===t.id ? (
              <div className="flex items-center gap-2">
                <input value={renameValue} onChange={e=>setRenameValue(e.target.value)} onKeyDown={e=>{ if(e.key==='Enter') saveRename(t.id); if(e.key==='Escape') setRenamingId(null); }} autoFocus maxLength={60} className="flex-1 min-w-0 bg-white dark:bg-[#151522] border border-[#7C3AED] rounded-lg px-2.5 py-1.5 text-sm font-semibold outline-none"/>
                <button aria-label="Save name" onClick={()=>saveRename(t.id)} className="text-[#7C3AED] dark:text-[#8B5CF6] p-1">{I.check({width:18,height:18})}</button>
                <button aria-label="Cancel rename" onClick={()=>setRenamingId(null)} className="text-[#5B6472] p-1">{I.x({width:18,height:18})}</button>
              </div>
            ) : (
              <div className="flex items-start gap-2">
                <button onClick={()=>{ setHistoryOpen(false); openThread(t.id); }} className="flex-1 min-w-0 text-left">
                  <p className="text-sm font-semibold truncate">{t.title}</p>
                  <p className="text-xs text-[#5B6472] dark:text-slate-400 mt-0.5">{formatThreadDate(t.updated_at)}</p>
                </button>
                <button aria-label="Rename chat" title="Rename" onClick={()=>{ setRenamingId(t.id); setRenameValue(t.title); }} className="text-[#5B6472] hover:text-[#7C3AED] p-1 shrink-0">{I.edit({width:16,height:16})}</button>
                {deletingId===t.id ? (
                  <span className="flex items-center gap-1 shrink-0">
                    <button onClick={()=>deleteThread(t.id)} className="text-xs font-bold text-white bg-red-600 px-2.5 py-1.5 rounded-full">Delete</button>
                    <button onClick={()=>setDeletingId(null)} className="text-xs font-bold text-[#5B6472] px-2 py-1.5">Cancel</button>
                  </span>
                ) : (
                  <button aria-label="Delete chat" title="Delete" onClick={()=>setDeletingId(t.id)} className="text-[#5B6472] hover:text-red-600 p-1 shrink-0">{I.trash({width:16,height:16})}</button>
                )}
              </div>
            )}
          </div>)}
        </div>
      </div>
    </>}
    {/* Login/register prompt — shown when a guest tries to use a feature.
        Closes on outside click (scrim) or the X. After logging in or
        signing up, the user lands back on the Home page and can chat. */}
    {showAuthPrompt && <>
      <div className="fixed inset-0 bg-black/40 z-50" onClick={()=>setShowAuthPrompt(false)}/>
      <div className="fixed z-[60] inset-x-4 top-[20%] md:inset-x-0 md:mx-auto md:max-w-sm bg-white dark:bg-[#151522] border border-[#DDD6FE] dark:border-[#262640] rounded-3xl shadow-2xl p-6 text-center">
        <button aria-label="Close" title="Close" onClick={()=>setShowAuthPrompt(false)} className="absolute top-3.5 right-3.5 w-9 h-9 rounded-full bg-[#EDE9FE] dark:bg-white/10 text-[#5B6472] dark:text-slate-300 flex items-center justify-center active:scale-95 transition">{I.x({width:18,height:18})}</button>
        <img src="/assets/hunar-logo-symbol.png" alt="Hunar" className="w-14 h-14 object-contain mx-auto mb-3"/>
        <h2 className="text-xl font-extrabold">Log in to start chatting</h2>
        <p className="text-sm text-[#5B6472] dark:text-slate-400 mt-2 leading-relaxed">Log in or create a free account to chat with Hunar, build your profile and get your day-by-day roadmap.</p>
        <button onClick={()=>nav('/login')} className="w-full mt-5 bg-[#7C3AED] text-white font-bold py-3 rounded-full shadow">Log in</button>
        <button onClick={()=>nav('/register')} className="w-full mt-2.5 bg-[#EDE9FE] dark:bg-white/10 text-[#7C3AED] dark:text-[#8B5CF6] font-bold py-3 rounded-full">Sign up — it's free</button>
        <button onClick={()=>setShowAuthPrompt(false)} className="mt-3 text-sm font-semibold text-[#5B6472] dark:text-slate-400">Not now</button>
      </div>
    </>}
  </div>
}
