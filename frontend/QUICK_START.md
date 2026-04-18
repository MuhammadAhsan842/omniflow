# OmniFlow Frontend - Quick Start

```bash
# 1. Install dependencies
npm install

# 2. Start development server
npm run dev

# 3. Open browser
# http://localhost:3000

# 4. Login with demo credentials
Email: admin@omniflow.dev
Password: password123
```

## Demo Accounts by Role

```
Super Admin:
  Email: admin@omniflow.dev
  Password: password123
  
Manager:
  Email: manager@omniflow.dev
  Password: password123
  
User:
  Email: user@omniflow.dev
  Password: password123
```

## API Backend

Make sure backend is running:
```bash
cd backend
python -m src.main
# Server running on http://localhost:8000
```

## Common Commands

```bash
npm run dev        # Development server
npm run build      # Production build
npm start          # Start production server
npm run lint       # Run linter
npm run type-check # TypeScript check
npm run format     # Format code
```

## File Structure Quick Reference

```
src/
├── app/           # Pages (Next.js 15 routing)
├── components/    # Reusable UI components
├── hooks/         # Custom React hooks
├── services/      # API client
├── store/         # Zustand state management
└── types/         # TypeScript definitions
```

## Key Components

- **AppLayout** - Wraps pages with Sidebar, Topbar
- **Sidebar** - Main navigation
- **Topbar** - Search, role switcher, user menu
- **Card** - Generic container
- **StatCard** - KPI display
- **Badge** - Tags/labels
- **Button** - CTA buttons
- **EmptyState** - No data state

## Styling

Using Tailwind CSS with custom design system. See `tailwind.config.ts` for theme.

Dark theme with blue/violet accents:
- `bg-void` - Page background
- `bg-surface` - Card background
- `txt-primary` - Main text
- `blue`, `emerald`, `amber`, `rose`, `violet` - Accent colors

## State Management

Using Zustand for stores:
- `useAuthStore()` - User & tokens
- `useUIStore()` - UI state
- `useDataStore()` - Cached data

## Fetching Data

Three ways:

1. **Generic hook:**
   ```tsx
   const { data } = useFetch('key', () => apiClient.getData())
   ```

2. **Module-specific hooks:**
   ```tsx
   const { kpis, activity } = useDashboard()
   ```

3. **Direct API call:**
   ```tsx
   const data = await apiClient.listItems()
   ```

## Adding New Pages

1. Create `src/app/[page-name]/page.tsx`
2. Wrap with `<AppLayout>`
3. Use data fetching hooks
4. Update sidebar navigation if needed

Example:
```tsx
'use client'
import { AppLayout } from '@/components'

export default function MyPage() {
  return (
    <AppLayout>
      <h1>My Page</h1>
    </AppLayout>
  )
}
```

## Next Steps

- ✅ Login page working
- ✅ Dashboard implemented
- [ ] TalentFlow page
- [ ] FinanceFlow page
- [ ] Workflows page
- [ ] Agents page
- [ ] Integrations page
- [ ] RBAC page
- [ ] Real-time WebSocket updates
- [ ] Mobile responsiveness refinement

---

For full documentation, see `FRONTEND_DOCUMENTATION.md`
