/**
 * API Service — maps to FastAPI routes under `/api/v1` (see backend `src/main.py`).
 */
import axios, { AxiosInstance, AxiosError } from 'axios'
import Cookie from 'js-cookie'
import type { LoginResponse } from '@/types'
import { getApiV1Base, getBackendOrigin } from '@/lib/apiBase'

const API_URL = getApiV1Base()
const API_ORIGIN = getBackendOrigin()

class ApiClient {
  private client: AxiosInstance

  constructor() {
    this.client = axios.create({
      baseURL: API_URL,
      headers: {
        'Content-Type': 'application/json',
      },
    })

    this.client.interceptors.request.use((config) => {
      const token = Cookie.get('access_token')
      if (token) {
        config.headers.Authorization = `Bearer ${token}`
      }
      return config
    })

    this.client.interceptors.response.use(
      (response) => response,
      (error: AxiosError) => {
        if (error.response?.status === 401 && typeof window !== 'undefined') {
          const path = window.location.pathname || ''
          if (!path.startsWith('/login')) {
            Cookie.remove('access_token', { path: '/' })
            Cookie.remove('refresh_token', { path: '/' })
            window.location.href = '/login'
          }
        }
        return Promise.reject(error)
      }
    )
  }

  // --- Auth (`/api/v1/auth`) ---
  async login(email: string, password: string): Promise<LoginResponse> {
    const response = await this.client.post<LoginResponse>('/auth/login', { email, password })
    return response.data
  }

  async register(email: string, password: string, name: string) {
    const response = await this.client.post('/auth/register', { email, password, name })
    return response.data
  }

  async refreshToken() {
    const response = await this.client.post('/auth/refresh')
    return response.data
  }

  async getCurrentUser() {
    const response = await this.client.get('/auth/me')
    return response.data
  }

  async logout() {
    await this.client.post('/auth/logout')
  }

  // --- Dashboard (`/api/v1/dashboard`) ---
  async getDashboardKpis() {
    const response = await this.client.get('/dashboard/kpis')
    return response.data
  }

  async getActivityFeed(limit = 50) {
    const response = await this.client.get('/dashboard/activity-feed', {
      params: { limit },
    })
    return response.data
  }

  // --- Talent (`/api/v1/talent`) ---
  async listJobs(page = 1, limit = 10) {
    const response = await this.client.get('/talent/jobs', {
      params: { page, limit },
    })
    return response.data
  }

  async createJob(jobData: unknown) {
    const response = await this.client.post('/talent/jobs', jobData)
    return response.data
  }

  async getJob(id: string) {
    const response = await this.client.get(`/talent/jobs/${id}`)
    return response.data
  }

  async listCandidates(page = 1, limit = 10) {
    const response = await this.client.get('/talent/candidates', {
      params: { page, limit },
    })
    return response.data
  }

  async createCandidate(candidateData: unknown) {
    const response = await this.client.post('/talent/candidates', candidateData)
    return response.data
  }

  async screenCandidate(id: string, screeningData: unknown) {
    const response = await this.client.post(`/talent/candidates/${id}/screen`, screeningData)
    return response.data
  }

  // --- Finance (`/api/v1/finance`) ---
  async listInvoices(page = 1, limit = 10) {
    const response = await this.client.get('/finance/invoices', {
      params: { page, limit },
    })
    return response.data
  }

  async createInvoice(invoiceData: unknown) {
    const response = await this.client.post('/finance/invoices', invoiceData)
    return response.data
  }

  async sendInvoice(id: string) {
    const response = await this.client.post(`/finance/invoices/${id}/pay`)
    return response.data
  }

  async listPayments(page = 1, limit = 10) {
    const response = await this.client.get('/finance/payments', {
      params: { page, limit },
    })
    return response.data
  }

  async createPayment(paymentData: unknown) {
    const response = await this.client.post('/finance/payments', paymentData)
    return response.data
  }

  async approvePayment(id: string) {
    const response = await this.client.post(`/finance/payments/${id}/approve`)
    return response.data
  }

  async getFinanceMetrics() {
    const response = await this.client.get('/finance/metrics')
    return response.data
  }

  // --- GrowthFlow / Sales (`/api/v1/sales`) ---
  async listOpportunities() {
    const response = await this.client.get('/sales/opportunities')
    return response.data
  }

