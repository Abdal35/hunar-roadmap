import { useState } from 'react';

/** Plan section (Settings + Profile): shows the current plan and the Pro
upgrade option. Pro is a PAID plan — payment is required to upgrade — but
no price is set yet and no payment is wired up: the owner will set the
price and premium features later. Clicking upgrade only shows the
coming-soon message; nothing is charged and nothing breaks. */
export default function PlanCard({ plan }) {
  const current = (plan || 'free').toLowerCase();
  const [msg, setMsg] = useState('');
  return <div>
    <div className="grid sm:grid-cols-2 gap-3">
      <div className="rounded-2xl border border-[#DDD6FE] dark:border-[#262640] bg-white dark:bg-[#151522] p-4 h-full flex flex-col">
        <div className="flex items-center justify-between">
          <p className="font-extrabold">Free</p>
          {current === 'free' && <span className="text-xs font-bold text-white bg-[#7C3AED] rounded-full px-2.5 py-1">Current plan</span>}
        </div>
        <p className="text-[13px] text-[#5B6472] dark:text-slate-400 mt-1.5">Your personal roadmap, chat, tasks and progress — free.</p>
        <p className="text-sm font-bold mt-2">Free</p>
      </div>
      <div className="rounded-2xl border border-[#DDD6FE] dark:border-[#262640] bg-white dark:bg-[#151522] p-4 h-full flex flex-col">
        <div className="flex items-center justify-between">
          <p className="font-extrabold">Pro</p>
          <span className="text-xs font-bold text-[#7C3AED] dark:text-[#8B5CF6] bg-[#EDE9FE] dark:bg-[#2E1065] rounded-full px-2.5 py-1">Paid plan</span>
        </div>
        <p className="text-[13px] text-[#5B6472] dark:text-slate-400 mt-1.5">Premium features, coming soon. Payment will be required to upgrade.</p>
        <p className="text-sm font-bold mt-2">Price: Coming soon</p>
        <div className="h-3"/><button type="button" onClick={() => setMsg('Pro is coming soon — premium features and payment will be available soon. The price will be set by the owner.')} className="mt-auto pt-0 w-full bg-[#7C3AED] text-white font-bold py-2.5 rounded-full text-sm">Upgrade to Pro</button>
      </div>
    </div>
    {msg && <p className="text-sm font-semibold text-[#7C3AED] dark:text-[#8B5CF6] mt-3">{msg}</p>}
  </div>
}
