'use client'

import React, { useState } from 'react'
import { AppLayout } from '@/components/Layout'
import { Card, Badge, Button } from '@/components/UIComponents'

const MATRIX_ROWS: [string, string[]][] = [
  ['Dashboard — View', ['✓', '✓', '✓', '✓', '✓', '✓', '✓']],
  ['Dashboard — Configure', ['✓', '✓', '—', '—', '—', '—', '—']],
  ['TalentFlow — View', ['✓', '✓', '✓', '—', '—', '—', '✓']],
  ['TalentFlow — Edit', ['✓', '✓', '✓', '—', '—', '—', '—']],
  ['TalentFlow — Admin', ['✓', '—', '✓', '—', '—', '—', '—']],
  ['FinanceFlow — View', ['✓', '✓', '—', '✓', '◐', '—', '✓']],
  ['FinanceFlow — Edit', ['✓', '✓', '—', '✓', '—', '—', '—']],
  ['FinanceFlow — Approve', ['✓', '—', '—', '✓', '—', '—', '—']],
  ['GrowthFlow — View', ['✓', '✓', '—', '◐', '✓', '◐', '✓']],
  ['GrowthFlow — Edit', ['✓', '✓', '—', '—', '✓', '—', '—']],
  ['GrowthFlow — Admin', ['✓', '—', '—', '—', '✓', '—', '—']],
  ['MarketFlow — View', ['✓', '✓', '—', '—', '◐', '✓', '✓']],
  ['Workflows — Create', ['✓', '✓', '✓', '✓', '✓', '✓', '—']],
  ['AI Agents — Configure', ['✓', '✓', '—', '—', '—', '—', '—']],
  ['AI Agents — Override', ['✓', '✓', '◐', '◐', '◐', '◐', '—']],
  ['RBAC — Manage Roles', ['✓', '—', '—', '—', '—', '—', '—']],
  ['Audit Log — View', ['✓', '✓', '—', '✓', '—', '—', '—']],
]

function Cell({ v }: { v: string }) {
  if (v === '✓') return <td className="chk"><svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5"><polyline points="20 6 9 17 4 12"/></svg></td>
  if (v === '◐') return <td className="partial"><svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><circle cx="12" cy="12" r="10"/><path d="M12 2a10 10 0 0 1 0 20" fill="currentColor" opacity="0.3"/></svg></td>
  return <td className="cross">—</td>
}

