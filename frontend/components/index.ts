/**
 * Components Index - Central export file for all UI components
 */

// Layout
export { AppLayout } from './Layout'
export { Sidebar } from './Sidebar'
export { Topbar } from './Topbar'
export { ToastContainer } from './Toast'

// UI Components (legacy — page-level imports still resolve here)
export { StatCard, Card, Badge, Button, Skeleton, Divider, EmptyState } from './UIComponents'

// Design System v1.0 primitives (new — import as `Button as DSButton` etc.
// when you want the token-driven variants instead of the legacy class-based ones)
export * as ds from './ui'

// Page Components (to be created)
// export { TalentFlow } from '../pages/TalentFlow'
// export { FinanceFlow } from '../pages/FinanceFlow'
// export { Workflows } from '../pages/Workflows'
// export { Agents } from '../pages/Agents'
