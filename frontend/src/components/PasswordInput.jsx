import { useState } from 'react';
import I from './icons';

// Eye toggle for every password / secret field (Google style):
// hidden state shows eye-off (tedhi line), click shows the password and
// the line goes away, click again hides it with the line back.
export function EyeToggle({ show, onToggle, className = '' }) {
  return <button type="button" tabIndex={-1} onClick={onToggle}
    aria-label={show ? 'Hide password' : 'Show password'} title={show ? 'Hide password' : 'Show password'}
    className={`flex cursor-pointer text-[#94A3B8] hover:text-[#7C3AED] transition-colors ${className}`}>
    {show ? I.eye({ width: 18, height: 18 }) : I.eyeOff({ width: 18, height: 18 })}
  </button>;
}

/** Drop-in replacement for <input type="password"> with the eye toggle.
 *  Pass the same className the input had; the wrapper takes layout
 *  classes (flex-1, md:col-span-2, w-full...) via wrapClassName. */
export default function PasswordInput({ className = '', wrapClassName = '', ...props }) {
  const [show, setShow] = useState(false);
  return <div className={`relative ${wrapClassName}`}>
    <input {...props} type={show ? 'text' : 'password'} className={className} style={{ paddingRight: 44 }} />
    <EyeToggle show={show} onToggle={() => setShow(!show)}
      className="absolute right-3.5 top-1/2 -translate-y-1/2" />
  </div>;
}
