import type { Config } from 'tailwindcss'

const config: Config = {
  content: [
    './pages/**/*.{js,ts,jsx,tsx,mdx}',
    './components/**/*.{js,ts,jsx,tsx,mdx}',
    './app/**/*.{js,ts,jsx,tsx,mdx}',
    './src/**/*.{js,ts,jsx,tsx,mdx}',
  ],
  theme: {
    extend: {
      colors: {
        'bg-void': '#07080b',
        'bg-base': '#0a0b0f',
        'bg-surface': '#12151c',
        'bg-raised': '#111318',
        'bg-overlay': '#181c24',
        'bg-hover': 'rgba(255,255,255,0.04)',
        'line': '#1e2330',
        'line-bright': '#2a3344',
        'txt-primary': '#f1f5f9',
        'txt-secondary': '#94a3b8',
        'txt-muted': '#475569',
        'txt-accent': '#818cf8',
        'blue': '#3b82f6',
        'teal': '#14b8a6',
        'amber': '#f59e0b',
        'rose': '#ef4444',
        'violet': '#a855f7',
        'emerald': '#10b981',
        'sky': '#0ea5e9',
      },
      fontFamily: {
        sans: ['var(--font-inter)', 'Inter', 'system-ui', 'sans-serif'],
        mono: ['var(--font-jetbrains)', 'JetBrains Mono', 'monospace'],
      },
      borderRadius: {
        sm: '5px',
        md: '9px',
        lg: '13px',
        xl: '18px',
      },
      spacing: {
        'sidebar': '256px',
        'header': '56px',
      },
      transitionTimingFunction: {
        smooth: 'cubic-bezier(0.4, 0, 0.2, 1)',
      },
      transitionDuration: {
        smooth: '180ms',
      },
      boxShadow: {
        'glow-blue': '0 0 16px rgba(59,130,246,0.35)',
        'glow-teal': '0 0 16px rgba(20,184,166,0.35)',
        'glow-amber': '0 0 16px rgba(245,158,11,0.35)',
      },
    },
  },
  plugins: [],
}

export default config
