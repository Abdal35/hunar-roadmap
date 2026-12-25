import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import api from '../../api';
import { AdminPage, AdminHeader, StatusPill, adminCard } from '../../components/AdminUI';
import { I } from '../../components/icons';
import ProviderLogo from '../../components/ProviderLogo';

const card = `${adminCard} p-5 h-full flex flex-col`;
const chip = 'w-10 h-10 rounded-xl bg-[#EDE9FE] dark:bg-[#2E1065] text-[#7C3AED] dark:text-[#A78BFA] flex items-center justify-center shrink-0';
const muted = 'text-[13px] text-[#5B6472] dark:text-slate-400';
const SEG = ['#7C3AED', '#A78BFA', '#DDD6FE', '#C4B5FD'];

function TrendPill({ trend }) {
  if (!trend) return null;
  if (trend.pct === null || trend.pct === undefined)
    return <span className="inline-flex items-center gap-1.5 flex-wrap"><span className="bg-green-50 dark:bg-green-900/20 text-green-700 dark:text-green-300 text-[11px] font-extrabold px-2 py-0.5 rounded-md">↑ New</span><span className="text-[11px] text-[#5B6472] dark:text-slate-400">{trend.label}</span></span>;
  const up = trend.pct > 0, down = trend.pct < 0;
  const cls = up ? 'bg-green-50 dark:bg-green-900/20 text-green-700 dark:text-green-300'
    : down ? 'bg-red-50 dark:bg-red-900/20 text-red-700 dark:text-red-300'
    : 'bg-[#F5F3FF] dark:bg-white/5 text-[#5B6472] dark:text-slate-400';
  return <span className="inline-flex items-center gap-1.5 flex-wrap">
    <span className={`${cls} text-[11px] font-extrabold px-2 py-0.5 rounded-md`}>{up ? '↑' : down ? '↓' : '—'} {Math.abs(trend.pct)}%</span>
    <span className="text-[11px] text-[#5B6472] dark:text-slate-400">{trend.label}</span>
  </span>;
}

function LineChart({ data }) {
  const W = 520, H = 190, PL = 26, PR = 8, PT = 10, PB = 24;
  const max = Math.max(2, ...data.map(d => d.count));
  const yMax = Math.ceil(max / 2) * 2;
  const x = i => PL + (i * (W - PL - PR)) / Math.max(1, data.length - 1);
  const y = v => PT + (1 - v / yMax) * (H - PT - PB);
  const pts = data.map((d, i) => [x(i), y(d.count)]);
  let path = '';
  pts.forEach(([px, py], i) => {
    if (i === 0) path = `M ${px} ${py}`;
    else {
      const [qx, qy] = pts[i - 1], mx = (qx + px) / 2;
      path += ` C ${mx} ${qy}, ${mx} ${py}, ${px} ${py}`;
    }
  });
  const area = `${path} L ${x(data.length - 1)} ${H - PB} L ${x(0)} ${H - PB} Z`;
  const step = data.length > 7 ? 5 : 1;
  const fmt = iso => { const d = new Date(iso + 'T00:00:00'); return `${d.getDate()} ${d.toLocaleString('en', { month: 'short' })}`; };
  return (
    <svg viewBox={`0 0 ${W} ${H}`} className="w-full h-auto mt-2" role="img" aria-label="Roadmaps generated per day">
      <defs>
        <linearGradient id="rmArea" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor="#7C3AED" stopOpacity="0.35" />
          <stop offset="100%" stopColor="#7C3AED" stopOpacity="0.02" />
        </linearGradient>
      </defs>
      {[0, 0.5, 1].map(f => {
        const v = yMax * f, yy = y(v);
        return <g key={f}>
          <line x1={PL} x2={W - PR} y1={yy} y2={yy} className="stroke-[#EDE9FE] dark:stroke-white/10" strokeDasharray="3 4" />
          <text x={PL - 6} y={yy + 4} textAnchor="end" fontSize="10" className="fill-[#9CA3AF]">{Math.round(v)}</text>
        </g>;
      })}
      <path d={area} fill="url(#rmArea)" />
      <path d={path} fill="none" stroke="#7C3AED" strokeWidth="2.5" strokeLinecap="round" />
      {pts.map(([px, py], i) => (data.length <= 7 || i % step === 0 || i === data.length - 1) &&
        <circle key={i} cx={px} cy={py} r="3.5" fill="#fff" stroke="#7C3AED" strokeWidth="2" />)}
      {data.map((d, i) => (i % step === 0 || i === data.length - 1) &&
        <text key={d.date} x={x(i)} y={H - 6} textAnchor="middle" fontSize="10" className="fill-[#9CA3AF]">{fmt(d.date)}</text>)}
    </svg>
  );
}