export default function RbacPage() {
  const [tab, setTab] = useState('rbac-matrix')

  return (
    <AppLayout>
      <div className="mb-[22px] flex items-start justify-between flex-wrap gap-[12px]">
        <div>
          <h2 className="text-[19px] font-[700] text-txt-primary mb-[3px]">Access Control</h2>
          <p className="text-[12px] text-txt-secondary">Role-Based Access Control · 7 roles defined · All permissions enforced</p>
        </div>
        <div className="flex gap-2">
          <Button variant="ghost">Export Matrix</Button>
          <Button variant="primary">+ Create Role</Button>
        </div>
      </div>

      <div className="tabs">
        {[
          ['rbac-matrix', 'Permission Matrix'],
          ['rbac-roles', 'Role Definitions'],
          ['rbac-agents', 'AI Agent Controls'],
          ['rbac-audit', 'Audit Log'],
        ].map(([id, label]) => (
          <button key={id} type="button" className={`tab-btn ${tab === id ? 'active' : ''}`} onClick={() => setTab(id)}>
            {label}
          </button>
        ))}
      </div>

      <div className={tab === 'rbac-matrix' ? 'tab-content active' : 'tab-content'}>
        <Card
          title="Module Access Matrix"
          headerAction={<Badge variant="blue">7 Roles</Badge>}
          noPadding
          className="mb-4"
        >
          <div className="rbac-wrap">
            <table className="rbac-table">
              <thead>
                <tr>
                  <th>Permission</th>
                  <th>Super Admin</th>
                  <th>Ops Mgr</th>
                  <th>HR Dir</th>
                  <th>Finance Mgr</th>
                  <th>Sales Lead</th>
                  <th>Mktg Head</th>
                  <th>Viewer</th>
                </tr>
              </thead>
              <tbody>
                {MATRIX_ROWS.map(([label, cells]) => (
                  <tr key={label}>
                    <td>{label}</td>
                    {cells.map((c, i) => (
                      <Cell key={i} v={c} />
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <div className="px-[18px] py-3 text-[10.5px] text-txt-muted border-t border-line">
            <span className="text-emerald-400 mr-3"><svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" style={{display:'inline',verticalAlign:'middle',marginRight:'2px'}}><polyline points="20 6 9 17 4 12"/></svg> Full Access</span>
            <span className="text-amber-400 mr-3">◐ Partial / Own Module Only</span>
            <span>— No Access</span>
          </div>
        </Card>
      </div>

      <div className={tab === 'rbac-roles' ? 'tab-content active' : 'tab-content'}>
        <div className="g-auto">
          {[
            ['Super Admin', 'red', 'Highest Privilege', 'Full access to all modules, workflows, AI agents, and system settings. Can manage roles, permissions, integrations, billing, and compliance. Can override any AI Agent decision. Access to all audit logs.'],
            ['Operations Manager', 'blue', 'Cross-Module', 'View and edit access across all modules. Can configure dashboards, manage workflows, and view AI agent activity. Cannot manage RBAC roles or system-level settings.'],
            ['HR Director', 'amber', 'TalentFlow', 'Full admin access to TalentFlow module. Can manage employees, recruitment, reviews, and compliance. View-only access to dashboard. Can override TalentAgent within HR context.'],
            ['Finance Manager', 'green', 'FinanceFlow', 'Full admin access to FinanceFlow. Can process invoices, manage expenses, approve payments, and generate financial reports. Partial view of sales pipeline (revenue data only).'],
            ['Sales Lead', 'cyan', 'GrowthFlow', 'Full admin access to GrowthFlow. Can manage leads, opportunities, contracts, and client onboarding. Partial view of FinanceFlow and MarketFlow. Can override GrowthAgent.'],
            ['Marketing Head', 'purple', 'MarketFlow', 'Full admin access to MarketFlow. Can manage campaigns, audiences, content, and analytics. Partial view of GrowthFlow (lead attribution). Can override MarketAgent.'],
            ['Viewer', 'plain', 'Read Only', 'Read-only access across all modules where granted. Can view dashboards, reports, and workflow statuses. Cannot edit, create, approve records, or configure AI agents.'],
          ].map(([title, variant, tag, body]) => (
            <Card
              key={String(title)}
              title={title}
              headerAction={<Badge variant={variant as 'red' | 'blue' | 'amber' | 'green' | 'cyan' | 'purple' | 'plain'}>{tag}</Badge>}
            >
              <p className="text-[12px] text-txt-secondary leading-relaxed">{body}</p>
            </Card>
          ))}
        </div>
      </div>

      <div className={tab === 'rbac-agents' ? 'tab-content active' : 'tab-content'}>
        <Card title="AI Agent Permission Controls" headerAction={<Badge variant="purple">Governance Layer</Badge>} noPadding>
          <div className="rbac-wrap">
            <table className="rbac-table">
              <thead>
                <tr>
                  <th>AI Agent Control</th>
                  <th>Super Admin</th>
                  <th>Ops Mgr</th>
                  <th>HR Dir</th>
                  <th>Finance Mgr</th>
                  <th>Sales Lead</th>
                  <th>Mktg Head</th>
                  <th>Viewer</th>
                </tr>
              </thead>
              <tbody>
                {[
                  ['View Agent Decisions', ['✓', '✓', '✓', '✓', '✓', '✓', '✓']],
                  ['Override TalentAgent', ['✓', '✓', '✓', '—', '—', '—', '—']],
                  ['Override FinanceAgent', ['✓', '✓', '—', '✓', '—', '—', '—']],
                  ['Override GrowthAgent', ['✓', '✓', '—', '—', '✓', '—', '—']],
                  ['Override MarketAgent', ['✓', '✓', '—', '—', '—', '✓', '—']],
                  ['Configure Autonomy Level', ['✓', '✓', '—', '—', '—', '—', '—']],
                  ['Set Approval Thresholds', ['✓', '◐', '—', '—', '—', '—', '—']],
                  ['View Audit Trails', ['✓', '✓', '◐', '◐', '◐', '◐', '—']],
                  ['Rollback Agent Actions', ['✓', '◐', '—', '—', '—', '—', '—']],
                  ['Disable / Enable Agents', ['✓', '—', '—', '—', '—', '—', '—']],
                ].map(([label, cells]) => (
                  <tr key={String(label)}>
                    <td>{label}</td>
                    {(cells as string[]).map((c, i) => (
                      <Cell key={i} v={c} />
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      </div>

      <div className={tab === 'rbac-audit' ? 'tab-content active' : 'tab-content'}>
        <Card title="Access Audit Log" headerAction={<Badge variant="blue">Last 24 Hours</Badge>} noPadding>
          <table className="tbl w-full border-collapse">
            <thead className="bg-bg-raised">
              <tr>
                <th>Time</th>
                <th>User</th>
                <th>Role</th>
                <th>Action</th>
                <th>Module</th>
                <th>Result</th>
              </tr>
            </thead>
            <tbody>
              {[
                ['14:32', 'Emma Anderson', 'Super Admin', 'red', 'Modified RBAC permissions', 'Settings', 'Allowed', 'green'],
                ['14:18', 'David Park', 'HR Director', 'amber', 'Approved hire — Sarah Chen', 'TalentFlow', 'Allowed', 'green'],
                ['13:55', 'Lisa Wong', 'Finance Mgr', 'green', 'Approved invoice INV-0847', 'FinanceFlow', 'Allowed', 'green'],
                ['13:42', 'Mark Stevens', 'Sales Lead', 'cyan', 'Attempted RBAC edit', 'Settings', 'Denied', 'red'],
                ['13:30', 'Jane Cooper', 'Viewer', 'plain', 'Attempted invoice edit', 'FinanceFlow', 'Denied', 'red'],
                ['12:15', 'GrowthAgent', 'AI Agent', 'purple', 'Auto-generated contract (escalated)', 'GrowthFlow', 'Approval Req.', 'amber'],
                ['11:48', 'FinanceAgent', 'AI Agent', 'purple', 'Batch invoices processed', 'FinanceFlow', 'Allowed', 'green'],
              ].map(([time, user, role, rv, action, mod, res, resv]) => (
                <tr key={String(time) + String(user)}>
                  <td className="mono">{time}</td>
                  <td>{user}</td>
                  <td>
                    <Badge variant={rv as 'red' | 'amber' | 'green' | 'cyan' | 'plain' | 'purple'}>{role}</Badge>
                  </td>
                  <td className="text-[12px] text-txt-primary">{action}</td>
                  <td>{mod}</td>
                  <td>
                    <Badge variant={resv as 'green' | 'red' | 'amber'}>{res}</Badge>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </Card>
      </div>
    </AppLayout>
  )
}
