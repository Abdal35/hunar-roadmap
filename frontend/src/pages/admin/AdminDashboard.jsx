import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import api from '../../api';
import { AdminPage, AdminHeader, StatusPill, adminCard } from '../../components/AdminUI';
import { I } from '../../components/icons';

const card = `${adminCard} p-5 h-full flex flex-col`;
const chip = 'w-10 h-10 rounded-xl bg-[#EDE9FE] dark:bg-[#2E1065] text-[#7C3AED] dark:text-[#A78BFA] flex items-center justify-center shrink-0';
const muted = 'text-[13px] text-[#5B6472] dark:text-slate-400';

function Donut({ percent }) {
  const p = Math.max(0, Math.min(100, percent || 0));
  const r = 52, c = 2 * Math.PI * r;
  return (
    <div className="relative w-[132px] h-[132px] shrink-0 mx-auto">
      <svg viewBox="0 0 132 132" className="w-full h-full -rotate-90">
        <circle cx="66" cy="66" r={r} fill="none" strokeWidth="13" className="stroke-[#EDE9FE] dark:stroke-white/10" />
        <circle cx="66" cy="66" r={r} fill="none" strokeWidth="13" strokeLinecap="round"
          className="stroke-[#7C3AED] transition-all duration-700"
          strokeDasharray={c} strokeDashoffset={c - (c * p) / 100} />
      </svg>
      <div className="absolute inset-0 flex flex-col items-center justify-center">
        <span className="text-[30px] leading-none font-extrabold text-[#7C3AED] dark:text-[#A78BFA]">{p}%</span>
        <span className="text-[11px] font-bold text-[#5B6472] dark:text-slate-400 mt-1">done today</span>
      </div>
    </div>
  );
}