function TypeDonut({ rows }) {
  const total = rows.reduce((a, r) => a + (r.count || 0), 0);
  const r = 52, c = 2 * Math.PI * r;
  let acc = 0;
  return (
    <div className="flex items-center gap-4 mt-3 flex-1">
      <div className="relative w-[112px] h-[112px] shrink-0">
        <svg viewBox="0 0 132 132" className="w-full h-full -rotate-90">
          <circle cx="66" cy="66" r={r} fill="none" strokeWidth="16" className="stroke-[#EDE9FE] dark:stroke-white/10" />
          {total > 0 && rows.map((row, i) => {
            const frac = (row.count || 0) / total, start = acc; acc += frac;
            return <circle key={row.title} cx="66" cy="66" r={r} fill="none" strokeWidth="16"
              stroke={SEG[i % SEG.length]} strokeDasharray={`${frac * c} ${c}`}
              strokeDashoffset={-start * c} />;
          })}
        </svg>
        <div className="absolute inset-0 flex flex-col items-center justify-center">
          <span className="text-[28px] leading-none font-extrabold">{total}</span>
          <span className="text-[11px] font-bold text-[#5B6472] dark:text-slate-400 mt-1">Total</span>
        </div>
      </div>
      <div className="min-w-0 space-y-2">
        {rows.length === 0 && <p className={muted}>No roadmaps generated yet.</p>}
        {rows.map((row, i) => (
          <p key={row.title} className="text-[13px] flex items-center gap-2 min-w-0">
            <span className="w-2.5 h-2.5 rounded-full shrink-0" style={{ background: SEG[i % SEG.length] }} />
            <span className="font-semibold leading-tight">{row.title}</span>
            <span className="text-[#5B6472] dark:text-slate-400 shrink-0">— {row.count || 0}</span>
          </p>
        ))}
      </div>
    </div>
  );
}

function TaskDonut({ percent, done, total }) {
  const p = Math.max(0, Math.min(100, percent || 0));
  const r = 52, c = 2 * Math.PI * r;
  return (
    <>
      <div className="relative w-[140px] h-[140px] shrink-0 mx-auto mt-3">
        <svg viewBox="0 0 132 132" className="w-full h-full -rotate-90">
          <circle cx="66" cy="66" r={r} fill="none" strokeWidth="13" className="stroke-[#EDE9FE] dark:stroke-white/10" />
          <circle cx="66" cy="66" r={r} fill="none" strokeWidth="13" strokeLinecap="round"
            className="stroke-[#7C3AED] transition-all duration-700"
            strokeDasharray={c} strokeDashoffset={c - (c * p) / 100} />
        </svg>
        <div className="absolute inset-0 flex flex-col items-center justify-center">
          <span className="text-[30px] leading-none font-extrabold text-[#7C3AED] dark:text-[#A78BFA]">{p}%</span>
          <span className="text-[11px] font-bold text-[#5B6472] dark:text-slate-400 mt-1">completed</span>
        </div>
      </div>
      <div className="flex justify-center gap-3 mt-3 text-[11px] whitespace-nowrap font-semibold">
        <span className="flex items-center gap-1.5"><span className="w-2.5 h-2.5 rounded-full bg-[#7C3AED]" />Completed — {done}</span>
        <span className="flex items-center gap-1.5"><span className="w-2.5 h-2.5 rounded-full bg-[#DDD6FE]" />Pending — {Math.max(0, total - done)}</span>
      </div>
      <p className="mt-auto pt-4"><span className="block rounded-xl bg-[#F5F3FF] dark:bg-white/5 px-3 py-2.5 text-[12px] font-semibold text-center">{done} of {total} users finished today's task.</span></p>
    </>
  );
}

const KIND = {
  task_submitted: ['Task', 'bg-green-50 dark:bg-green-900/20 text-green-700 dark:text-green-300'],
  task_done: ['Task', 'bg-green-50 dark:bg-green-900/20 text-green-700 dark:text-green-300'],
  task_toggled: ['Task', 'bg-green-50 dark:bg-green-900/20 text-green-700 dark:text-green-300'],
  roadmap_generated: ['Roadmap', 'bg-[#7C3AED] text-white'],
  user_registered: ['User', 'bg-[#EDE9FE] dark:bg-[#2E1065] text-[#7C3AED] dark:text-[#A78BFA]'],
};

