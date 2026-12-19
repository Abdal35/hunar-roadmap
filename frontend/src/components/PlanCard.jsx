import { useState } from 'react';
import I from './icons';

/** Plan section (Settings + Profile): shows the current plan and the Pro
upgrade option. Pro is a PAID plan — payment is required to upgrade — but
no price is set yet and no payment is wired up: the owner will set the
price and premium features later. Clicking upgrade only shows the
coming-soon message; nothing is charged and nothing breaks.
Free features listed are the real features every account has today;
Pro lines stay honest (coming soon, nothing promised that does not exist). */
const FREE_FEATURES = [
  'Personal day-by-day roadmap',
  'Chat with your roadmap agent',
  'Daily tasks & progress report',
  'Pending-task reminders',
];
const PRO_FEATURES = [
  'Premium features — coming soon',
  'Payment will be required to upgrade',
  'Price will be set by the owner',
];

function FeatureList({ items }) {
  return <ul className="mt-3 space-y-2">
    {items.map(f => <li key={f} className="flex items-start gap-2 text-[13px] font-medium text-[#5B6472] dark:text-slate-300">
      <span className="mt-0.5 w-[18px] h-[18px] rounded-full bg-[#EDE9FE] dark:bg-[#2E1065] text-[#7C3AED] dark:text-[#8B5CF6] flex items-center justify-center shrink-0">{I.check({ width: 11, height: 11 })}</span>
      <span>{f}</span>
    </li>)}
  </ul>;
}

export default function PlanCard({ plan }) {
  const current = (plan || 'free').toLowerCase();
  const [msg, setMsg] = useState('');
  return <div className="h-full flex flex-col">
    <div className="grid sm:grid-cols-2 gap-3 flex-1">
      <div className="rounded-2xl border border-[#DDD6FE] dark:border-[#262640] bg-white dark:bg-[#151522] p-4 h-full flex flex-col">
        <div className="flex items-center justify-between gap-2">
          <p className="font-extrabold">Free</p>
          {current === 'free' && <span className="text-xs font-bold text-white bg-[#7C3AED] rounded-full px-2.5 py-1">Current plan</span>}
        </div>
        <p className="text-[13px] text-[#5B6472] dark:text-slate-400 mt-1.5">Your personal roadmap, chat, tasks and progress — free.</p>
        <p className="text-sm font-bold mt-2">Free</p>
        <FeatureList items={FREE_FEATURES} />
        <div className="mt-auto pt-3">
          <div className="bg-[#F5F3FF] dark:bg-white/5 border border-[#EDE9FE] dark:border-[#262640] rounded-xl px-3 py-2 text-[12.5px] font-semibold text-[#5B6472] dark:text-slate-300">
            {current === 'free' ? 'You are using the Free plan' : 'Included in every account'}
          </div>
        </div>
      </div>
      <div className="rounded-2xl border border-[#DDD6FE] dark:border-[#262640] bg-white dark:bg-[#151522] p-4 h-full flex flex-col">
        <div className="flex items-center justify-between gap-2">
          <p className="font-extrabold">Pro</p>
          <span className="text-xs font-bold text-[#7C3AED] dark:text-[#8B5CF6] bg-[#EDE9FE] dark:bg-[#2E1065] rounded-full px-2.5 py-1">Paid plan</span>
        </div>
        <p className="text-[13px] text-[#5B6472] dark:text-slate-400 mt-1.5">Premium features, coming soon. Payment will be required to upgrade.</p>
        <p className="text-sm font-bold mt-2">Price: Coming soon</p>
        <FeatureList items={PRO_FEATURES} />
        <div className="mt-auto pt-3">
          <button type="button" onClick={() => setMsg('Pro is coming soon — premium features and payment will be available soon. The price will be set by the owner.')} className="w-full bg-[#7C3AED] text-white font-bold py-2.5 rounded-full text-sm">Upgrade to Pro</button>
        </div>
      </div>
    </div>
    {msg && <p className="text-sm font-semibold text-[#7C3AED] dark:text-[#8B5CF6] mt-3">{msg}</p>}
  </div>
}
