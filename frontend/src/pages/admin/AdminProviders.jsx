import { useEffect, useState } from 'react';
import api from '../../api';
import { AdminPage, AdminHeader } from '../../components/AdminUI';
import ProviderLogo from '../../components/ProviderLogo';
import PasswordInput from '../../components/PasswordInput';

const card = 'bg-white dark:bg-[#151522] border border-[#DDD6FE] dark:border-[#262640] rounded-2xl shadow-sm';
const inputCls = 'w-full bg-[#F5F3FF] dark:bg-white/5 border border-[#DDD6FE] dark:border-[#262640] rounded-xl px-3 py-2.5 text-sm outline-none focus:border-[#7C3AED]';
const btnPrimary = 'bg-[#7C3AED] text-white font-bold px-5 py-2.5 rounded-full text-sm disabled:opacity-60';
const btnGhost = 'border border-[#DDD6FE] dark:border-[#262640] font-bold px-4 py-2.5 rounded-full text-sm disabled:opacity-60';

function StatusPill({ status, label }) {
  const map = {
    ok: 'bg-green-50 dark:bg-green-900/20 text-green-700 dark:text-green-300',
    down: 'bg-red-50 dark:bg-red-900/20 text-red-700 dark:text-red-300',
    unknown: 'bg-[#F5F3FF] dark:bg-white/5 text-[#5B6472] dark:text-slate-400',
  };
  return <span className={'text-[11px] font-bold px-2.5 py-1 rounded-full ' + (map[status] || map.unknown)}>{label}</span>;
}

