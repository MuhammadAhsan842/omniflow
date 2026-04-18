# 🚀 OmniFlow Frontend

> Enterprise Business Automation Platform - Next.js 15 Frontend

[![Next.js](https://img.shields.io/badge/Next.js-15.0-black?style=flat-square&logo=next.js)](https://nextjs.org/)
[![React](https://img.shields.io/badge/React-19.0-blue?style=flat-square&logo=react)](https://react.dev/)
[![TypeScript](https://img.shields.io/badge/TypeScript-5.3-blue?style=flat-square&logo=typescript)](https://www.typescriptlang.org/)
[![Tailwind CSS](https://img.shields.io/badge/Tailwind-3.4-38B2AC?style=flat-square&logo=tailwind-css)](https://tailwindcss.com/)

---

## 📋 Overview

OmniFlow Frontend is a modern, production-ready web application providing a unified interface for business automation across:

- **🎯 Dashboard** - Real-time KPIs and activity monitoring
- **👥 TalentFlow** - HR and recruitment management
- **💰 FinanceFlow** - Invoice and payment management  
- **📈 GrowthFlow** - Sales pipeline and opportunity tracking
- **🎨 MarketFlow** - Marketing campaigns and analytics
- **⚙️ Workflows** - Process automation and orchestration
- **🤖 Agents** - AI-powered decision automation
- **🔗 Integrations** - Third-party system connectors
- **🔐 RBAC** - Role-based access control

---

## ✨ Features

### 🎨 Enterprise Design System
- Dark theme with blue/violet accents
- Fully responsive grid layout
- Smooth animations and transitions
- Accessibility-first components

### 🔐 Security & Auth
- JWT token-based authentication
- Role-based access control (RBAC)
- Permission checking on components
- Automatic token refresh
- Secure cookie storage

### ⚡ Performance
- Server-side rendering (SSR)
- Optimized for fast load times
- Lazy component loading
- Efficient state management
- Image optimization

### 🎯 Developer Experience
- 100% TypeScript
- Comprehensive type definitions
- Reusable component library
- Custom React hooks
- Clear project structure

### 📱 Responsive Design
- Mobile-first approach
- Tablet optimization
- Desktop full features
- Touch-friendly interactions

---

## 🛠️ Tech Stack

| Layer | Technology |
|-------|-----------|
| **Framework** | Next.js 15 |
| **Runtime** | React 19 |
| **Language** | TypeScript 5.3 |
| **Styling** | Tailwind CSS 3.4 |
| **State** | Zustand 4.4 |
| **HTTP** | Axios 1.6 |
| **Icons** | Heroicons 2.0 |
| **Animations** | Framer Motion 10.16 |
| **Charts** | Recharts 2.10 |
| **Dates** | dayjs 1.11 |

---

## 🚀 Quick Start

### Prerequisites
- Node.js 18+
- npm 9+ or yarn 3+
- Backend API running on `http://localhost:8000`

### Installation

```bash
# 1. Navigate to frontend
cd frontend

# 2. Install dependencies
npm install

# 3. Create environment file
cp .env.example .env.local

# 4. Start development server
npm run dev

# 5. Open browser
# http://localhost:3000
```

### Demo Login
```
Email: admin@omniflow.dev
Password: password123
```

---

## 📁 Project Structure

```
frontend/
├── public/                   # Static assets
├── src/
│   ├── app/                  # Next.js app directory (routing)
│   │   ├── layout.tsx        # Root layout
│   │   ├── globals.css       # Global styles
│   │   ├── login/
│   │   ├── dashboard/
│   │   ├── talentflow/
│   │   ├── financeflow/
│   │   ├── growthflow/
│   │   ├── marketflow/
│   │   ├── workflows/
│   │   ├── agents/
│   │   ├── integrations/
│   │   ├── rbac/
│   │   └── settings/
│   ├── components/           # Reusable UI components
│   │   ├── Layout.tsx
│   │   ├── Sidebar.tsx
│   │   ├── Topbar.tsx
│   │   ├── Toast.tsx
│   │   ├── UIComponents.tsx
│   │   └── index.ts
│   ├── hooks/                # Custom React hooks
│   │   └── index.ts
│   ├── services/             # API client & services
│   │   └── apiClient.ts
│   ├── store/                # Zustand stores
│   │   └── index.ts
│   ├── types/                # TypeScript definitions
│   │   └── index.ts
│   └── lib/                  # Utilities & helpers
├── .env.example              # Environment template
├── next.config.js            # Next.js config
├── tailwind.config.ts        # Tailwind config
├── tsconfig.json             # TypeScript config
├── postcss.config.js         # PostCSS config
└── package.json              # Dependencies
```

---

## 💻 Available Commands

```bash
npm run dev              # Start development server
npm run build            # Build for production
npm start                # Start production server
npm run lint             # Run ESLint
npm run lint:fix         # Fix linting issues
npm run type-check       # TypeScript type checking
npm run format           # Format code with Prettier
```

---

## 🧩 Component Library

### Layout Components
- **`<AppLayout>`** - Main layout wrapper
- **`<Sidebar>`** - Navigation sidebar
- **`<Topbar>`** - Top navigation bar
- **`<ToastContainer>`** - Toast notifications

### UI Components
- **`<StatCard>`** - KPI display with trend
- **`<Card>`** - Generic container
- **`<Badge>`** - Tag/label component
- **`<Button>`** - Action button
- **`<Skeleton>`** - Loading placeholder
- **`<Divider>`** - Visual separator
- **`<EmptyState>`** - No data state

### Usage Example

```tsx
import { AppLayout, Card, StatCard, Button } from '@/components'

export default function MyPage() {
  return (
    <AppLayout>
      <div className="space-y-6">
        <h1 className="text-2xl font-bold">Page Title</h1>
        
        <StatCard
          label="Total Revenue"
          value="$1.2M"
          delta={12.5}
          color="emerald"
        />
        
        <Card title="Results">
          <p>Content here</p>
          <Button>Action</Button>
        </Card>
      </div>
    </AppLayout>
  )
}
```

---

## 🔌 API Integration

### Making API Calls

```tsx
import { apiClient } from '@/services/apiClient'
import { useFetch } from '@/hooks'

export default function DataPage() {
  const { data, loading, error } = useFetch(
    'dashboard-key',
    () => apiClient.getDashboardKpis()
  )

  if (loading) return <div>Loading...</div>
  if (error) return <div>Error: {error}</div>

  return <div>{/* Render data */}</div>
}
```

### Available Endpoints

**Authentication**
- `POST /auth/login` - Login
- `GET /auth/me` - Current user
- `POST /auth/logout` - Logout

**Dashboard**
- `GET /dashboard/kpis` - KPI metrics
- `GET /dashboard/activity-feed` - Activity log

**Talent**
- `GET /talent/jobs` - List jobs
- `GET /talent/candidates` - List candidates
- `GET /talent/metrics` - Talent metrics

**Finance**
- `GET /finance/invoices` - List invoices
- `GET /finance/payments` - List payments
- `GET /finance/metrics` - Finance metrics

**Sales**
- `GET /sales/opportunities` - List opportunities
- `GET /sales/deals` - List deals
- `GET /sales/pipeline` - Pipeline data

**Marketing**
- `GET /marketing/campaigns` - List campaigns
- `GET /marketing/campaigns/{id}/metrics` - Campaign metrics

**Workflows**
- `POST /workflows/trigger` - Trigger workflow
- `GET /workflows/{id}/status` - Get status

**Agents**
- `GET /agents` - List agents
- `GET /agents/{id}/decisions` - Agent decisions

**Integrations**
- `GET /integrations` - List integrations
- `POST /integrations/{provider}/sync` - Sync integration

---

## 🎛️ State Management

### Zustand Stores

```tsx
// Authentication
import { useAuthStore } from '@/store'
const { user, token, logout } = useAuthStore()

// UI State
import { useUIStore } from '@/store'
const { currentPage, currentRole, sidebarOpen } = useUIStore()

// Cached Data
import { useDataStore } from '@/store'
const { dashboardData } = useDataStore()
```

### Custom Hooks

```tsx
// Permission checking
import { usePermission, useRole } from '@/hooks'
const canApprove = usePermission('workflow:approve')
const isAdmin = useRole('admin')

// Data fetching
import { useFetch, useDashboard, useTalent, useFinance } from '@/hooks'
const { data } = useFetch('key', fetchFn)
const { kpis, activity } = useDashboard()

// Notifications
import { useNotification } from '@/hooks'
const { notify } = useNotification()
notify('Success', 'Operation completed', 'success')
```

---

## 🎨 Styling & Design

### Design System

Custom color palette in `tailwind.config.ts`:

```typescript
colors: {
  'bg-void': '#050810',        // Page background
  'bg-base': '#080c17',        // Content area
  'bg-surface': '#0c1221',     // Cards & surfaces
  'bg-raised': '#111827',      // Inputs & raised
  'txt-primary': '#e2e8f8',    // Main text
  'txt-secondary': '#7e94b8',  // Secondary text
  'txt-muted': '#3d5070',      // Muted text
  'blue': '#3b82f6',           // Primary
  'emerald': '#10b981',        // Success
  'amber': '#f59e0b',          // Warning
  'rose': '#f43f5e',           // Error
  'violet': '#8b5cf6',         // Premium
}
```

### Typography

- **Sans:** Sora (main font)
- **Mono:** IBM Plex Mono (code)
- **Sizes:** 9px - 19px

### Common Utility Classes

```tsx
// Backgrounds
<div className="bg-bg-void bg-bg-surface bg-bg-raised" />

// Text
<p className="text-txt-primary text-txt-secondary text-txt-muted" />

// Borders & Spacing
<div className="border-line rounded-lg p-4 gap-2" />

// Responsive
<div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4" />
```

---

## 📄 Pages Documentation

### Dashboard (`/dashboard`)
Real-time KPIs, activity feed, and system status.

### TalentFlow (`/talentflow`)
Job management, candidate screening, hiring pipeline.

### FinanceFlow (`/financeflow`)
Invoice creation, payment tracking, financial metrics.

### GrowthFlow (`/growthflow`)
Sales opportunities, deal tracking, pipeline visualization.

### MarketFlow (`/marketflow`)
Campaign management, analytics, audience segmentation.

### Workflows (`/workflows`)
Workflow definition, execution monitoring, approval gates.

### Agents (`/agents`)
AI agent status, decision logs, performance metrics.

### Integrations (`/integrations`)
Integration setup, sync controls, status monitoring.

### RBAC (`/rbac`)
Role management, permission matrix, user assignments.

---

## 🔐 Authentication Flow

```
1. User visits /login
2. Enters email & password
3. Submit to POST /auth/login
4. Receive tokens (access + refresh)
5. Store in cookies & Zustand store
6. Redirect to /dashboard
7. API client auto-injects token in headers
8. On 401: Refresh token or logout
```

---

## 📚 Additional Resources

- [Full Documentation](./FRONTEND_DOCUMENTATION.md)
- [Quick Start Guide](./QUICK_START.md)
- [Next.js Documentation](https://nextjs.org/docs)
- [React Documentation](https://react.dev)
- [Tailwind CSS](https://tailwindcss.com/docs)
- [TypeScript](https://www.typescriptlang.org/docs/)

---

## 🤝 Contributing

1. Create feature branch from `main`
2. Follow component library patterns
3. Ensure TypeScript types are correct
4. Test on different screen sizes
5. Submit PR with description

---

## 📝 License

© 2026 OmniFlow. All rights reserved.

---

## 📞 Support

For issues or questions:
1. Check documentation
2. Review component examples
3. Check API client implementation
4. Contact development team

---

**Status:** ✅ Production Ready  
**Last Updated:** March 31, 2026  
**Version:** 1.0.0
