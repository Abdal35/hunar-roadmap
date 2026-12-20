import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'

// Link-preview crawlers (WhatsApp/Facebook/Twitter) need an ABSOLUTE
// og:image / og:url. The live domain is not fixed (Codespace URL changes,
// final hosting domain is set later), so resolve it at serve/build time:
//   1. SITE_URL / VITE_SITE_URL env (set this on the final hosting), else
//   2. the GitHub Codespaces forwarded URL for port 5173, else
//   3. leave the root-relative path in index.html untouched.
function siteUrl() {
  const fromEnv = process.env.SITE_URL || process.env.VITE_SITE_URL
  if (fromEnv) return fromEnv.replace(/\/+$/, '')
  const { CODESPACE_NAME, GITHUB_CODESPACES_PORT_FORWARDING_DOMAIN } = process.env
  if (CODESPACE_NAME && GITHUB_CODESPACES_PORT_FORWARDING_DOMAIN) {
    return `https://${CODESPACE_NAME}-5173.${GITHUB_CODESPACES_PORT_FORWARDING_DOMAIN}`
  }
  return ''
}

const absolutePreviewUrls = {
  name: 'hunar-absolute-preview-urls',
  transformIndexHtml(html) {
    const base = siteUrl()
    if (!base) return html
    return html
      .replaceAll('content="/og-preview.jpg"', `content="${base}/og-preview.jpg"`)
      .replace('property="og:url" content="/"', `property="og:url" content="${base}/"`)
  },
}

export default defineConfig({
  plugins: [react(), tailwindcss(), absolutePreviewUrls],
  server: { port: 5173, proxy: { '/api': { target: 'http://localhost:8000', changeOrigin: true } } }
})