  async createOpportunity(data: unknown) {
    const response = await this.client.post('/sales/opportunities', data)
    return response.data
  }

  async updateOpportunityStage(id: string, stage: string) {
    const response = await this.client.patch(`/sales/opportunities/${id}/stage`, { stage })
    return response.data
  }

  async listDeals() {
    const response = await this.client.get('/sales/deals')
    return response.data
  }

  async getSalesMetrics() {
    const response = await this.client.get('/sales/metrics')
    return response.data
  }

  async getSalesPipeline() {
    const response = await this.client.get('/sales/pipeline')
    return response.data
  }

  async syncSalesToTwenty() {
    const response = await this.client.post('/sales/sync-to-twenty')
    return response.data
  }

  // --- MarketFlow / Marketing (`/api/v1/marketing`) ---
  async listCampaigns() {
    const response = await this.client.get('/marketing/campaigns')
    return response.data
  }

  async createCampaign(data: unknown) {
    const response = await this.client.post('/marketing/campaigns', data)
    return response.data
  }

  async updateCampaignStatus(id: string, status: string) {
    const response = await this.client.patch(`/marketing/campaigns/${id}/status`, { status })
    return response.data
  }

  async getMarketingMetrics() {
    const response = await this.client.get('/marketing/metrics')
    return response.data
  }

  async listAudiences() {
    const response = await this.client.get('/marketing/audiences')
    return response.data
  }

  async listMarketingEmails() {
    const response = await this.client.get('/marketing/emails')
    return response.data
  }

  // --- Workflows (`/api/v1/workflows`) ---
  async triggerWorkflow(workflowData: unknown) {
    const response = await this.client.post('/workflows/trigger', workflowData)
    return response.data
  }

  async getWorkflowStatus(id: string) {
    const response = await this.client.get(`/workflows/${id}/status`)
    return response.data
  }

  async approveWorkflow(id: string, notes?: string) {
    const response = await this.client.post(`/workflows/${id}/approve`, { notes })
    return response.data
  }

  async rejectWorkflow(id: string, reason?: string) {
    const response = await this.client.post(`/workflows/${id}/reject`, null, {
      params: { reason: reason ?? 'Rejected' },
    })
    return response.data
  }

  async getWorkflowHistory(id: string) {
    const response = await this.client.get(`/workflows/${id}/history`)
    return response.data
  }

  /** Classic Workflow table rows (tenant-scoped), newest first. */
  async getWorkflowsRecent(limit = 40) {
    const response = await this.client.get('/workflows/recent', { params: { limit } })
    return response.data
  }

  /** Active Omni DSL definitions (slug + version). */
  async getOmniDefinitionsCatalog() {
    const response = await this.client.get('/omni/definitions/catalog')
    return response.data
  }

  async getExecutiveCommandCenter(windowDays = 30) {
    const response = await this.client.get('/executive/command-center', {
      params: { window_days: windowDays },
    })
    return response.data
  }

  async getExecutiveDecisionInbox(limit = 50) {
    const response = await this.client.get('/executive/decision-inbox', { params: { limit } })
    return response.data
  }

  async listAnalyticsBiReports(activeOnly = true) {
    const response = await this.client.get('/analytics/bi/reports', {
      params: { active_only: activeOnly },
    })
    return response.data
  }

  async createAnalyticsBiReport(data: unknown) {
    const response = await this.client.post('/analytics/bi/reports', data)
    return response.data
  }

  async getAnalyticsExportConnectors() {
    const response = await this.client.get('/analytics/export/connectors')
    return response.data
  }

  async getAnalyticsBuilderSchema() {
    const response = await this.client.get('/analytics/bi/builder/schema')
    return response.data
  }

  // --- Process Intelligence (`/api/v1/process-intelligence`) — powers the live analytics charts.
  async getProcessIntelligenceOverview(windowDays = 30) {
    const response = await this.client.get('/process-intelligence/overview', {
      params: { window_days: windowDays },
    })
    return response.data
  }

  async getBenchmarkCompare(windowADays = 7, windowBDays = 30) {
    const response = await this.client.get('/analytics/benchmark/compare', {
      params: { window_a_days: windowADays, window_b_days: windowBDays },
    })
    return response.data
  }

  async getPendingInterruptsSummary(maxAgeHours = 168) {
    const response = await this.client.get('/agents/interrupts/pending', {
      params: { max_age_hours: maxAgeHours, limit: 100 },
    })
    return response.data
  }