export default function AdminDashboard() {
  const [s, setS] = useState(null); const [offline, setOffline] = useState(false);
  const [mostUsed, setMostUsed] = useState(null); const [topLearner, setTopLearner] = useState(null); const [provider, setProvider] = useState(null);
  useEffect(() => {
    api.adminStats().then(setS).catch(() => setOffline(true));
    api.adminRoadmaps().then(rows => { if (Array.isArray(rows) && rows.length) { const m = rows.slice().sort((a, b) => (b.times_used || 0) - (a.times_used || 0))[0]; setMostUsed(m) } }).catch(() => {});
    const today = new Date().toISOString().slice(0, 10);
    api.adminReports(today).then(d => { const users = d.users || []; if (users.length) { const t = users.slice().sort((a, b) => (b.done - a.done) || (b.streak - a.streak))[0]; setTopLearner(t) } }).catch(() => {});
    Promise.all([api.adminProviders(), api.adminCustomModels().catch(() => [])]).then(([d, models]) => {
      const list = d.providers || []; const activeId = d.active_provider;
      const custom = (Array.isArray(models) ? models : []).find(m => m.id === activeId);
      if (custom) setProvider({ name: custom.display_name || custom.model, active_model: custom.model, key_set: custom.key_set, status: custom.status, custom: true });
      else { const active = list.find(p => p.slug === activeId); if (active) setProvider(active); }
    }).catch(() => {});
  }, []);
  const cards = [
    ['Total users', s?.total_users ?? 0, I.users],
    ['Roadmaps in library', s?.roadmaps_in_library ?? 0, I.library],
    ['Roadmaps generated', s?.roadmaps_generated ?? 0, I.roadmap],
    ['Tasks submitted today', s?.tasks_submitted_today ?? 0, I.tasks],
    ['Active users (7 days)', s?.active_users_7d ?? 0, I.reports],
  ];
  const maxStat = Math.max(1, ...cards.map(([, v]) => Number(v) || 0));
  const activity = s?.recent_activity || [];
  const done = s?.today_progress?.done || 0, total = s?.today_progress?.total || 0;
  const percent = s?.today_progress?.percent || 0;
  const remaining = Math.max(0, total - done);
  const providerTone = !provider ? 'neutral' : provider.status === 'down' ? 'down' : provider.key_set ? 'ok' : 'warn';
  const providerLabel = !provider ? 'No data' : provider.status === 'down' ? 'Down' : provider.key_set ? 'Active · key set' : 'No key set';
  return <AdminPage>
    <AdminHeader eyebrow="ADMIN · OVERVIEW" title="Dashboard" subtitle="Users, roadmaps, tasks and the active model — at a glance.">
      <StatusPill tone={offline ? 'down' : 'ok'}>{offline ? 'Backend offline' : 'System online'}</StatusPill>
    </AdminHeader>
    {offline && <p className="text-xs text-amber-600 font-semibold mt-1">Backend not reachable — no data to show right now. Please try again.</p>}

    {/* Equal stat boxes with real-metric bars */}
    <div className="grid grid-cols-2 md:grid-cols-5 gap-3 md:gap-4 mt-4 md:mt-6 auto-rows-fr items-stretch">
      {cards.map(([label, value, Icon], i) => (
        <div key={label} className={`${adminCard} p-4 h-full flex flex-col ${i === cards.length - 1 ? 'col-span-2 md:col-span-1' : ''}`}>
          <div className="flex items-start justify-between gap-2">
            <span className={chip}>{Icon({ width: 19, height: 19 })}</span>
          </div>
          <p className="text-[26px] md:text-[28px] font-extrabold leading-tight mt-3">{value}</p>
          <p className="text-xs font-semibold text-[#5B6472] dark:text-slate-400">{label}</p>
          <div className="h-1.5 rounded-full bg-[#EDE9FE] dark:bg-white/10 mt-3 overflow-hidden">
            <i className="block h-full rounded-full bg-gradient-to-r from-[#7C3AED] to-[#A78BFA]" style={{ width: `${Math.max(4, ((Number(value) || 0) / maxStat) * 100)}%` }} />
          </div>
        </div>
      ))}
    </div>

    {/* Activity + today's progress, equal height */}
    <div className="grid md:grid-cols-5 gap-4 md:gap-6 mt-4 md:mt-6 items-stretch auto-rows-fr">
      <section className={`${card} md:col-span-3`}>
        <div className="flex items-center justify-between gap-3">
          <h2 className="font-extrabold text-[15px]">Recent activity</h2>
          <StatusPill tone="violet">{activity.length} latest</StatusPill>
        </div>
        {activity.length === 0
          ? <p className={`${muted} mt-3`}>No activity yet — roadmaps generated and tasks submitted will appear here.</p>
          : <div className="mt-4 space-y-0">{activity.slice(0, 5).map((a, i, arr) => (
            <div key={a.id || i} className="flex gap-3">
              <div className="flex flex-col items-center">
                <span className="w-9 h-9 rounded-full bg-[#EDE9FE] dark:bg-[#2E1065] text-[#7C3AED] dark:text-[#A78BFA] flex items-center justify-center text-xs font-extrabold shrink-0">{(a.user_name || '?')[0]}</span>
                {i < arr.length - 1 && <span className="w-px flex-1 bg-[#DDD6FE] dark:bg-white/10 my-1" />}
              </div>
              <div className="min-w-0 pb-4">
                <p className="text-sm font-semibold leading-snug">{a.detail}</p>
                <p className="text-xs text-[#5B6472] dark:text-slate-400 mt-0.5">{a.user_name} · {a.created_at}</p>
              </div>
            </div>))}</div>}
        <Link to="/admin/reports" className="inline-block mt-auto pt-2 text-[#7C3AED] dark:text-[#A78BFA] text-[13px] font-bold">View all activity →</Link>
      </section>

      <section className={`${card} md:col-span-2`}>
        <h2 className="font-extrabold text-[15px]">Today's progress</h2>
        <div className="mt-4"><Donut percent={percent} /></div>
        <p className={`${muted} text-center mt-3`}>{done} of {total} users finished today's task.</p>
        <div className="grid grid-cols-2 gap-3 mt-4">
          <div className="rounded-xl bg-[#F5F3FF] dark:bg-white/5 px-3 py-2.5 text-center">
            <p className="font-extrabold text-[#7C3AED] dark:text-[#A78BFA]">{done}</p>
            <p className="text-[11px] font-bold text-[#5B6472] dark:text-slate-400">Completed</p>
          </div>
          <div className="rounded-xl bg-[#F5F3FF] dark:bg-white/5 px-3 py-2.5 text-center">
            <p className="font-extrabold">{remaining}</p>
            <p className="text-[11px] font-bold text-[#5B6472] dark:text-slate-400">Remaining</p>
          </div>
        </div>
        <div className="flex gap-2 mt-auto pt-5 flex-wrap">
          <Link to="/admin/users" className="bg-[#7C3AED] text-white text-[13px] font-bold px-4 py-2.5 rounded-full">Manage users</Link>
          <Link to="/admin/roadmaps" className="bg-[#EDE9FE] dark:bg-[#2E1065] text-[#7C3AED] dark:text-[#A78BFA] text-[13px] font-bold px-4 py-2.5 rounded-full">Roadmap library</Link>
        </div>
      </section>
    </div>

    {/* Three equal highlight boxes */}
    <div className="grid md:grid-cols-3 gap-4 md:gap-6 mt-4 md:mt-6 items-stretch auto-rows-fr">
      <section className={card}>
        <div className="flex items-center gap-3">
          <span className={chip}>{I.roadmap({ width: 19, height: 19 })}</span>
          <h2 className="text-xs font-extrabold tracking-wider text-[#7C3AED] dark:text-[#A78BFA]">MOST USED ROADMAP</h2>
        </div>
        <p className="font-bold text-[18px] mt-3 leading-snug">{mostUsed?.title || '—'}</p>
        <p className={`${muted} mt-1`}>{mostUsed ? `${mostUsed.times_used || 0} uses · ${mostUsed.weeks || 0} weeks · ${mostUsed.days || 0} days` : 'No roadmap used yet.'}</p>
        <Link to="/admin/roadmaps" className="mt-auto pt-4 text-[#7C3AED] dark:text-[#A78BFA] text-[13px] font-bold">Open library →</Link>
      </section>
      <section className={card}>
        <div className="flex items-center gap-3">
          <span className={chip}>{I.profile({ width: 19, height: 19 })}</span>
          <h2 className="text-xs font-extrabold tracking-wider text-[#7C3AED] dark:text-[#A78BFA]">TOP LEARNER TODAY</h2>
        </div>
        <p className="font-bold text-[18px] mt-3 leading-snug">{topLearner?.name || topLearner?.user_name || '—'}</p>
        <p className={`${muted} mt-1`}>{topLearner ? `${topLearner.done || 0} tasks done · ${topLearner.streak || 0}-day streak` : 'No learner activity today yet.'}</p>
        <Link to="/admin/reports" className="mt-auto pt-4 text-[#7C3AED] dark:text-[#A78BFA] text-[13px] font-bold">Today's reports →</Link>
      </section>
      <section className={card}>
        <div className="flex items-center gap-3">
          <span className={chip}>{I.providers({ width: 19, height: 19 })}</span>
          <h2 className="text-xs font-extrabold tracking-wider text-[#7C3AED] dark:text-[#A78BFA]">PROVIDER STATUS</h2>
          <span className="ml-auto"><StatusPill tone={providerTone}>{providerLabel}</StatusPill></span>
        </div>
        <p className="font-bold text-[18px] mt-3 leading-snug break-words">{provider ? `${provider.name} · ${provider.active_model || ''}` : '—'}</p>
        <p className={`${muted} mt-1`}>{provider ? (provider.status === 'down' ? 'Down — check Providers' : provider.key_set ? (provider.custom ? 'Custom model · key set' : 'Key set · test it from Providers') : 'No key set yet') : 'No provider data yet.'}</p>
        <Link to="/admin/providers" className="mt-auto pt-4 text-[#7C3AED] dark:text-[#A78BFA] text-[13px] font-bold">Manage providers →</Link>
      </section>
    </div>

    <div className={`${adminCard} p-5 mt-4 md:mt-6 flex flex-wrap items-center gap-3`}>
      <span className={chip}>{I.sparkles({ width: 19, height: 19 })}</span>
      <p className="flex-1 min-w-[220px] text-sm font-semibold">Quick actions — jump straight to the work that matters today.</p>
      <Link to="/admin/reports" className="bg-[#7C3AED] text-white text-[13px] font-bold px-4 py-2.5 rounded-full">Today's reports</Link>
      <Link to="/admin/providers" className="bg-[#EDE9FE] dark:bg-[#2E1065] text-[#7C3AED] dark:text-[#A78BFA] text-[13px] font-bold px-4 py-2.5 rounded-full">Test provider</Link>
      <Link to="/admin/settings" className="bg-[#EDE9FE] dark:bg-[#2E1065] text-[#7C3AED] dark:text-[#A78BFA] text-[13px] font-bold px-4 py-2.5 rounded-full">Admin settings</Link>
    </div>
  </AdminPage>
}
