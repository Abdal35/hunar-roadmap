// API client — base /api via Vite proxy to http://localhost:8000.
// All calls send Authorization: Bearer <token>. 401 -> redirect to /login.
//
// Session expiry (security): nobody stays logged in forever. The token
// carries an idle deadline (exp) and an absolute cap from the original
// login (abs_exp) — admin idle 15 min / max 2 h, user idle 2 h / max
// 12 h (backend/app/auth.py). While the person is actively using the
// site the idle deadline slides via POST /auth/refresh; once idle too
// long (or past the cap) the session is cleared and login is asked
// again. Expiry never deletes account/roadmap/data — those stay in the
// database and return on the next login. ALL tokens (user and admin)
// live only in sessionStorage: closing the tab/browser ends the
// session and the next visit asks for login, while a refresh in the
// same tab keeps it. Tokens from
// before session expiry existed have no auth_time and are treated as
// expired, so an old always-logged-in session ends immediately.
function decodeToken(token){
  try{
    const part=token.split('.')[1].replace(/-/g,'+').replace(/_/g,'/');
    return JSON.parse(atob(part+'='.repeat((4-part.length%4)%4)));
  }catch{ return null }
}
function tokenValid(token){
  if(!token) return false;
  const p=decodeToken(token);
  if(!p || !p.auth_time || !p.abs_exp || !p.exp) return false;
  const now=Math.floor(Date.now()/1000);
  return p.exp>now && p.abs_exp>now;
}
function storedAuth(){
  // Session lives in sessionStorage only (tab close = logout). Any
  // token left in localStorage by the old always-logged-in behaviour
  // is removed, never honoured.
  if(localStorage.getItem('hunar_token')){
    localStorage.removeItem('hunar_token');
    localStorage.removeItem('hunar_user');
  }
  const token=sessionStorage.getItem('hunar_token');
  return token?{store:sessionStorage,token}:null;
}
export function getToken(){
  const found=storedAuth();
  if(!found) return null;
  if(!tokenValid(found.token)){ clearAuth(); return null }
  return found.token;
}
export function getUser(){
  const found=storedAuth();
  if(!found || !tokenValid(found.token)){ if(found) clearAuth(); return null }
  try{ return JSON.parse(found.store.getItem('hunar_user')||'null') }catch{ return null }
}
// Per-user leftovers in localStorage must never leak to the next
// person on this device/browser: another account logging in here
// must not see the previous user's chat thread, done-days or draft.
const USER_LOCAL_KEYS=['hunar_active_thread','hunar-done-days','hunar_task_draft'];
function clearUserLocalData(){
  for(const k of USER_LOCAL_KEYS){ try{ localStorage.removeItem(k) }catch{} }
}
// ---- single session per browser/device: one account at a time.
// sessionStorage is per-tab, so without this two tabs could hold two
// different accounts at once. A marker in localStorage (shared by all
// tabs of this browser) names the one live session; a fresh login in
// any tab replaces it, and every other tab sees the marker change
// (storage event, plus the guard interval as a backstop) and logs
// itself out. This is per browser only — it does not stop anyone
// creating accounts, and other devices are unaffected.
const SESSION_MARKER_KEY='hunar_active_session';
function readMarker(){
  try{ return JSON.parse(localStorage.getItem(SESSION_MARKER_KEY)||'null') }catch{ return null }
}
function ownSessionId(){ try{ return sessionStorage.getItem('hunar_session_id') }catch{ return null } }
function claimSession(user){
  const sid=(crypto.randomUUID?crypto.randomUUID():String(Date.now())+'-'+Math.random());
  try{
    sessionStorage.setItem('hunar_session_id',sid);
    localStorage.setItem(SESSION_MARKER_KEY,JSON.stringify({sid,uid:user?user.id:null,ts:Date.now()}));
  }catch{}
  return sid;
}
export function saveAuth(token,user,opts={}){
  const fresh=!opts.refresh;
  if(fresh){
    // A fresh login always starts clean on this device: the previous
    // person's chat thread/done-days/draft never show to the new
    // account, even if they never logged out.
    clearUserLocalData();
    claimSession(user);
  }
  localStorage.removeItem('hunar_token'); localStorage.removeItem('hunar_user');
  sessionStorage.setItem('hunar_token',token);
  if(user) sessionStorage.setItem('hunar_user',JSON.stringify(user));
}
export function clearAuth(opts={}){
  // Only remove the shared marker if it is ours — when another tab's
  // login kicked us out, the marker belongs to that live session.
  const marker=readMarker();
  if(marker && marker.sid===ownSessionId()){
    try{ localStorage.removeItem(SESSION_MARKER_KEY) }catch{}
  }
  for(const store of [sessionStorage,localStorage]){
    store.removeItem('hunar_token'); store.removeItem('hunar_user');
  }
  try{ sessionStorage.removeItem('hunar_session_id'); sessionStorage.removeItem('hunar_chat_scroll') }catch{}
  // When another tab's login kicked us out, the shared local keys now
  // belong to that new session — do not delete them from under it.
  if(!opts.keepLocal) clearUserLocalData();
}
export function isAdmin(){ const u=getUser(); return !!(u && (u.is_admin===true || u.is_staff===true || u.role==='admin')) }