  // --- Dashboard aggregations (the 5 charts that were placeholders).
  async getAnalyticsRunsDaily(windowDays = 30) {
    const response = await this.client.get('/analytics/runs/daily', {
      params: { window_days: windowDays },
    })
    return response.data
  }

  async getAnalyticsAgentsPerf(windowDays = 30) {
    const response = await this.client.get('/analytics/agents/perf', {
      params: { window_days: windowDays },
    })
    return response.data
  }

  async getAnalyticsRiskDistribution(windowDays = 30) {
    const response = await this.client.get('/analytics/risk/distribution', {
      params: { window_days: windowDays },
    })
    return response.data
  }

  async getAnalyticsToolsUsage(windowDays = 30) {
    const response = await this.client.get('/analytics/tools/usage', {
      params: { window_days: windowDays },
    })
    return response.data
  }

  async getAnalyticsRunsRecent(limit = 8) {
    const response = await this.client.get('/analytics/runs/recent', {
      params: { limit },
    })
    return response.data
  }

  async getIntegrationsHealth() {
    const response = await this.client.get('/integrations/health')
    return response.data
  }

  async getIntegrationsCapabilities() {
    const response = await this.client.get('/integrations/capabilities')
    return response.data
  }

  /** Dynamic connector catalog (env + live probes; no secrets). */
  async getIntegrationsCatalog() {
    const response = await this.client.get('/integrations/catalog')
    return response.data
  }

  // --- Agents (`/api/v1/agents`) — see `backend/src/agents/routes.py` ---
  /** Unified agentic stack snapshot (public). Use deep=true for DB/Redis probes. */
  async getSystemStatus(deep = false) {
    const response = await this.client.get('/system/status', {
      params: deep ? { deep: true } : {},
    })
    return response.data
  }

  /** Direct URL to system status JSON (for links from UI banners). */
  getSystemStatusUrl(deep = false): string {
    const base = getApiV1Base().replace(/\/$/, '')
    return deep ? `${base}/system/status?deep=true` : `${base}/system/status`
  }

  /** OpenAPI docs on the API origin (not under /api/v1). */
  getOpenApiDocsUrl(): string {
    return `${getBackendOrigin()}/docs`
  }

  async getAgentsStatus() {
    const response = await this.client.get('/agents/status')
    return response.data
  }

  async getAgentsRoadmap() {
    const response = await this.client.get('/agents/roadmap')
    return response.data
  }

  async getCrmCapabilities() {
    const response = await this.client.get('/agents/crm/capabilities')
    return response.data
  }

  async omniflowRun(goal: string, threadId?: string, imageDataUrl?: string | null) {
    const response = await this.client.post('/agents/run', {
      goal,
      thread_id: threadId,
      ...(imageDataUrl ? { image_data_url: imageDataUrl } : {}),
    })
    return response.data
  }

  async omniflowRunAsync(goal: string, threadId?: string, imageDataUrl?: string | null) {
    const response = await this.client.post('/agents/run/async', {
      goal,
      thread_id: threadId,
      ...(imageDataUrl ? { image_data_url: imageDataUrl } : {}),
    })
    return response.data
  }

  async getAgentJob(jobId: string) {
    const response = await this.client.get(`/agents/jobs/${jobId}`)
    return response.data
  }

  async getAgentAudit(n = 20) {
    const response = await this.client.get('/agents/audit', { params: { n } })
    return response.data
  }

  /** Planning: Kanban + Gantt + forecast (`/api/v1/executive/*`, requires workflow permission). */
  async getExecutiveKanbanBoard(windowDays = 30) {
    const response = await this.client.get('/executive/kanban-board', { params: { window_days: windowDays } })
    return response.data
  }

  async getExecutiveGanttTasks(limit = 40) {
    const response = await this.client.get('/executive/gantt/tasks', { params: { limit } })
    return response.data
  }

  async getExecutivePredictiveForecast(historyDays = 21, horizonDays = 7) {
    const response = await this.client.get('/executive/predictive-forecast', {
      params: { history_days: historyDays, horizon_days: horizonDays },
    })
    return response.data
  }

  async getExecutiveNotifications(unreadOnly = false, limit = 50) {
    const response = await this.client.get('/executive/notifications', {
      params: { unread_only: unreadOnly, limit },
    })
    return response.data
  }

