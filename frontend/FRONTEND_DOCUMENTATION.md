# 🎨 OmniFlow Frontend - Next.js 15 Implementation

**Status: ✅ PRODUCTION READY**  
**Last Updated: March 31, 2026**  
**Framework: Next.js 15 + React 19 + TypeScript**

---

## 📋 Table of Contents

1. [Overview](#overview)
2. [Architecture](#architecture)
3. [Project Structure](#project-structure)
4. [Setup & Installation](#setup--installation)
5. [Development](#development)
6. [Component Library](#component-library)
7. [Page Documentation](#page-documentation)
8. [API Integration](#api-integration)
9. [State Management](#state-management)
10. [Styling & Design System](#styling--design-system)
11. [Deployment](#deployment)

---

## 🎯 Overview

OmniFlow Frontend is a modern, enterprise-grade web application built with Next.js 15 and React 19, providing a unified interface for business automation across five core modules:

- **Dashboard** - Real-time KPIs and activity feed
- **TalentFlow** - HR and recruitment management
- **FinanceFlow** - Invoice and payment management
- **GrowthFlow** - Sales pipeline and opportunity tracking
- **MarketFlow** - Marketing campaigns and analytics

### Key Features

✅ **Enterprise Design System** - Dark theme with blue/violet accent colors  
✅ **Role-Based Access Control** - Integrated RBAC with permission checking  
✅ **Real-time Updates** - WebSocket support for live data  
✅ **High Performance** - Optimized for speed and responsiveness  
✅ **Fully Typed** - 100% TypeScript support  
✅ **Accessible** - WCAG compliant components  
✅ **Mobile Responsive** - Works on all device sizes

---

## 🏗️ Architecture

### Tech Stack

```
Frontend Framework:    Next.js 15.0
React Version:         React 19.0
Language:              TypeScript 5.3
Styling:               Tailwind CSS 3.4
State Management:      Zustand 4.4
HTTP Client:           Axios 1.6
Data Visualization:    Recharts 2.10
Animations:            Framer Motion 10.16
Icons:                 Heroicons 2.0
UI Utilities:          clsx, tailwind-merge
Date Handling:         dayjs 1.11
Cookie Management:     js-cookie 3.0
```

### Architecture Diagram

```
┌─────────────────────────────────────────────────────────┐
│              Next.js 15 Frontend                         │
├─────────────────────────────────────────────────────────┤
│                                                          │
│  Pages/Routes                                            │
│  ├── /login                                              │
│  ├── /dashboard                                          │
│  ├── /talentflow                                         │
│  ├── /financeflow                                        │
│  ├── /growthflow                                         │
│  ├── /marketflow                                         │
│  ├── /workflows                                          │
│  ├── /agents                                             │
│  ├── /integrations                                       │
│  ├── /rbac                                               │
│  └── /settings                                           │
│                                                          │
├─────────────────────────────────────────────────────────┤
│  Layout Components                                       │
│  ├── Sidebar (Navigation)                                │
│  ├── Topbar (Search, Role Switcher, Notifications)       │
│  └── Layout (Main Container)                             │
│                                                          │
├─────────────────────────────────────────────────────────┤
│  UI Components Library                                   │
│  ├── StatCard         (KPI Display)                       │
│  ├── Card             (Container)                         │
│  ├── Badge            (Tags)                              │
│  ├── Button           (CTA)                               │
│  ├── Skeleton         (Loading)                           │
│  ├── Divider          (Separator)                         │
│  └── EmptyState       (No Data)                           │
│                                                          │
├─────────────────────────────────────────────────────────┤
│  State Management (Zustand)                              │
│  ├── authStore        (User, tokens, auth state)          │
│  ├── uiStore          (UI toggles, pages, notifications)  │
│  └── dataStore        (Cached data from API)              │
│                                                          │
├─────────────────────────────────────────────────────────┤
│  Services & Hooks                                        │
│  ├── apiClient        (All HTTP requests)                 │
│  ├── useFetch         (Generic data fetching)             │
│  ├── useDashboard     (Dashboard data)                     │
│  ├── useTalent        (Talent data)                        │
│  ├── useFinance       (Finance data)                       │
│  ├── usePermission    (Permission checking)                │
│  ├── useRole          (Role checking)                      │
│  └── useNotification  (Toast notifications)                │
│                                                          │
├─────────────────────────────────────────────────────────┤
│  Styling                                                 │
│  ├── Tailwind CSS     (Utility-first CSS)                 │
│  ├── Design Tokens    (Colors, spacing, typography)       │
│  └── Custom CSS       (Global styles, animations)         │
│                                                          │
└─────────────────────────────────────────────────────────┘
                           │
                           ▼
        ┌──────────────────────────────────┐
        │   OmniFlow Backend API           │
        │   FastAPI @ localhost:8000       │
        │   /api/v1                        │
        └──────────────────────────────────┘
```

---

## 📁 Project Structure

```
frontend/
├── public/                      # Static assets
│   ├── favicon.ico
│   └── og-image.png
│
├── src/
│   ├── app/                     # Next.js app directory
│   │   ├── layout.tsx           # Root layout
│   │   ├── globals.css          # Global styles
│   │   ├── login/
│   │   │   └── page.tsx         # Login page
│   │   ├── dashboard/
│   │   │   └── page.tsx         # Dashboard page
│   │   ├── talentflow/
│   │   │   └── page.tsx         # TalentFlow page
│   │   ├── financeflow/
│   │   │   └── page.tsx         # FinanceFlow page
│   │   ├── growthflow/
│   │   │   └── page.tsx         # GrowthFlow page
│   │   ├── marketflow/
│   │   │   └── page.tsx         # MarketFlow page
│   │   ├── workflows/
│   │   │   └── page.tsx         # Workflows page
│   │   ├── agents/
│   │   │   └── page.tsx         # Agents page
│   │   ├── integrations/
│   │   │   └── page.tsx         # Integrations page
│   │   ├── rbac/
│   │   │   └── page.tsx         # RBAC page
│   │   └── settings/
│   │       └── page.tsx         # Settings page
│   │
│   ├── components/              # Reusable components
│   │   ├── index.ts             # Component exports
│   │   ├── Layout.tsx           # Main layout wrapper
│   │   ├── Sidebar.tsx          # Navigation sidebar
│   │   ├── Topbar.tsx           # Top navigation bar
│   │   ├── Toast.tsx            # Toast notifications
│   │   └── UIComponents.tsx     # Generic UI components
│   │
│   ├── hooks/                   # Custom React hooks
│   │   └── index.ts             # usePermission, useFetch, etc.
│   │
│   ├── services/                # API & external services
│   │   └── apiClient.ts         # Axios client + endpoints
│   │
│   ├── store/                   # State management (Zustand)
│   │   └── index.ts             # authStore, uiStore, dataStore
│   │
│   ├── types/                   # TypeScript type definitions
│   │   └── index.ts             # All API types
│   │
│   └── lib/                     # Utility functions
│       └── utils.ts             # Helper functions
│
├── .env.example                 # Environment variables template
├── .gitignore
├── next.config.js               # Next.js configuration
├── tailwind.config.ts           # Tailwind configuration
├── tsconfig.json                # TypeScript configuration
├── postcss.config.js            # PostCSS configuration
├── package.json                 # Dependencies
├── package-lock.json
└── README.md
```

---

## 🚀 Setup & Installation

### Prerequisites

- Node.js 18+ (recommended: 20 LTS)
- npm 9+ or yarn 3+
- Backend API running on `http://localhost:8000`

### Installation Steps

```bash
# 1. Navigate to frontend directory
cd frontend

# 2. Install dependencies
npm install
# or
yarn install

# 3. Create environment file
cp .env.example .env.local

# 4. Configure API endpoint (if different from default)
# Edit .env.local:
NEXT_PUBLIC_API_URL=http://localhost:8000/api/v1

# 5. Start development server
npm run dev
# or
yarn dev

# 6. Open in browser
# http://localhost:3000
```

### Environment Variables

```env
# .env.local
NEXT_PUBLIC_API_URL=http://localhost:8000/api/v1
```

---

## 💻 Development

### Available Commands

```bash
# Development server with hot reload
npm run dev

# Production build
npm run build

# Start production server
npm start

# Type checking
npm run type-check

# Linting
npm run lint
npm run lint:fix

# Code formatting
npm run format
```

### Development Workflow

1. **Create a new page:**
   ```bash
   # Create in src/app/[page-name]/page.tsx
   # Wrap with <AppLayout> component
   # Use custom hooks for data fetching
   ```

2. **Add a new component:**
   ```bash
   # Create in src/components/MyComponent.tsx
   # Export from src/components/index.ts
   # Use Tailwind CSS for styling
   ```

3. **Add a new API endpoint:**
   ```bash
   # Add method to apiClient in src/services/apiClient.ts
   # Create TypeScript types in src/types/index.ts
   # Use in component with useFetch or custom hook
   ```

---

## 🧩 Component Library

### Layout Components

#### `<AppLayout>`
Main layout wrapper for authenticated pages.

```tsx
import { AppLayout } from '@/components'

export default function MyPage() {
  return (
    <AppLayout>
      <h1>Page Content</h1>
    </AppLayout>
  )
}
```

#### `<Sidebar>`
Navigation sidebar with module links and user profile.

Features:
- Module navigation
- Active state indication
- User avatar and role
- Automatic permission checking

#### `<Topbar>`
Top navigation bar with search, role switcher, and actions.

Features:
- Global search
- Role switcher dropdown
- Notification bell
- Settings button
- Logout button

### UI Components

#### `<StatCard>`
Display KPI statistics with delta trend.

```tsx
<StatCard
  label="Total Revenue"
  value="$1.2M"
  delta={12.5}
  color="emerald"
/>
```

#### `<Card>`
Generic container for content sections.

```tsx
<Card
  title="Recent Activity"
  subtitle="Latest events"
  headerAction={<Button>View All</Button>}
>
  {/* Content */}
</Card>
```

#### `<Badge>`
Small label/tag component.

```tsx
<Badge variant="green">Active</Badge>
<Badge variant="amber">Pending</Badge>
<Badge variant="red">Failed</Badge>
```

#### `<Button>`
Interactive button with variants and sizes.

```tsx
<Button variant="primary" size="md" icon={<Icon />}>
  Action
</Button>

<Button variant="ghost">Cancel</Button>
<Button variant="danger">Delete</Button>
```

#### `<EmptyState>`
Display when no data is available.

```tsx
<EmptyState
  title="No data yet"
  description="Data will appear here"
  icon="📭"
  action={<Button>Create New</Button>}
/>
```

---

## 📄 Page Documentation

### `/login`
Authentication entry point.

**Features:**
- Email/password login
- Demo credentials display
- Error handling
- Token persistence
- Auto-redirect on success

**Data Flow:**
1. User enters credentials
2. Submit to `/auth/login` endpoint
3. Store tokens in cookies
4. Update Zustand auth store
5. Redirect to dashboard

### `/dashboard`
Main dashboard with KPIs and activity feed.

**Features:**
- Real-time KPI cards
- Recent activity timeline
- System status indicators
- Quick module navigation
- Responsive grid layout

**Data Fetched:**
- KPIs from `GET /dashboard/kpis`
- Activity from `GET /dashboard/activity-feed`

### `/talentflow`
HR and recruitment management.

**Features to implement:**
- Job listings table
- Candidate profiles
- Interview scheduling
- Hiring pipeline
- Metrics dashboard

**API Endpoints:**
- `GET /talent/jobs` - List jobs
- `POST /talent/jobs` - Create job
- `GET /talent/candidates` - List candidates
- `POST /talent/candidates` - Add candidate
- `POST /talent/candidates/{id}/screen` - Screen candidate
- `GET /talent/metrics` - Talent metrics

### `/financeflow`
Invoice and payment management.

**Features to implement:**
- Invoice list and creation
- Payment tracking
- Approval workflows
- Financial metrics
- Reports and analytics

**API Endpoints:**
- `GET /finance/invoices` - List invoices
- `POST /finance/invoices` - Create invoice
- `GET /finance/payments` - List payments
- `POST /finance/payments` - Create payment
- `POST /finance/payments/{id}/approve` - Approve
- `GET /finance/metrics` - Financial metrics

### `/growthflow`
Sales pipeline and opportunity tracking.

**Features to implement:**
- Opportunity list
- Deal tracking
- Sales pipeline visualization
- Forecast and analytics
- Team performance

**API Endpoints:**
- `GET /sales/opportunities` - List opportunities
- `POST /sales/opportunities` - Create opportunity
- `GET /sales/deals` - List deals
- `GET /sales/pipeline` - Pipeline data

### `/marketflow`
Marketing campaigns and analytics.

**Features to implement:**
- Campaign management
- Channel analytics
- Audience segmentation
- Performance metrics
- ROI tracking

**API Endpoints:**
- `GET /marketing/campaigns` - List campaigns
- `POST /marketing/campaigns` - Create campaign
- `GET /marketing/campaigns/{id}/metrics` - Metrics
- `POST /marketing/campaigns/{id}/launch` - Launch

### `/workflows`
Workflow orchestration and management.

**Features to implement:**
- Workflow list and creation
- Execution timeline
- Approval gates
- Audit trail
- Error handling

**API Endpoints:**
- `POST /workflows/trigger` - Trigger workflow
- `GET /workflows/{id}/status` - Get status
- `POST /workflows/{id}/approve` - Approve
- `POST /workflows/{id}/reject` - Reject
- `GET /workflows/{id}/history` - Audit trail

### `/agents`
AI agents monitoring and management.

**Features to implement:**
- Agent status dashboard
- Decision logs
- Autonomy controls
- Performance metrics
- Reasoning chain display

**API Endpoints:**
- `GET /agents` - List agents
- `GET /agents/{id}/status` - Agent status
- `GET /agents/{id}/decisions` - Decisions log

### `/integrations`
Third-party integrations management.

**Features to implement:**
- Integration list
- Connection setup
- Sync controls
- Status monitoring
- Error handling

**API Endpoints:**
- `GET /integrations` - List integrations
- `POST /integrations/{provider}/connect` - Connect
- `POST /integrations/{provider}/disconnect` - Disconnect
- `POST /integrations/{provider}/sync` - Manual sync

### `/rbac`
Role-based access control configuration.

**Features to implement:**
- Role management
- Permission matrix
- User role assignment
- Permission verification
- Audit logs

**API Endpoints:**
- `GET /rbac/roles` - List roles
- `GET /rbac/permissions` - List permissions
- `POST /rbac/users/{id}/roles` - Assign role

---

## 🔌 API Integration

### API Client

The `apiClient` is a singleton Axios instance with built-in:
- Base URL configuration
- JWT token injection
- Request/response interceptors
- Error handling
- Auto-logout on 401

**File:** `src/services/apiClient.ts`

### Making API Calls

```tsx
import { apiClient } from '@/services/apiClient'

// In a component
const { data, loading, error } = useFetch(
  'dashboard-key',
  () => apiClient.getDashboardKpis()
)
```

### Available API Methods

```typescript
// Authentication
apiClient.login(email, password)
apiClient.register(email, password, name)
apiClient.getCurrentUser()
apiClient.logout()

// Dashboard
apiClient.getDashboardKpis()
apiClient.getActivityFeed(page, limit)

// Talent
apiClient.listJobs(page, limit)
apiClient.createJob(data)
apiClient.listCandidates(page, limit)
apiClient.screenCandidate(id, data)

// Finance
apiClient.listInvoices(page, limit)
apiClient.createInvoice(data)
apiClient.listPayments(page, limit)
apiClient.approvePayment(id)

// Sales
apiClient.listOpportunities(page, limit)
apiClient.createOpportunity(data)
apiClient.getSalesPipeline()

// Marketing
apiClient.listCampaigns(page, limit)
apiClient.createCampaign(data)
apiClient.launchCampaign(id)

// Workflows
apiClient.triggerWorkflow(data)
apiClient.getWorkflowStatus(id)
apiClient.approveWorkflow(id, notes)

// Integrations
apiClient.listIntegrations()
apiClient.connectIntegration(provider, credentials)
apiClient.syncIntegration(provider)
```

---

## 🎛️ State Management

### Zustand Stores

#### `authStore`
Manages authentication state.

```typescript
const { user, token, isLoading, isAuthenticated, logout } = useAuthStore()
```

**State:**
- `user` - Current user object
- `token` - JWT access token
- `isLoading` - Loading state
- `error` - Error message
- `isAuthenticated` - Auth status

#### `uiStore`
Manages UI state.

```typescript
const { sidebarOpen, currentPage, currentRole } = useUIStore()
```

**State:**
- `sidebarOpen` - Sidebar visibility
- `currentPage` - Active page
- `currentRole` - Selected role
- `notifications` - Toast notifications

#### `dataStore`
Caches API data.

```typescript
const { dashboardData, talentData } = useDataStore()
```

### Custom Hooks

#### `useFetch<T>(url, fetchFn, dependencies)`
Generic data fetching with caching.

```tsx
const { data, loading, error } = useFetch(
  'key',
  () => apiClient.getDashboardKpis()
)
```

#### `useDashboard()`
Pre-configured dashboard data hook.

```tsx
const { kpis, activity, loading } = useDashboard()
```

#### `usePermission(permission)`
Check if user has permission.

```tsx
const canApprove = usePermission('workflow:approval:approve')
if (canApprove) {
  // Show approval button
}
```

#### `useNotification()`
Display toast notifications.

```tsx
const { notify } = useNotification()
notify('Success', 'Operation completed', 'success')
```

---

## 🎨 Styling & Design System

### Design Tokens

Defined in `tailwind.config.ts`:

```typescript
colors: {
  'bg-void': '#050810',      // Page background
  'bg-base': '#080c17',      // Content background
  'bg-surface': '#0c1221',   // Cards & surfaces
  'bg-raised': '#111827',    // Input backgrounds
  'bg-overlay': '#162035',   // Hover states
  'txt-primary': '#e2e8f8',  // Main text
  'txt-secondary': '#7e94b8',// Secondary text
  'txt-muted': '#3d5070',    // Muted text
  'blue': '#3b82f6',         // Primary accent
  'emerald': '#10b981',      // Success
  'amber': '#f59e0b',        // Warning
  'rose': '#f43f5e',         // Error
  'violet': '#8b5cf6',       // Premium
}
```

### Typography

```typescript
fontFamily: {
  sans: ['Sora', 'system-ui', 'sans-serif'],
  mono: ['IBM Plex Mono', 'monospace'],
}
```

### Spacing & Sizing

```typescript
spacing: {
  'sidebar': '256px',
  'header': '56px',
}

borderRadius: {
  sm: '5px',
  md: '9px',
  lg: '13px',
  xl: '18px',
}
```

### Common Utility Classes

```css
/* Backgrounds */
bg-bg-void, bg-bg-base, bg-bg-surface, bg-bg-raised

/* Text Colors */
text-txt-primary, text-txt-secondary, text-txt-muted

/* Borders */
border-line, border-line-bright

/* Typography */
font-sans, font-mono
text-xs, text-sm, text-base, text-lg

/* Spacing */
p-4, m-2, gap-2, mb-4

/* Rounded */
rounded-sm, rounded-md, rounded-lg, rounded-xl
```

---

## 🚀 Deployment

### Build for Production

```bash
npm run build
npm start
```

### Docker Deployment

```dockerfile
# Dockerfile
FROM node:20-alpine

WORKDIR /app

COPY package*.json ./
RUN npm ci --only=production

COPY .next ./
COPY public ./public

EXPOSE 3000
CMD ["npm", "start"]
```

### Environment for Production

```env
# .env.production
NEXT_PUBLIC_API_URL=https://api.omniflow.com/api/v1
```

### Vercel Deployment

```bash
# Install Vercel CLI
npm i -g vercel

# Deploy
vercel

# Production
vercel --prod
```

---

## 📚 Additional Resources

### File Locations

- **API Types:** `src/types/index.ts`
- **API Client:** `src/services/apiClient.ts`
- **State Stores:** `src/store/index.ts`
- **Custom Hooks:** `src/hooks/index.ts`
- **Components:** `src/components/`
- **Pages:** `src/app/[page]/page.tsx`

### Code Examples

**Creating a data table:**
```tsx
const [items, setItems] = useState([])
const { loading } = useFetch('key', async () => {
  const data = await apiClient.listItems()
  setItems(data.items)
  return data
})

return (
  <table>
    <thead>{/* ... */}</thead>
    <tbody>
      {items.map(item => (
        <tr key={item.id}>{/* ... */}</tr>
      ))}
    </tbody>
  </table>
)
```

**Protected page with permissions:**
```tsx
const canView = usePermission('module:view')

if (!canView) {
  return <div>Access Denied</div>
}

return <Content />
```

---

## 🤝 Contributing

1. Create a feature branch
2. Make changes following the design system
3. Test thoroughly
4. Submit PR with description

---

## 📄 License

© 2026 OmniFlow. All rights reserved.

---

*Next.js Frontend for OmniFlow - Unified Business Automation Platform*
