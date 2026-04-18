'use client'

import React from 'react'
import { AppLayout } from '@/components/Layout'
import { Card, Badge, Button } from '@/components/UIComponents'

const LAST_AUDIT_ISO = '2026-03-15'

export default function SettingsPage() {
  return (
    <AppLayout>
      <div className="mb-[22px] flex items-start justify-between flex-wrap gap-[12px]">
        <div>
          <h2 className="text-[19px] font-[700] text-txt-primary mb-[3px]">System Settings</h2>
          <p className="text-[12px] text-txt-secondary">Platform configuration and administration</p>
        </div>
        <Button variant="primary">Save Changes</Button>
      </div>

      <div className="g-auto">
        <Card title="General">
          <div className="info-rows">
            <div className="info-row">
              <div className="info-key">Organization</div>
              <div className="info-val">OmniFlow Demo Corp</div>
            </div>
            <div className="info-row">
              <div className="info-key">Plan</div>
              <div className="info-val">
                <Badge variant="blue">Enterprise</Badge>
              </div>
            </div>
            <div className="info-row">
              <div className="info-key">Timezone</div>
              <div className="info-val">UTC−5 (Eastern)</div>
            </div>
            <div className="info-row">
              <div className="info-key">Language</div>
              <div className="info-val">English (US)</div>
            </div>
            <div className="info-row">
              <div className="info-key">Data Region</div>
              <div className="info-val">US-East</div>
            </div>
          </div>
        </Card>

        <Card
          title="AI agent configuration"
          subtitle="Defaults follow server environment (LLM keys, model routing). Tenant overrides are planned; operators use env + OpenAPI /system/status."
        >
          <div className="info-rows">
            <div className="info-row">
              <div className="info-key">Orchestration</div>
              <div className="info-val">
                <Badge variant="blue">Planner + tool gateway</Badge>
              </div>
            </div>
            <div className="info-row">
              <div className="info-key">Default temperature</div>
              <div className="info-val font-mono text-[12px]">0.2 (deterministic ops)</div>
            </div>
            <div className="info-row">
              <div className="info-key">Max tool rounds</div>
              <div className="info-val font-mono text-[12px]">Per planner budget</div>
            </div>
            <div className="info-row">
              <div className="info-key">Human-in-the-loop</div>
              <div className="info-val">
                <Badge variant="green">Approval gates on sensitive writes</Badge>
              </div>
            </div>
            <div className="info-row">
              <div className="info-key">Audit trail</div>
              <div className="info-val text-[12px] text-txt-secondary">
                Activity feed + workflow history (tenant-scoped)
              </div>
            </div>
          </div>
        </Card>

        <Card title="Security">
          <div className="info-rows">
            <div className="info-row">
              <div className="info-key">MFA</div>
              <div className="info-val">
                <Badge variant="green">Enforced</Badge>
              </div>
            </div>
            <div className="info-row">
              <div className="info-key">SSO</div>
              <div className="info-val">
                <Badge variant="green">SAML Active</Badge>
              </div>
            </div>
            <div className="info-row">
              <div className="info-key">Encryption</div>
              <div className="info-val">
                <Badge variant="green">AES-256</Badge>
              </div>
            </div>
            <div className="info-row">
              <div className="info-key">Session Timeout</div>
              <div className="info-val">30 minutes</div>
            </div>
            <div className="info-row">
              <div className="info-key">API Key Rotation</div>
              <div className="info-val">Every 90 days</div>
            </div>
          </div>
        </Card>

        <Card title="Compliance">
          <div className="info-rows">
            <div className="info-row">
              <div className="info-key">SOC 2 Type II</div>
              <div className="info-val">
                <Badge variant="green">Active</Badge>
              </div>
            </div>
            <div className="info-row">
              <div className="info-key">GDPR</div>
              <div className="info-val">
                <Badge variant="green">Compliant</Badge>
              </div>
            </div>
            <div className="info-row">
              <div className="info-key">HIPAA</div>
              <div className="info-val">
                <Badge variant="green">Available</Badge>
              </div>
            </div>
            <div className="info-row">
              <div className="info-key">ISO 27001</div>
              <div className="info-val">
                <Badge variant="amber">In Progress</Badge>
              </div>
            </div>
            <div className="info-row">
              <div className="info-key">Last audit</div>
              <div className="info-val font-mono text-[12px] text-txt-primary">{LAST_AUDIT_ISO}</div>
            </div>
          </div>
        </Card>
      </div>
    </AppLayout>
  )
}