// ---- idle-session guard: activity slides the deadline, idleness ends it
let lastActivity=Date.now();
let lastRefresh=0;
let refreshing=false;
async function refreshSession(){
  const found=storedAuth();
  if(!found || refreshing) return;
  refreshing=true;
  try{
    const res=await fetch('/api/auth/refresh',{method:'POST',
      headers:{'Content-Type':'application/json',Authorization:'Bearer '+found.token}});
    if(res.status===401){ expireSession(); return }
    if(res.ok){
      const data=await res.json();
      if(data && data.token) saveAuth(data.token,data.user||getUser(),{refresh:true});
      lastRefresh=Date.now();
    }
  }catch{ /* network hiccup: the existing deadline still applies */ }
  finally{ refreshing=false }
}
function expireSession(opts={}){
  const wasAdmin=isAdmin();
  clearAuth(opts);
  const path=location.pathname;
  if(path.startsWith('/admin') && path!=='/admin/login') location.href='/admin/login';
  else if(wasAdmin && path!=='/') location.href='/admin/login';
  else if(path!=='/' && !path.startsWith('/login') && !path.startsWith('/register')
          && !path.startsWith('/forgot-password')) location.href='/login';
  // On the public Home chat page an expired user simply becomes a
  // guest: the chat page stays, and sending a message asks for login.
  else if(path==='/') location.reload();
}
let guardStarted=false;
export function startSessionGuard(){
  if(guardStarted) return;
  guardStarted=true;
  const mark=()=>{ lastActivity=Date.now() };
  for(const ev of ['pointerdown','keydown','touchstart','scroll','click'])
    window.addEventListener(ev,mark,{passive:true});
  // Another tab logged in (marker changed to a session that is not
  // ours): this tab's account logs out immediately.
  const kickedOut=()=>{
    if(!storedAuth()) return false;
    const marker=readMarker();
    return !!(marker && marker.sid!==ownSessionId());
  };
  window.addEventListener('storage',(e)=>{
    if(e.key===SESSION_MARKER_KEY && kickedOut()) expireSession({keepLocal:true});
  });
  // Sessions from before single-session existed have no marker: the
  // first such tab claims it, any other old tab then logs out.
  if(storedAuth() && !readMarker()) claimSession(getUser());
  setInterval(()=>{
    const found=storedAuth();
    if(!found) return;
    if(kickedOut()){ expireSession({keepLocal:true}); return }
    if(!tokenValid(found.token)){ expireSession(); return }
    const p=decodeToken(found.token);
    const nowSec=Math.floor(Date.now()/1000);
    const idleSec=(p.idle_minutes||120)*60;
    // Actively using the site and the idle deadline is near: slide it.
    // No activity -> no refresh -> the deadline passes and the session
    // expires on its own, even with the tab left open.
    const activeRecently=Date.now()-lastActivity<60000;
    if(activeRecently && p.exp-nowSec<Math.min(300,idleSec/3)
       && Date.now()-lastRefresh>60000) refreshSession();
  },15000);
}

