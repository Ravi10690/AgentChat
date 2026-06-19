/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  theme: {
    extend: {
      fontFamily: {
        // Prose / human language
        sans: ['"Hanken Grotesk"', 'system-ui', 'sans-serif'],
        // Machine chrome / telemetry / code
        mono: ['"JetBrains Mono"', '"Fira Code"', 'monospace'],
      },
      colors: {
        /* ── Command Deck surfaces (themed via CSS vars; see index.css) ── */
        void:          'var(--c-void)',    // deepest backdrop
        'deck-rail':   'var(--c-rail)',    // sidebar
        'deck-canvas': 'var(--c-canvas)',  // chat area
        'deck-panel':  'var(--c-panel)',   // cards / surfaces
        'deck-panel2': 'var(--c-panel2)',  // elevated
        'deck-line':   'var(--c-line)',

        /* Foreground "ink" — flips dark↔light with the theme. Replaces
           literal `white`, so text/bg/border-fg utilities re-skin. */
        fg: 'rgb(var(--fg) / <alpha-value>)',

        /* ── Phosphor signal palette (theme-independent brand) ─── */
        amber: '#ffb454',   // primary / brand
        live:  '#43d17a',   // online / success
        cyan:  '#4fd1e0',   // running / info
        alert: '#ff6157',   // error / deny
        viol:  '#b48cff',   // remember / persistent

        /* ── Legacy aliases (kept so untouched files re-skin) ──── */
        sidebar:   'var(--c-rail)',
        'chat-bg': 'var(--c-canvas)',
        'input-bg': 'var(--c-panel2)',
        'msg-user': 'var(--c-panel2)',
        'modal-bg': 'var(--c-panel)',
        accent:    '#ffb454',
      },
      boxShadow: {
        'glow-amber': '0 0 0 1px rgba(255,180,84,0.25), 0 0 22px -4px rgba(255,180,84,0.45)',
        'glow-live':  '0 0 12px -2px rgba(67,209,122,0.6)',
        'panel':      '0 18px 50px -12px rgba(0,0,0,0.7)',
      },
      animation: {
        'spin-slow':  'spin 1.5s linear infinite',
        'led':        'led 1.6s ease-in-out infinite',
        'blink':      'blink 1.05s step-end infinite',
        'scan':       'scan 7s linear infinite',
        'boot':       'boot 0.5s ease-out both',
        'rise':       'rise 0.45s cubic-bezier(0.22,1,0.36,1) both',
        'bar':        'bar 1.1s ease-in-out infinite',
      },
      keyframes: {
        led:   { '0%,100%': { opacity: '1' }, '50%': { opacity: '0.35' } },
        blink: { '0%,100%': { opacity: '1' }, '50%': { opacity: '0' } },
        scan:  { '0%': { transform: 'translateY(-120%)' }, '100%': { transform: 'translateY(120vh)' } },
        boot:  { from: { opacity: '0', filter: 'blur(6px)' }, to: { opacity: '1', filter: 'blur(0)' } },
        rise:  { from: { opacity: '0', transform: 'translateY(8px)' }, to: { opacity: '1', transform: 'translateY(0)' } },
        bar:   { '0%,100%': { transform: 'scaleY(0.35)' }, '50%': { transform: 'scaleY(1)' } },
      },
    },
  },
  plugins: [],
}
