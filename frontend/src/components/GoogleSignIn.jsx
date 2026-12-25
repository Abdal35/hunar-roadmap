import { useEffect, useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import api, { saveAuth } from '../api';

// Real Google sign-in button (Google Identity Services). Rendered ONLY when
// the admin has saved a Google Client ID — never a dead/fake button.
export default function GoogleSignIn({ label = 'Sign in with Google', onError, compact }) {
  const [clientId, setClientId] = useState('');
  const btnRef = useRef(null);
  const nav = useNavigate();

  useEffect(() => {
    api.authConfig().then(c => setClientId(c.google_client_id || '')).catch(() => {});
  }, []);

  useEffect(() => {
    if (!clientId || !btnRef.current) return;
    const render = () => {
      if (!window.google?.accounts?.id) return;
      window.google.accounts.id.initialize({
        client_id: clientId,
        callback: async (resp) => {
          try {
            const d = await api.googleLogin(resp.credential);
            saveAuth(d.token, d.user);
            nav('/');
          } catch (e) { onError && onError(e.message || 'Google sign-in failed'); }
        },
      });
      window.google.accounts.id.renderButton(btnRef.current, {
        theme: 'outline', size: 'large', width: btnRef.current.offsetWidth || 320,
        text: label.startsWith('Sign up') ? 'signup_with' : 'signin_with',
        shape: 'pill',
      });
    };
    if (window.google?.accounts?.id) { render(); return; }
    const s = document.createElement('script');
    s.src = 'https://accounts.google.com/gsi/client';
    s.async = true;
    s.onload = render;
    document.head.appendChild(s);
  }, [clientId]);

  if (!clientId) return null;
  return <>
    <div className={`flex items-center gap-3 my-4 ${compact ? 'md:my-2.5' : ''}`}>
      <span className="flex-1 h-px bg-[#DDD6FE]" />
      <span className="text-xs text-[#5B6472]">or continue with</span>
      <span className="flex-1 h-px bg-[#DDD6FE]" />
    </div>
    <div ref={btnRef} className="flex justify-center" />
  </>;
}