async function req(path, opts={}){
  const headers={ ...(opts.headers||{}) };
  if(!(opts.body instanceof FormData)) headers['Content-Type']='application/json';
  const t=getToken(); if(t) headers['Authorization']='Bearer '+t;
  let res;
  try{ res=await fetch('/api'+path,{...opts,headers}) }catch(e){ const err=new Error('Network error — backend not reachable'); err.network=true; throw err }
  // 401 -> redirect to /login, but ONLY when a token existed (an expired
  // session). A guest with no token must never be bounced to /login by an
  // accidental API call — the public Home page makes no such calls.
  let data=null; try{ data=await res.json() }catch{ data=null }
  if(res.status===401){ const hadToken=!!t; const wasAdmin=isAdmin(); clearAuth();
    if(hadToken && !location.pathname.startsWith('/login') && !location.pathname.startsWith('/admin/login'))
      location.href=(location.pathname.startsWith('/admin')||wasAdmin)?'/admin/login':'/login';
    let msg=data&&(data.detail||data.error||data.message);
    if(Array.isArray(msg)) msg=msg.map(d=>d&&d.msg?d.msg:String(d)).join('; ');
    const e=new Error(msg||'Unauthorized'); e.status=401; e.data=data; throw e }
  if(!res.ok){ let msg=data&&(data.detail||data.error||data.message);
    if(Array.isArray(msg)) msg=msg.map(d=>d&&d.msg?d.msg:String(d)).join('; ');
    const e=new Error(msg||('Request failed '+res.status)); e.status=res.status; e.data=data; throw e }
  return data;
}
const j=(b)=>({method:'POST',body:JSON.stringify(b)});
export const api={
  register:(name,username,email,password)=>req('/auth/register',{...j({name,username,email,password})}),
  login:(identifier,password)=>req('/auth/login',{...j({identifier,password})}),
  adminLogin:(identifier,password)=>req('/auth/login',{...j({identifier,password,admin_only:true})}),
  me:()=>req('/auth/me'),
  authConfig:()=>req('/auth/config'),
  forgotPassword:(email)=>req('/auth/forgot-password',{...j({email})}),
  resetPassword:(email,code,new_password)=>req('/auth/reset-password',{...j({email,code,new_password})}),
  googleLogin:(credential)=>req('/auth/google',{...j({credential})}),
  getProfile:()=>req('/profile'),
  saveProfile:(fields)=>req('/profile',{...j(fields)}),
  chat:(message)=>req('/chat',{...j({message})}),
  listChatThreads:()=>req('/chat/threads'),
  createChatThread:()=>req('/chat/threads',{method:'POST'}),
  getChatThread:(id)=>req('/chat/threads/'+id),
  sendChatThreadMessage:(id,message,providerId,saveHistory=true)=>req('/chat/threads/'+id+'/messages',{...j({message,save_history:saveHistory,...(providerId?{provider_id:providerId}:{})})}),
  deleteMyAccount:()=>req('/auth/me',{method:'DELETE'}),
  chatModels:()=>req('/chat/models'),
  deleteChatThread:(id)=>req('/chat/threads/'+id,{method:'DELETE'}),
  renameChatThread:(id,title)=>req('/chat/threads/'+id,{method:'PATCH',body:JSON.stringify({title})}),
  listRoadmaps:()=>req('/roadmaps'),
  getRoadmapBySlug:(slug)=>req('/roadmaps/'+encodeURIComponent(slug)),
  generateRoadmap:(goal)=>req('/roadmap/generate',{...j({goal})}),
  getRoadmap:()=>req('/roadmap'),
  getTasksToday:()=>req('/tasks/today'),
  markDone:(day)=>req('/tasks/'+day+'/done',{method:'POST'}),
  toggleTask:(day,kind)=>req('/tasks/'+day+'/toggle',{...j({kind})}),
  submitTask:(day,payload)=> payload instanceof FormData ? req('/tasks/'+day+'/submit',{method:'POST',body:payload}) : req('/tasks/'+day+'/submit',{...j(payload)}),
  getSubmissions:()=>req('/tasks/submissions'),
  getProgress:()=>req('/progress'),
  getReminders:()=>req('/reminders'),
  // ---- Admin ----
  adminStats:()=>req('/admin/stats'),
  adminUsers:()=>req('/admin/users'),
  adminUser:(id)=>req('/admin/users/'+id),
  adminPatchUser:(id,patch)=>req('/admin/users/'+id,{method:'PATCH',body:JSON.stringify(patch)}),
  adminCreateUser:(payload)=>req('/admin/users',{...j(payload)}),
  adminDeleteUser:(id)=>req('/admin/users/'+id,{method:'DELETE'}),
  adminRoadmaps:()=>req('/admin/roadmaps'),
  adminRoadmap:(slug)=>req('/admin/roadmaps/'+encodeURIComponent(slug)),
  adminCreateRoadmap:(roadmap)=>req('/admin/roadmaps',{...j(roadmap)}),
  adminUpdateRoadmap:(slug,payload)=>req('/admin/roadmaps/'+encodeURIComponent(slug),{method:'PUT',body:JSON.stringify(payload)}),
  adminDeleteRoadmap:(slug)=>req('/admin/roadmaps/'+encodeURIComponent(slug),{method:'DELETE'}),
  adminProviders:()=>req('/admin/providers'),
  adminSetProviderKey:(slug,api_key)=>req('/admin/providers/'+encodeURIComponent(slug)+'/key',{...j({api_key})}),
  adminActivateProvider:(slug)=>req('/admin/providers/'+encodeURIComponent(slug)+'/activate',{method:'POST'}),
  adminSetProviderModel:(slug,model)=>req('/admin/providers/'+encodeURIComponent(slug)+'/model',{...j({model})}),
  adminTestProvider:(slug)=>req('/admin/providers/'+encodeURIComponent(slug)+'/test',{method:'POST'}),
  adminTestActiveProvider:()=>req('/admin/provider/test-active',{method:'POST'}),
  adminCustomModels:()=>req('/admin/models'),
  adminAddCustomModel:(payload)=>req('/admin/models',{...j(payload)}),
  adminUpdateCustomModel:(slug,payload)=>req('/admin/models/'+encodeURIComponent(slug),{method:'PUT',body:JSON.stringify(payload)}),
  adminDeleteCustomModel:(slug)=>req('/admin/models/'+encodeURIComponent(slug),{method:'DELETE'}),
  adminActivateCustomModel:(slug)=>req('/admin/models/'+encodeURIComponent(slug)+'/activate',{method:'POST'}),
  adminFetchProviderModels:(provider,api_key,base_url)=>req('/admin/models/fetch',{...j({provider,api_key,base_url})}),
  adminReports:(date)=>req('/admin/reports?date='+encodeURIComponent(date)),
  adminSubmissionFile:async(id)=>{ const t=getToken(); const res=await fetch('/api/admin/submissions/'+id+'/file',{headers:t?{Authorization:'Bearer '+t}:{}}); if(!res.ok) throw new Error('File download failed'); return res.blob() },
  adminActivity:()=>req('/admin/activity'),
  adminIntegrations:()=>req('/admin/integrations'),
  adminSaveIntegrations:(payload)=>req('/admin/integrations',{method:'PUT',body:JSON.stringify(payload)}),
  adminChangePassword:(current_password,new_password)=>req('/admin/change-password',{...j({current_password,new_password})}),
  adminSiteSettings:()=>req('/admin/site-settings'),
  adminSaveSiteSettings:(payload)=>req('/admin/site-settings',{method:'PUT',body:JSON.stringify(payload)}),
};
export default api;