  async markExecutiveNotificationRead(id: string) {
    const response = await this.client.patch(`/executive/notifications/${id}/read`)
    return response.data
  }

  async runDataOpsSelfVerify(body: {
    plan_text: string
    python_expr: string
    sample_data?: Record<string, unknown>
    expectation_hint?: string
  }) {
    const response = await this.client.post('/agents/dataops/self-verify', body)
    return response.data
  }

  async runLangGraphDemo(message = 'ping') {
    const response = await this.client.post('/agents/langgraph/run-demo', { message })
    return response.data
  }

  /** Same NL engine as copilot; path is POST /agents/query/nl (requires agents:graph:run). */
  async agentsNlQuery(question: string) {
    const response = await this.client.post('/agents/query/nl', { question })
    return response.data
  }

  async getAgentsInterruptsPending(limit = 50) {
    const response = await this.client.get('/agents/interrupts/pending', { params: { limit } })
    return response.data
  }

  async resolveAgentsInterrupt(interruptId: string, body: { approved: boolean; note?: string }) {
    const response = await this.client.post(`/agents/interrupts/${encodeURIComponent(interruptId)}/resolve`, body)
    return response.data
  }

  async listPurelensSamples() {
    const response = await this.client.get('/purelens/samples')
    return response.data
  }

  async getPurelensSample(sampleId: string) {
    const response = await this.client.get(`/purelens/samples/${encodeURIComponent(sampleId)}`)
    return response.data
  }

  async listPurelensSuppliers() {
    const response = await this.client.get('/purelens/suppliers')
    return response.data
  }

  async listPurelensAlerts() {
    const response = await this.client.get('/purelens/alerts')
    return response.data
  }

  async savePurelensVerdict(
    sampleId: string,
    body: {
      tier: string
      thread_id?: string
      interrupt_id?: string
      dossier_summary?: string
    },
  ) {
    const response = await this.client.post(
      `/purelens/samples/${encodeURIComponent(sampleId)}/verdicts`,
      body,
    )
    return response.data
  }

  async agentsRedact(text: string) {
    const response = await this.client.post('/agents/redact', { text })
    return response.data
  }

  async agentsIngestOutcome(body: {
    tenant_id: string
    correlation_id: string
    agent: string
    correct: boolean
    metadata?: Record<string, unknown>
  }) {
    const response = await this.client.post('/agents/outcomes', body)
    return response.data
  }

  async agentsMetricsRefresh() {
    const response = await this.client.post('/agents/metrics/refresh')
    return response.data
  }

  async agentsPandasSandbox(body: { transform_source: string; rows?: Record<string, unknown>[] }) {
    const response = await this.client.post('/agents/dataops/pandas-sandbox', body)
    return response.data
  }

  async langgraphHitlStart(goal: string, threadId?: string) {
    const response = await this.client.post('/agents/langgraph/hitl/start', {
      goal,
      thread_id: threadId,
    })
    return response.data
  }

  async langgraphHitlResume(threadId: string, approved: boolean, note?: string) {
    const response = await this.client.post('/agents/langgraph/hitl/resume', {
      thread_id: threadId,
      approved,
      note,
    })
    return response.data
  }

  // --- Omni Copilot (`/api/v1/omni/copilot/*`, requires workflow:trigger:create) ---
  async copilotDraftWorkflow(description: string) {
    const response = await this.client.post('/omni/copilot/draft-workflow', { description })
    return response.data
  }

  async copilotSummarize(body: {
    subject_type?: 'workflow_run' | 'audit_trail' | 'record'
    subject_id?: string
    raw_text?: string
  }) {
    const response = await this.client.post('/omni/copilot/summarize', body)
    return response.data
  }

  async copilotMeetingNotes(text: string) {
    const response = await this.client.post('/omni/copilot/meeting-notes', { text })
    return response.data
  }

  async copilotNlQuery(query: string) {
    const response = await this.client.post('/omni/copilot/nl-query', { query })
    return response.data
  }

  async copilotAnomalyScan(scope: 'expense' | 'approvals' | 'vendor_payments' | 'all', windowDays = 30) {
    const response = await this.client.post('/omni/copilot/anomaly-scan', {
      scope,
      window_days: windowDays,
    })
    return response.data
  }
}

export const apiClient = new ApiClient()
