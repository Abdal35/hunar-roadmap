import { useEffect, useRef } from 'react';
import { BrowserRouter, Routes, Route, Navigate, Link, Outlet, useLocation } from 'react-router-dom';
import { ThemeProvider } from './theme';
import { clearAuth, getToken, isAdmin, startSessionGuard } from './api';
import Shell from './components/Shell';
import AdminShell from './components/AdminShell';
import ErrorBoundary from './components/ErrorBoundary';
import Login from './pages/Login';
import Register from './pages/Register';
import ForgotPassword from './pages/ForgotPassword';
import Home from './pages/Home';
import Roadmap from './pages/Roadmap';
import TasksReport from './pages/TasksReport';
import Profile from './pages/Profile';
import CompleteProfile from './pages/CompleteProfile';
import Settings from './pages/Settings';
import AdminLogin from './pages/admin/AdminLogin';
import AdminDashboard from './pages/admin/AdminDashboard';
import AdminUsers from './pages/admin/AdminUsers';
import AdminRoadmaps from './pages/admin/AdminRoadmaps';
import AdminProviders from './pages/admin/AdminProviders';
import AdminReports from './pages/admin/AdminReports';
import AdminSettings from './pages/admin/AdminSettings';

function GuestOnly({children}){ return getToken() ? <Navigate to="/" replace/> : children }
function NotFound(){
  return <div className="min-h-dvh md:min-h-screen bg-[#EDE9FE] dark:bg-[#0A0A14] flex items-center justify-center p-6">
    <div className="bg-white dark:bg-[#151522] border border-[#DDD6FE] dark:border-[#262640] rounded-2xl p-8 max-w-md w-full text-center shadow-sm">
      <img src="/assets/hunar-logo-symbol.png" alt="Hunar" className="w-14 h-14 object-contain mx-auto mb-4"/>
      <h1 className="text-xl font-extrabold">Page not found</h1>
      <p className="text-sm text-[#5B6472] dark:text-slate-400 mt-2">This page does not exist. Check the link, or go back to your roadmap chat.</p>
      <Link to="/" className="inline-block mt-5 bg-[#7C3AED] text-white font-bold px-6 py-3 rounded-full text-sm">Back to Home</Link>
    </div></div>
}
function RequireAuth(){ return getToken() ? <ErrorBoundary><Outlet/></ErrorBoundary> : <Navigate to="/login" replace/> }
function AdminAccessRequired(){
  return <div className="min-h-dvh md:min-h-screen bg-[#EDE9FE] dark:bg-[#0A0A14] flex items-center justify-center p-6">
    <div className="bg-white dark:bg-[#151522] border border-[#DDD6FE] dark:border-[#262640] rounded-2xl p-8 max-w-md w-full text-center shadow-sm">
      <img src="/assets/hunar-logo-symbol.png" alt="Hunar" className="w-14 h-14 object-contain mx-auto mb-4"/>
      <h1 className="text-xl font-extrabold">Admin access required</h1>
      <p className="text-sm text-[#5B6472] dark:text-slate-400 mt-2">This account is not an admin account. Sign in with an admin account to enter the panel.</p>
      <Link to="/admin/login" className="inline-block mt-5 bg-[#7C3AED] text-white font-bold px-6 py-3 rounded-full text-sm">Go to admin login</Link>
      <Link to="/" className="block mt-3 text-[#7C3AED] dark:text-[#8B5CF6] text-sm font-bold">Back to user app</Link>
    </div></div>
}
function RequireAdmin(){
  if(!getToken()) return <Navigate to="/admin/login" replace/>;
  if(!isAdmin()) return <AdminAccessRequired/>;
  return <ErrorBoundary><Outlet/></ErrorBoundary>;
}
function AdminLeaveGuard(){
  // Strict admin session: leaving the admin panel for anywhere else
  // (Back to user app, browser back, any user page) logs the admin
  // out — re-entering the panel asks for admin login again. Moving
  // between admin pages and refreshing inside the panel keep it.
  const {pathname}=useLocation();
  const prev=useRef(pathname);
  useEffect(()=>{
    const from=prev.current;
    if(from.startsWith('/admin') && from!=='/admin/login'
       && !pathname.startsWith('/admin') && isAdmin()) clearAuth();
    prev.current=pathname;
  },[pathname]);
  return null;
}
function UserShell(){ return <Shell onNew={()=>window.dispatchEvent(new Event('hunar:newchat'))}/> }

export default function App(){
  useEffect(()=>{ startSessionGuard() },[]);
  return <ThemeProvider><ErrorBoundary><BrowserRouter><AdminLeaveGuard/><Routes>
    <Route path="/login" element={<GuestOnly><Login/></GuestOnly>}/>
    <Route path="/register" element={<GuestOnly><Register/></GuestOnly>}/>
    <Route path="/forgot-password" element={<ForgotPassword/>}/>
    <Route path="/admin/login" element={<AdminLogin/>}/>
    {/* Home is PUBLIC: a guest lands on the welcome/chat page directly.
        Login/register is asked only when the guest tries to use a feature
        (send a message, open history, etc.) — see Home.jsx. */}
    <Route element={<UserShell/>}>
      <Route path="/" element={<Home/>}/>
    </Route>
    <Route element={<RequireAuth/>}>
      <Route element={<UserShell/>}>
        <Route path="/roadmap" element={<Roadmap/>}/>
        <Route path="/tasks" element={<TasksReport/>}/>
        <Route path="/profile" element={<Profile/>}/>
        <Route path="/profile/complete" element={<CompleteProfile/>}/>
        <Route path="/settings" element={<Settings/>}/>
      </Route>
    </Route>
    <Route element={<RequireAdmin/>}>
      <Route element={<AdminShell/>}>
        <Route path="/admin" element={<AdminDashboard/>}/>
        <Route path="/admin/users" element={<AdminUsers/>}/>
        <Route path="/admin/roadmaps" element={<AdminRoadmaps/>}/>
        <Route path="/admin/providers" element={<AdminProviders/>}/>
        <Route path="/admin/reports" element={<AdminReports/>}/>
        <Route path="/admin/settings" element={<AdminSettings/>}/>
      </Route>
    </Route>
    <Route path="*" element={<NotFound/>}/>
  </Routes></BrowserRouter></ErrorBoundary></ThemeProvider>
}