export default function AdminDashboard() {
  const [s, setS] = useState(null); const [offline, setOffline] = useState(false);
  const [provider, setProvider] = useState(null);
  const [range, setRange] = useState(7);
  const [testing, setTesting] = useState(false);
  const [testResult, setTestResult] = useState(null);
  useEffect(() => {
    api.adminStats().then(setS).catch(() => setOffline(true));
    Promise.all([api.adminProviders(), api.adminCustomModels().catch(() => [])]).then(([d, models]) => {
      const list = d.providers || []; const activeId = d.active_provider;
      const custom = (Array.isArray(models) ? models : []).find(m => m.id === activeId);
      if (custom) setProvider({ name: custom.display_name || custom.model, display_name: custom.display_name, provider: custom.provider, provider_name: custom.provider_name, model: custom.model, active_model: custom.model, key_set: custom.key_set, status: custom.status, custom: true });
      else { const active = list.find(p => p.slug === activeId); if (active) setProvider(active); }
    }).catch(() => {});
  }, []);
  const runTest = async () => {
    setTesting(true); setTestResult(null);
    try {
      const r = await api.adminTestActiveProvider();
      setTestResult({ ...r, at: new Date() });
      if (provider) setProvider({ ...provider, status: r.ok ? 'ok' : 'down' });
    } catch (e) {
      setTestResult({ ok: false, error: e.message || 'Test failed', at: new Date() });
    } finally { setTesting(false); }
  };
  const cards = [
    ['total_users', 'Total users', s?.total_users ?? 0, I.users],
    ['roadmaps_in_library', 'Roadmaps in library', s?.roadmaps_in_library ?? 0, I.library],
    ['roadmaps_generated', 'Roadmaps generated', s?.roadmaps_generated ?? 0, I.sparkles],
    ['tasks_submitted_today', 'Tasks submitted today', s?.tasks_submitted_today ?? 0, I.tasks],
    ['active_users_7d', 'Active users (7 days)', s?.active_users_7d ?? 0, I.reports],
  ];
  const activity = s?.recent_activity || [];
  const series = (s?.roadmap_activity || []).slice(-range);
  const byType = s?.roadmaps_by_type || [];
  const mostUsed = s?.most_used || [];
  const maxUses = Math.max(1, ...mostUsed.map(m => m.uses || 0));
  const done = s?.today_progress?.done || 0, total = s?.today_progress?.total || 0;
  const percent = s?.today_progress?.percent || 0;
  const operational = provider && provider.key_set && provider.status !== 'down' && testResult?.ok !== false;
  return <AdminPage>
    <AdminHeader eyebrow="ADMIN · OVERVIEW" title="Dashboard" subtitle="Users, roadmaps, tasks and the active model — at a glance.">
      <StatusPill tone={offline ? 'down' : 'ok'}>{offline ? 'Backend offline' : 'System online'}</StatusPill>
    </AdminHeader>
    {offline && <p className="text-xs text-amber-600 font-semibold mt-1">Backend not reachable — no data to show right now. Please try again.</p>}

    {/* 5 stat boxes with real trend pills */}
    <div className="grid grid-cols-2 md:grid-cols-5 gap-3 md:gap-4 mt-4 md:mt-6 auto-rows-fr items-stretch">
      {cards.map(([key, label, value, Icon], i) => (
        <div key={key} className={`${adminCard} p-4 h-full flex flex-col ${i === cards.length - 1 ? 'col-span-2 md:col-span-1' : ''}`}>
          <span className={chip}>{Icon({ width: 19, height: 19 })}</span>
          <p className="text-[26px] md:text-[28px] font-extrabold leading-tight mt-3">{value}</p>
          <p className="text-xs font-semibold text-[#5B6472] dark:text-slate-400">{label}</p>
          <p className="mt-auto pt-2.5"><TrendPill trend={s?.trends?.[key]} /></p>
        </div>
      ))}
    </div>

    {/* Roadmap activity + by type + task completion */}
    <div className="grid lg:grid-cols-12 gap-4 md:gap-5 mt-4 md:mt-6 items-stretch auto-rows-fr">
      <section className={`${card} lg:col-span-5`}>
        <div className="flex items-start justify-between gap-3 flex-wrap">
          <div>
            <h2 className="font-extrabold text-[15px]">Roadmap activity</h2>
            <p className={muted}>Roadmaps generated per day</p>
          </div>
          <div className="flex rounded-full bg-[#F5F3FF] dark:bg-white/5 p-1 text-[12px] font-bold">
            {[7, 30].map(n => (
              <button key={n} onClick={() => setRange(n)}
                className={`px-3 py-1.5 rounded-full transition-colors ${range === n ? 'bg-[#EDE9FE] dark:bg-[#2E1065] text-[#7C3AED] dark:text-[#A78BFA]' : 'text-[#5B6472] dark:text-slate-400'}`}>
                Last {n} days
              </button>
            ))}
          </div>
        </div>
        {series.length ? <LineChart data={series} /> : <p className={`${muted} mt-4`}>No roadmap activity yet.</p>}
      </section>

      <section className={`${card} lg:col-span-4`}>
        <h2 className="font-extrabold text-[15px]">Roadmaps by type</h2>
        <p className={muted}>Share of generated roadmaps</p>
        <TypeDonut rows={byType} />
      </section>

      <section className={`${card} lg:col-span-3`}>
        <h2 className="font-extrabold text-[15px]">Task completion</h2>
        <p className={muted}>Today's submission progress</p>
        <TaskDonut percent={percent} done={done} total={total} />
      </section>
    </div>

    {/* Recent activity + most used + provider status */}
    <div className="grid lg:grid-cols-3 gap-4 md:gap-5 mt-4 md:mt-6 items-stretch auto-rows-fr">
      <section className={card}>
        <div className="flex items-center justify-between gap-3">
          <h2 className="font-extrabold text-[15px]">Recent activity</h2>
          <Link to="/admin/reports" className="text-[#7C3AED] dark:text-[#A78BFA] text-[13px] font-bold shrink-0">View all →</Link>
        </div>
        {activity.length === 0
          ? <p className={`${muted} mt-3`}>No activity yet — roadmaps generated and tasks submitted will appear here.</p>
          : <div className="mt-3 divide-y divide-[#F1ECFD] dark:divide-white/5">
            {activity.slice(0, 3).map((a, i) => {
              const [pillLabel, pillCls] = KIND[a.kind] || ['Activity', 'bg-[#F5F3FF] dark:bg-white/5 text-[#5B6472] dark:text-slate-400'];
              return <div key={a.id || i} className="flex items-center gap-3 py-3">
                <span className="w-9 h-9 rounded-full bg-[#EDE9FE] dark:bg-[#2E1065] text-[#7C3AED] dark:text-[#A78BFA] flex items-center justify-center text-xs font-extrabold shrink-0">{(a.user_name || '?')[0]}</span>
                <div className="min-w-0 flex-1">
                  <p className="text-sm font-semibold leading-snug">{a.detail}</p>
                  <p className="text-xs text-[#5B6472] dark:text-slate-400 mt-0.5">{a.user_name || 'System'} · {a.created_at}</p>
                </div>
                <span className={`${pillCls} text-[11px] font-extrabold px-2.5 py-1 rounded-full shrink-0`}>{pillLabel}</span>
              </div>;
            })}
          </div>}
      </section>

      <section className={card}>
        <h2 className="font-extrabold text-[15px]">Most used roadmap</h2>
        <p className={muted}>By total generations</p>
        {mostUsed.length === 0
          ? <p className={`${muted} mt-3`}>No roadmap used yet.</p>
          : <div className="mt-3 space-y-4">
            {mostUsed.map((m, i) => (
              <div key={m.slug || m.title} className="flex items-center gap-3">
                <span className="w-9 h-9 rounded-xl flex items-center justify-center shrink-0 text-white" style={{ background: SEG[i % SEG.length] }}>
                  {I.roadmap({ width: 17, height: 17 })}
                </span>
                <div className="min-w-0 w-[42%]">
                  <p className="text-sm font-bold truncate">{m.title}</p>
                  <p className="text-[11px] text-[#5B6472] dark:text-slate-400">{m.uses} uses · {m.weeks} weeks · {m.days} days</p>
                </div>
                <div className="flex-1 h-2 rounded-full bg-[#EDE9FE] dark:bg-white/10 overflow-hidden">
                  <i className="block h-full rounded-full" style={{ width: `${Math.max(6, ((m.uses || 0) / maxUses) * 100)}%`, background: SEG[i % SEG.length] }} />
                </div>
                <span className="text-sm font-extrabold w-6 text-right shrink-0">{m.uses}</span>
              </div>
            ))}
          </div>}
        <Link to="/admin/roadmaps" className="mt-auto pt-4 text-[#7C3AED] dark:text-[#A78BFA] text-[13px] font-bold">View library →</Link>
      </section>

      <section className={card}>
        <div className="flex items-center justify-between gap-3">
          <h2 className="font-extrabold text-[15px]">Provider status</h2>
          <StatusPill tone={operational ? 'ok' : 'warn'}>{operational ? '● Operational' : '● Check needed'}</StatusPill>
        </div>
        <div className="flex items-center gap-3 mt-4">
          <ProviderLogo m={provider || {name:'Hunar'}} size={40} />
          <div className="min-w-0">
            <p className="font-bold text-[15px] leading-snug truncate">{provider ? `${provider.name} · ${provider.active_model || ''}` : '—'}</p>
            <p className={muted}>{provider ? (provider.custom ? 'Custom model · key set' : provider.key_set ? 'Key set' : 'No key set yet') : 'No provider data yet.'}</p>
          </div>
        </div>
        <div className="mt-4 space-y-2.5 text-[13px]">
          <p className="flex items-center gap-2">
            <span className={provider?.key_set ? 'text-green-600' : 'text-amber-500'}>{I.check({ width: 15, height: 15 })}</span>
            <span className="flex-1 font-semibold">API key</span>
            <span className={`font-bold ${provider?.key_set ? 'text-green-600 dark:text-green-400' : 'text-amber-500'}`}>{provider?.key_set ? 'Connected' : 'Not set'}</span>
          </p>
          <p className="flex items-center gap-2">
            <span className={testResult?.ok ? 'text-green-600' : 'text-[#9CA3AF]'}>{I.check({ width: 15, height: 15 })}</span>
            <span className="flex-1 font-semibold">Latency</span>
            <span className="font-bold">{testResult?.ok && testResult.latency_ms != null ? `${Math.round(testResult.latency_ms)} ms` : '—'}</span>
          </p>
          <p className="flex items-center gap-2">
            <span className={testResult ? (testResult.ok ? 'text-green-600' : 'text-red-500') : 'text-[#9CA3AF]'}>{I.check({ width: 15, height: 15 })}</span>
            <span className="flex-1 font-semibold">Last checked</span>
            <span className="font-bold">{testResult ? testResult.at.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }) : 'Not checked yet'}</span>
          </p>
        </div>
        {testResult && !testResult.ok && <p className="text-[12px] font-semibold text-red-600 dark:text-red-400 mt-3 break-words">{testResult.error || 'Provider test failed.'}</p>}
        {testResult?.ok && <p className="text-[12px] font-semibold text-green-700 dark:text-green-300 mt-3">Provider replied OK.</p>}
        <div className="flex gap-2 mt-auto pt-5">
          <button onClick={runTest} disabled={testing || !provider}
            className="flex-1 bg-[#7C3AED] hover:bg-[#6D28D9] disabled:opacity-60 text-white text-[13px] font-bold px-4 py-2.5 rounded-full transition-colors">
            {testing ? 'Testing…' : 'Test provider'}
          </button>
          <Link to="/admin/providers" className="flex-1 text-center bg-[#EDE9FE] dark:bg-[#2E1065] text-[#7C3AED] dark:text-[#A78BFA] text-[13px] font-bold px-4 py-2.5 rounded-full">View details</Link>
        </div>
      </section>
    </div>

    <div className={`${adminCard} p-5 mt-4 md:mt-6 flex flex-wrap items-center gap-3`}>
      <p className="flex-1 min-w-[220px] text-sm font-semibold">Quick actions — jump straight to the work that matters today.</p>
      <Link to="/admin/reports" className="bg-[#7C3AED] text-white text-[13px] font-bold px-4 py-2.5 rounded-full">Today's reports</Link>
      <Link to="/admin/users" className="bg-[#EDE9FE] dark:bg-[#2E1065] text-[#7C3AED] dark:text-[#A78BFA] text-[13px] font-bold px-4 py-2.5 rounded-full">Manage users</Link>
      <Link to="/admin/settings" className="bg-[#EDE9FE] dark:bg-[#2E1065] text-[#7C3AED] dark:text-[#A78BFA] text-[13px] font-bold px-4 py-2.5 rounded-full">Admin settings</Link>
    </div>
  </AdminPage>
}
