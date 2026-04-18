/**
 * Type definitions for OmniFlow API
 */

// ============================================
// AUTHENTICATION
// ============================================
export interface User {
  id: string
  email: string
  name: string
  avatar?: string
  role: string
  tenant_id: string
  permissions: string[]
  created_at: string
  last_login?: string
}

export interface AuthToken {
  access_token: string
  refresh_token: string
  expires_in: number
}

export interface LoginRequest {
  email: string
  password: string
}

/** Matches FastAPI `LoginResponse` (tokens + user). */
export interface LoginResponse {
  access_token: string
  refresh_token: string
  token_type: string
  user: Pick<User, 'id' | 'email' | 'name' | 'tenant_id' | 'role' | 'permissions'> & {
    created_at?: string
  }
}

// ============================================
// DASHBOARD
// ============================================
export interface DashboardKPI {
  id: string
  name: string
  value: number
  label: string
  trend: number
  unit: string
  color: 'blue' | 'emerald' | 'amber' | 'violet' | 'teal' | 'rose'
}

export interface ActivityLog {
  id: string
  type: string
  description: string
  actor: string
  timestamp: string
  metadata?: Record<string, any>
}

export interface DashboardData {
  kpis: DashboardKPI[]
  activity_feed: ActivityLog[]
  metrics: Record<string, any>
}

// ============================================
// TALENT FLOW
// ============================================
export interface Job {
  id: string
  title: string
  department: string
  location: string
  description: string
  status: 'open' | 'closed' | 'archived'
  created_at: string
  total_applicants: number
}

export interface Candidate {
  id: string
  name: string
  email: string
  phone: string
  position_applied: string
  status: 'new' | 'screening' | 'interviewed' | 'offered' | 'hired' | 'rejected'
  score?: number
  resume_url?: string
  created_at: string
}

export interface Interview {
  id: string
  candidate_id: string
  job_id: string
  scheduled_at: string
  completed_at?: string
  interviewer: string
  notes?: string
  rating?: number
  status: 'scheduled' | 'completed' | 'cancelled'
}

export interface TalentMetrics {
  total_jobs: number
  open_positions: number
  total_candidates: number
  hired_this_month: number
  avg_time_to_hire: number
}

// ============================================
// FINANCE FLOW
// ============================================
export interface Invoice {
  id: string
  invoice_number: string
  client_name: string
  amount: number
  status: 'draft' | 'sent' | 'paid' | 'overdue' | 'cancelled'
  issue_date: string
  due_date: string
  payment_terms?: string
  created_at: string
}

export interface Payment {
  id: string
  invoice_id: string
  amount: number
  method: 'bank_transfer' | 'credit_card' | 'check' | 'cash'
  status: 'pending' | 'processing' | 'completed' | 'failed'
  payment_date?: string
  reference_number?: string
  created_at: string
}

export interface FinancialMetrics {
  total_revenue: number
  outstanding_invoices: number
  monthly_recurring: number
  collection_rate: number
  avg_payment_days: number
}

// ============================================
// SALES FLOW
// ============================================
export interface Opportunity {
  id: string
  name: string
  account: string
  value: number
  stage: 'lead' | 'qualified' | 'proposal' | 'negotiation' | 'won' | 'lost'
  owner: string
  close_date: string
  probability: number
  created_at: string
}

export interface Deal {
  id: string
  name: string
  value: number
  stage: string
  owner: string
  closed_date: string
  duration_days: number
  created_at: string
}

export interface SalesPipelineMetrics {
  total_opportunities: number
  pipeline_value: number
  weighted_forecast: number
  win_rate: number
  avg_deal_size: number
}

// ============================================
// MARKETING FLOW
// ============================================
export interface Campaign {
  id: string
  name: string
  channel: 'email' | 'social' | 'ads' | 'content'
  status: 'draft' | 'running' | 'completed' | 'paused'
  start_date: string
  end_date?: string
  budget: number
  target_audience?: string
  created_at: string
}

export interface CampaignMetrics {
  impressions: number
  clicks: number
  ctr: number
  conversions: number
  conversion_rate: number
  cost_per_conversion: number
  roi: number
}

export interface MarketingMetrics {
  active_campaigns: number
  total_reach: number
  engagement_rate: number
  avg_roi: number
  lead_generation: number
}

// ============================================
// WORKFLOWS
// ============================================
export interface WorkflowStep {
  name: string
  type: 'task' | 'approval' | 'ai_decision' | 'notification'
  status: 'pending' | 'in_progress' | 'completed' | 'failed'
  approver_id?: string
}

export interface Workflow {
  id: string
  name: string
  type: string
  status: 'active' | 'paused' | 'pending' | 'completed' | 'failed'
  triggered_by: string
  current_step: number
  approval_required: boolean
  steps: WorkflowStep[]
  triggered_at: string
  completed_at?: string
  progress: number
}

export interface WorkflowAudit {
  id: string
  workflow_id: string
  event_type: string
  actor_id: string
  timestamp: string
  event_data: Record<string, any>
}

// ============================================
// AGENTS
// ============================================
export interface AgentStatus {
  id: string
  name: string
  type: 'talent' | 'finance' | 'marketing' | 'growth'
  status: 'active' | 'processing' | 'idle'
  last_action?: string
  last_action_time?: string
  decisions_made: number
  success_rate: number
  autonomy: 'manual' | 'supervised' | 'autonomous'
}

export interface AgentDecision {
  id: string
  agent_id: string
  decision_type: string
  recommendation: 'approve' | 'reject' | 'review'
  confidence: number
  reasoning: string
  timestamp: string
  executed: boolean
}

// ============================================
// INTEGRATIONS
// ============================================
export interface Integration {
  id: string
  provider: string
  name: string
  category: string
  status: 'connected' | 'disconnected' | 'error'
  last_sync?: string
  sync_frequency: 'realtime' | 'hourly' | 'daily' | 'weekly'
  config?: Record<string, any>
}

// ============================================
// RBAC
// ============================================
export interface Role {
  id: string
  name: string
  description: string
  permissions: string[]
  user_count: number
}

export interface Permission {
  id: string
  name: string
  description: string
  category: string
  module: string
}

// ============================================
// API RESPONSE TYPES
// ============================================
export interface ApiResponse<T> {
  status: 'success' | 'error'
  data?: T
  error?: string
  message?: string
  timestamp: string
}

export interface PaginatedResponse<T> {
  items: T[]
  total: number
  page: number
  per_page: number
  total_pages: number
}