export default function AdminProviders() {
  const [data, setData] = useState(null);           // {active_provider, providers, presets}
  const [models, setModels] = useState([]);
  const [offline, setOffline] = useState(false);
  const [msg, setMsg] = useState(null);             // {ok, text}
  const [busy, setBusy] = useState({});
  const [keys, setKeys] = useState({});             // slug -> typed key (never prefilled)
  const [testRes, setTestRes] = useState({});       // slug -> {ok, latency_ms?, error?}
  const [manualModel, setManualModel] = useState({}); // slug -> typed model id
  const [editing, setEditing] = useState(null);     // custom-model slug being edited
  const [editForm, setEditForm] = useState({});

  // ---- easy-add (3-step) ----
  const [showAdd, setShowAdd] = useState(false);
  const [addPreset, setAddPreset] = useState(null); // preset key or 'custom'
  const [addKey, setAddKey] = useState('');
  const [addBaseUrl, setAddBaseUrl] = useState('');
  const [fetched, setFetched] = useState(null);     // {ok, models[] | error}
  const [addModel, setAddModel] = useState('');
  const [addManual, setAddManual] = useState(false);
  const [addName, setAddName] = useState('');
  const [advanced, setAdvanced] = useState(false);
  const [advForm, setAdvForm] = useState({ provider: 'kimi', base_url: '', model: '', api_key: '', display_name: '' });

  const load = async () => {
    try {
      const [p, m] = await Promise.all([api.adminProviders(), api.adminCustomModels()]);
      // Guard unexpected shapes so the page never crashes on bad data.
      setData(p && Array.isArray(p.providers) ? p : { providers: [], presets: [] });
      setModels(Array.isArray(m) ? m : (Array.isArray(m?.models) ? m.models : []));
      setOffline(false);
    } catch { setOffline(true); }
  };
  useEffect(() => { load(); }, []);

  const run = async (key, fn) => {
    setBusy((b) => ({ ...b, [key]: true })); setMsg(null);
    try { const r = await fn(); await load(); return r; }
    catch (e) { setMsg({ ok: false, text: e.message || 'Request failed' }); return null; }
    finally { setBusy((b) => ({ ...b, [key]: false })); }
  };

  const saveKey = (slug) => run('key:' + slug, async () => {
    const k = (keys[slug] || '').trim();
    if (!k) { setMsg({ ok: false, text: 'Paste an API key first.' }); return null; }
    await api.adminSetProviderKey(slug, k);
    setKeys((x) => ({ ...x, [slug]: '' }));
    setMsg({ ok: true, text: 'Key saved (encrypted). It is never shown again.' });
  });

  const activate = (slug) => run('act:' + slug, async () => {
    await api.adminActivateProvider(slug);
    setMsg({ ok: true, text: 'Active provider changed — chat and roadmaps now use it.' });
  });

  const setModel = (slug, model) => run('model:' + slug, async () => {
    await api.adminSetProviderModel(slug, model);
    setMsg({ ok: true, text: 'Model updated for ' + slug + '.' });
  });

  const test = async (slug) => {
    setBusy((b) => ({ ...b, ['test:' + slug]: true }));
    try {
      const r = await api.adminTestProvider(slug);
      setTestRes((x) => ({ ...x, [slug]: r }));
      await load();
    } catch (e) {
      setTestRes((x) => ({ ...x, [slug]: { ok: false, error: e.message || 'Test failed' } }));
    } finally { setBusy((b) => ({ ...b, ['test:' + slug]: false })); }
  };

  const fetchModels = async () => {
    if (!addPreset) { setMsg({ ok: false, text: 'Pick a provider first (step 1).' }); return; }
    if (!addKey.trim()) { setMsg({ ok: false, text: 'Paste the API key first (step 2).' }); return; }
    const base = addPreset === 'custom' ? addBaseUrl.trim() : undefined;
    setBusy((b) => ({ ...b, fetch: true })); setFetched(null); setMsg(null);
    try {
      const r = await api.adminFetchProviderModels(addPreset, addKey.trim(), base);
      setFetched(r);
      if (r.ok && r.models && r.models.length) { setAddModel(r.models[0]); setAddName(r.models[0]); }
    } catch (e) {
      setFetched({ ok: false, error: e.message || 'Fetch failed' });
    } finally { setBusy((b) => ({ ...b, fetch: false })); }
  };

  const addCustom = () => run('add', async () => {
    const model = (addManual ? addModel : addModel).trim();
    if (!addPreset) { setMsg({ ok: false, text: 'Pick a provider first.' }); return null; }
    if (!model) { setMsg({ ok: false, text: 'Pick a model from the list, or type one manually.' }); return null; }
    if (!addKey.trim()) { setMsg({ ok: false, text: 'Paste the API key first.' }); return null; }
    const base = addPreset === 'custom' ? addBaseUrl.trim() : undefined;
    const created = await api.adminAddCustomModel({
      provider: addPreset, model, api_key: addKey.trim(),
      base_url: base, display_name: addName.trim() || model,
    });
    setMsg({ ok: true, text: 'Custom model added: ' + (created.display_name || model) });
    setShowAdd(false); setAddPreset(null); setAddKey(''); setAddBaseUrl(''); setFetched(null);
    setAddModel(''); setAddName(''); setAddManual(false);
    return created;
  });

  const addAdvanced = () => run('addAdv', async () => {
    const f = advForm;
    if (!f.model.trim() || !f.api_key.trim()) { setMsg({ ok: false, text: 'Model and API key are required.' }); return null; }
    const created = await api.adminAddCustomModel({
      provider: f.provider, model: f.model.trim(), api_key: f.api_key.trim(),
      base_url: f.base_url.trim() || undefined, display_name: f.display_name.trim() || f.model.trim(),
    });
    setMsg({ ok: true, text: 'Custom model added: ' + (created.display_name || f.model) });
    setAdvForm({ provider: 'kimi', base_url: '', model: '', api_key: '', display_name: '' });
    setShowAdd(false); setAdvanced(false);
    return created;
  });

  const saveEdit = (slug) => run('edit:' + slug, async () => {
    const f = editForm;
    const payload = {
      display_name: (f.display_name || '').trim(),
      base_url: (f.base_url || '').trim(),
      model: (f.model || '').trim(),
      is_active: f.is_active,
    };
    if ((f.api_key || '').trim()) payload.api_key = f.api_key.trim();
    await api.adminUpdateCustomModel(slug, payload);
    setEditing(null);
    setMsg({ ok: true, text: 'Custom model updated.' + (payload.api_key ? '' : ' (Key unchanged.)') });
  });

  const delModel = (slug, name) => {
    if (!window.confirm('Delete custom model "' + name + '"?')) return;
    run('del:' + slug, async () => {
      await api.adminDeleteCustomModel(slug);
      setMsg({ ok: true, text: 'Custom model deleted.' });
    });
  };

  const activateModel = (slug) => run('actm:' + slug, async () => {
    await api.adminActivateCustomModel(slug);
    setMsg({ ok: true, text: 'Custom model is now the active provider.' });
  });

  const presets = (data && data.presets) || [];
  const activeProvider = data ? data.active_provider : 'groq';
  const presetByKey = (k) => presets.find((p) => p.key === k);

  return <AdminPage>
    <AdminHeader eyebrow="ADMIN · LLM PROVIDERS" title="Providers" subtitle="Models, API keys and custom models — all handled here." />
    <p className="text-sm text-[#5B6472] dark:text-slate-400 mt-3">Switch the model, add API keys, and add custom models. Chat and roadmap generation use the <b>active provider</b> — switching takes effect immediately, no restart. Keys are stored encrypted and are never shown.</p>
    {offline && <p className="text-xs text-amber-600 font-semibold mt-2">Backend not reachable.</p>}
    {msg && <div className={'mt-3 rounded-xl p-3.5 text-sm font-semibold ' + (msg.ok ? 'bg-green-50 dark:bg-green-900/20 text-green-700 dark:text-green-300' : 'bg-red-50 dark:bg-red-900/20 text-red-700 dark:text-red-300')}>{msg.text}</div>}

    {/* ---- Built-in providers ---- */}
    <div className="grid grid-cols-1 md:grid-cols-3 gap-4 mt-5">
      {(data ? data.providers : [{ slug: 'groq', name: 'Groq', key_set: false, active_model: 'openai/gpt-oss-120b', known_models: [], status: 'unknown' }]).map((p) => {
        const isActive = p.slug === activeProvider;
        const tr = testRes[p.slug];
        const modelOptions = [...(p.known_models || [])];
        if (p.active_model && !modelOptions.includes(p.active_model)) modelOptions.unshift(p.active_model);
        return <div key={p.slug} className={card + ' p-5 flex flex-col ' + (isActive ? 'ring-2 ring-[#7C3AED]' : '')}>
          <div className="flex items-center justify-between gap-2">
            <h2 className="text-lg font-extrabold flex items-center gap-2.5"><ProviderLogo m={p} size={36}/>{p.name}</h2>
            <div className="flex gap-1.5 flex-wrap justify-end">
              {isActive && <span className="text-[11px] font-bold px-2.5 py-1 rounded-full bg-[#7C3AED] text-white">ACTIVE</span>}
              {p.status === 'down'
                ? <StatusPill status="down" label="Down" />
                : <StatusPill status={p.key_set ? 'ok' : 'unknown'} label={p.key_set ? 'Key set' : 'No key'} />}
            </div>
          </div>
          {p.key_set && p.key_source === 'env' && <p className="text-[11px] text-[#5B6472] dark:text-slate-400 mt-1">Key from server environment — save one here to store it in the DB instead.</p>}
          {p.status === 'down' && p.last_error && <p className="text-[12px] text-red-600 dark:text-red-400 mt-2 font-semibold">Down: {p.last_error}</p>}

          <label className="text-[12px] font-bold text-[#5B6472] dark:text-slate-400 mt-4 mb-1.5 block">Model</label>
          <select className={inputCls} value={p.active_model || ''} onChange={(e) => setModel(p.slug, e.target.value)}>
            {modelOptions.map((m) => <option key={m} value={m}>{m}</option>)}
          </select>
          <div className="flex gap-2 mt-2">
            <input className={inputCls} placeholder="Or type a model id…" value={manualModel[p.slug] || ''} onChange={(e) => setManualModel((x) => ({ ...x, [p.slug]: e.target.value }))} />
            <button className={btnGhost} disabled={busy['model:' + p.slug] || !(manualModel[p.slug] || '').trim()} onClick={() => setModel(p.slug, (manualModel[p.slug] || '').trim())}>Set</button>
          </div>

          <label className="text-[12px] font-bold text-[#5B6472] dark:text-slate-400 mt-4 mb-1.5 block">API key</label>
          <PasswordInput autoComplete="new-password" className={inputCls} placeholder={p.key_set ? 'Saved — paste a new key to replace it' : 'Paste API key…'} value={keys[p.slug] || ''} onChange={(e) => setKeys((x) => ({ ...x, [p.slug]: e.target.value }))} />
          <div className="flex flex-wrap gap-2 mt-3">
            <button className={btnPrimary} disabled={busy['key:' + p.slug] || !(keys[p.slug] || '').trim()} onClick={() => saveKey(p.slug)}>{busy['key:' + p.slug] ? 'Saving…' : 'Save key'}</button>
            <button className={btnGhost} disabled={busy['test:' + p.slug]} onClick={() => test(p.slug)}>{busy['test:' + p.slug] ? 'Testing…' : 'Test'}</button>
            {!isActive && <button className={btnGhost} disabled={busy['act:' + p.slug] || !p.key_set} onClick={() => activate(p.slug)} title={!p.key_set ? 'Add an API key first' : ''}>Make active</button>}
          </div>
          {tr && <p className={'mt-3 text-[13px] font-semibold ' + (tr.ok ? 'text-green-600 dark:text-green-300' : 'text-red-600 dark:text-red-300')}>
            {tr.ok ? `Connection OK — ${tr.latency_ms ?? '?'} ms` : `Failed — ${tr.error || 'unknown error'}`}</p>}
        </div>;
      })}
    </div>

    {/* ---- Custom models ---- */}
    <div className={card + ' p-5 mt-5'}>
      <div className="flex items-center justify-between gap-3 flex-wrap">
        <div>
          <h2 className="text-lg font-extrabold">Custom models</h2>
          <p className="text-[13px] text-[#5B6472] dark:text-slate-400 mt-0.5">Any OpenAI-compatible API. A custom model can be made the active provider, just like Groq or Gemini.</p>
        </div>
        <button className={btnPrimary} onClick={() => { setShowAdd(!showAdd); setMsg(null); }}>{showAdd ? 'Close' : '+ Add custom model'}</button>
      </div>

      {models.length === 0 && !showAdd && <p className="text-sm text-[#5B6472] dark:text-slate-400 mt-4">No custom models yet. Tap “Add custom model” — pick a provider, paste the key, fetch the model list, pick a model.</p>}
      {models.length > 0 && <div className="mt-4 space-y-3">
        {models.map((m) => {
          const isActive = m.id === activeProvider;
          const isEditing = editing === m.slug;
          return <div key={m.slug} className={'border rounded-2xl p-4 ' + (isActive ? 'border-[#7C3AED] ring-1 ring-[#7C3AED]' : 'border-[#EDE9FE] dark:border-white/10')}>
            <div className="flex items-start justify-between gap-3 flex-wrap">
              <div className="flex items-start gap-3 min-w-0">
                <ProviderLogo m={m} size={40}/>
                <div className="min-w-0">
                <p className="font-extrabold text-[15px]">{m.display_name} {isActive && <span className="text-[11px] font-bold px-2.5 py-1 rounded-full bg-[#7C3AED] text-white ml-1 align-middle">ACTIVE</span>}</p>
                <p className="text-[13px] text-[#5B6472] dark:text-slate-400 mt-0.5">{m.provider_name} · <span className="font-mono">{m.model}</span></p>
                <p className="text-[12px] text-[#5B6472] dark:text-slate-400 font-mono break-all">{m.base_url}</p>
                <p className="text-[12px] mt-1 font-semibold">
                  <span className={m.key_set ? 'text-green-600' : 'text-red-600'}>{m.key_set ? 'Key set' : 'No key'}</span>
                  {' · '}<span className={m.status === 'down' ? 'text-red-600' : 'text-[#5B6472] dark:text-slate-400'}>{m.status === 'down' ? 'Down' : m.status === 'ok' ? 'Working' : 'Not tested'}</span>
                  {m.status === 'down' && m.last_error ? ' — ' + m.last_error : ''}
                  {!m.is_active && ' · Disabled'}
                </p>
                </div>
              </div>
              <div className="flex gap-2 flex-wrap">
                <button className={btnGhost} disabled={busy['test:' + m.id]} onClick={() => test(m.id)}>{busy['test:' + m.id] ? 'Testing…' : 'Test'}</button>
                {!isActive && <button className={btnGhost} disabled={busy['actm:' + m.slug] || !m.key_set} onClick={() => activateModel(m.slug)}>Make active</button>}
                <button className={btnGhost} onClick={() => {
                  setEditing(isEditing ? null : m.slug);
                  setEditForm({ display_name: m.display_name, base_url: m.base_url, model: m.model, api_key: '', is_active: m.is_active });
                }}>{isEditing ? 'Cancel' : 'Edit'}</button>
                <button className="border border-red-200 dark:border-red-900/50 text-red-600 font-bold px-4 py-2.5 rounded-full text-sm" disabled={busy['del:' + m.slug]} onClick={() => delModel(m.slug, m.display_name)}>Delete</button>
              </div>
            </div>
            {testRes[m.id] && <p className={'mt-3 text-[13px] font-semibold ' + (testRes[m.id].ok ? 'text-green-600 dark:text-green-300' : 'text-red-600 dark:text-red-300')}>
              {testRes[m.id].ok ? `Connection OK — ${testRes[m.id].latency_ms ?? '?'} ms` : `Failed — ${testRes[m.id].error || 'unknown error'}`}</p>}
            {isEditing && <div className="grid grid-cols-1 md:grid-cols-2 gap-3 mt-4">
              <input className={inputCls} placeholder="Display name" value={editForm.display_name || ''} onChange={(e) => setEditForm((f) => ({ ...f, display_name: e.target.value }))} />
              <input className={inputCls} placeholder="Model id" value={editForm.model || ''} onChange={(e) => setEditForm((f) => ({ ...f, model: e.target.value }))} />
              <input className={inputCls} placeholder="Base URL" value={editForm.base_url || ''} onChange={(e) => setEditForm((f) => ({ ...f, base_url: e.target.value }))} />
              <PasswordInput autoComplete="new-password" className={inputCls} placeholder="API key — leave blank to keep the saved key" value={editForm.api_key || ''} onChange={(e) => setEditForm((f) => ({ ...f, api_key: e.target.value }))} />
              <label className="flex items-center gap-2 text-sm font-semibold col-span-1 md:col-span-2">
                <input type="checkbox" checked={!!editForm.is_active} onChange={(e) => setEditForm((f) => ({ ...f, is_active: e.target.checked }))} /> Enabled
              </label>
              <div className="col-span-1 md:col-span-2">
                <button className={btnPrimary} disabled={busy['edit:' + m.slug]} onClick={() => saveEdit(m.slug)}>{busy['edit:' + m.slug] ? 'Saving…' : 'Save changes'}</button>
              </div>
            </div>}
          </div>;
        })}
      </div>}

      {/* ---- Easy-add: 3 steps ---- */}
      {showAdd && <div className="mt-5 border-t border-[#EDE9FE] dark:border-white/5 pt-5">
        <div className="flex items-center justify-between flex-wrap gap-2">
          <h3 className="font-extrabold">Add a custom model — 3 steps</h3>
          <button className="text-[13px] font-bold text-[#7C3AED]" onClick={() => setAdvanced(!advanced)}>{advanced ? 'Hide advanced form' : 'Advanced form'}</button>
        </div>

        {!advanced && <>
          <p className="text-[12px] font-bold text-[#5B6472] dark:text-slate-400 mt-4 mb-2">STEP 1 — Pick a provider</p>
          <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-4 gap-2">
            {presets.map((pr) => <button key={pr.key} onClick={() => { setAddPreset(pr.key); setFetched(null); setAddModel(''); setAddName(''); }}
              className={'flex items-center gap-2.5 text-left rounded-xl border px-3 py-2.5 text-sm font-bold ' + (addPreset === pr.key ? 'border-[#7C3AED] ring-1 ring-[#7C3AED] bg-[#F5F3FF] dark:bg-[#7C3AED]/10' : 'border-[#DDD6FE] dark:border-[#262640]')}><ProviderLogo m={{provider:pr.key,name:pr.name}} size={28}/>{pr.name}</button>)}
            <button onClick={() => { setAddPreset('custom'); setFetched(null); setAddModel(''); setAddName(''); }}
              className={'text-left rounded-xl border px-3 py-2.5 text-sm font-bold ' + (addPreset === 'custom' ? 'border-[#7C3AED] ring-1 ring-[#7C3AED] bg-[#F5F3FF] dark:bg-[#7C3AED]/10' : 'border-[#DDD6FE] dark:border-[#262640]')}>Custom (own URL)</button>
          </div>
          {addPreset === 'custom' && <input className={inputCls + ' mt-2'} placeholder="Base URL, e.g. https://api.example.com/v1" value={addBaseUrl} onChange={(e) => setAddBaseUrl(e.target.value)} />}

          <p className="text-[12px] font-bold text-[#5B6472] dark:text-slate-400 mt-5 mb-2">STEP 2 — Paste the API key and fetch models</p>
          <div className="flex flex-col sm:flex-row gap-2">
            <PasswordInput autoComplete="new-password" className={inputCls} wrapClassName="flex-1" placeholder="Paste API key…" value={addKey} onChange={(e) => setAddKey(e.target.value)} />
            <button className={btnPrimary} disabled={busy.fetch || !addPreset || !addKey.trim()} onClick={fetchModels}>{busy.fetch ? 'Fetching…' : 'Fetch models'}</button>
          </div>
          {fetched && !fetched.ok && <p className="text-[13px] font-semibold text-red-600 dark:text-red-300 mt-2">Could not fetch the model list — {fetched.error}. You can still type the model id manually below.</p>}
          {fetched && fetched.ok && (fetched.models||[]).length === 0 && <p className="text-[13px] font-semibold text-amber-600 mt-2">The provider returned no models — type the model id manually below.</p>}

          <p className="text-[12px] font-bold text-[#5B6472] dark:text-slate-400 mt-5 mb-2">STEP 3 — Pick a model and add it</p>
          {fetched && fetched.ok && (fetched.models||[]).length > 0 && !addManual
            ? <select className={inputCls} value={addModel} onChange={(e) => { setAddModel(e.target.value); setAddName(e.target.value); }}>
                {(fetched.models||[]).map((m) => <option key={m} value={m}>{m}</option>)}
              </select>
            : <input className={inputCls} placeholder="Model id, e.g. kimi-k2.6" value={addModel} onChange={(e) => { setAddModel(e.target.value); if (!addName) setAddName(e.target.value); }} />}
          <div className="flex flex-col sm:flex-row gap-2 mt-2">
            <input className={inputCls + ' flex-1'} placeholder="Display name (optional)" value={addName} onChange={(e) => setAddName(e.target.value)} />
            {fetched && fetched.ok && (fetched.models||[]).length > 0 && <button className={btnGhost} onClick={() => setAddManual(!addManual)}>{addManual ? 'Use fetched list' : 'Type model manually'}</button>}
          </div>
          <button className={btnPrimary + ' mt-3'} disabled={busy.add || !addPreset || !addModel.trim() || !addKey.trim()} onClick={addCustom}>{busy.add ? 'Adding…' : 'Add model'}</button>
        </>}

        {advanced && <div className="grid grid-cols-1 md:grid-cols-2 gap-3 mt-4">
          <select className={inputCls} value={advForm.provider} onChange={(e) => {
            const pr = presetByKey(e.target.value);
            setAdvForm((f) => ({ ...f, provider: e.target.value, base_url: pr ? pr.base_url : f.base_url }));
          }}>
            {presets.map((pr) => <option key={pr.key} value={pr.key}>{pr.name}</option>)}
            <option value="custom">Custom (own URL)</option>
          </select>
          <input className={inputCls} placeholder="Base URL" value={advForm.base_url} onChange={(e) => setAdvForm((f) => ({ ...f, base_url: e.target.value }))} />
          <input className={inputCls} placeholder="Model id" value={advForm.model} onChange={(e) => setAdvForm((f) => ({ ...f, model: e.target.value }))} />
          <input className={inputCls} placeholder="Display name (optional)" value={advForm.display_name} onChange={(e) => setAdvForm((f) => ({ ...f, display_name: e.target.value }))} />
          <PasswordInput autoComplete="new-password" className={inputCls} wrapClassName="md:col-span-2" placeholder="API key" value={advForm.api_key} onChange={(e) => setAdvForm((f) => ({ ...f, api_key: e.target.value }))} />
          <div className="md:col-span-2"><button className={btnPrimary} disabled={busy.addAdv} onClick={addAdvanced}>{busy.addAdv ? 'Adding…' : 'Add model'}</button></div>
        </div>}
      </div>}
    </div>
  </AdminPage>;
}
