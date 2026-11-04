'use client'

import React from 'react'
import { AppLayout } from '@/components/Layout'
import { Card, Badge, Button } from '@/components/UIComponents'
import { useNotification } from '@/hooks/useNotification'

export default function SettingsPage() {
  const { notify } = useNotification()

  return (
    <AppLayout>
      <div className="mb-[22px] flex items-start justify-between flex-wrap gap-[12px]">
        <div>
          <h2 className="text-[19px] font-[700] text-txt-primary mb-[3px]">Settings</h2>
          <p className="text-[12px] text-txt-secondary">
            Read-only demo configuration for the PureLens regulator console
          </p>
        </div>
        <Button
          variant="primary"
          onClick={() =>
            notify(
              'PureLens',
              'Demo settings are read-only — no changes were saved.',
              'info',
            )
          }
        >
          Save Changes
        </Button>
      </div>

      <div className="g-auto">
        <Card title="Organization">
          <div className="info-rows">
            <div className="info-row">
              <div className="info-key">Organization</div>
              <div className="info-val">Mauritius Food Safety Authority (demo)</div>
            </div>
            <div className="info-row">
              <div className="info-key">Product</div>
              <div className="info-val">
                <Badge variant="blue">PureLens</Badge>
              </div>
            </div>
            <div className="info-row">
              <div className="info-key">Timezone</div>
              <div className="info-val">Indian/Mauritius (UTC+4)</div>
            </div>
            <div className="info-row">
              <div className="info-key">Language</div>
              <div className="info-val">English</div>
            </div>
          </div>
        </Card>

        <Card
          title="Inspection agents"
          subtitle="LLM judgment + deterministic rules. Not a lab instrument."
        >
          <div className="info-rows">
            <div className="info-row">
              <div className="info-key">Pipeline</div>
              <div className="info-val text-[12px]">
                insight → visual / geo / supplier / complaint → report → verify
              </div>
            </div>
            <div className="info-row">
              <div className="info-key">Vision</div>
              <div className="info-val">
                <Badge variant="green">OpenAI multimodal when configured</Badge>
              </div>
            </div>
            <div className="info-row">
              <div className="info-key">Human-in-the-loop</div>
              <div className="info-val">
                <Badge variant="green">Pauses on final HIGH / CRITICAL tier</Badge>
              </div>
            </div>
            <div className="info-row">
              <div className="info-key">Audit trail</div>
              <div className="info-val text-[12px] text-txt-secondary">
                Per-step outputs retained on each inspection run
              </div>
            </div>
          </div>
        </Card>

        <Card title="Roles (demo)">
          <div className="info-rows">
            <div className="info-row">
              <div className="info-key">Inspector</div>
              <div className="info-val">Run inspections, approve / reject HITL gates</div>
            </div>
            <div className="info-row">
              <div className="info-key">Supervisor</div>
              <div className="info-val text-txt-muted">Roadmap / Phase 2</div>
            </div>
            <div className="info-row">
              <div className="info-key">Viewer</div>
              <div className="info-val text-txt-muted">Roadmap / Phase 2</div>
            </div>
          </div>
        </Card>

        <Card title="Honesty notes">
          <div className="info-rows">
            <div className="info-row">
              <div className="info-key">Lab confirmation</div>
              <div className="info-val">Not claimed — investigative lead only</div>
            </div>
            <div className="info-row">
              <div className="info-key">Accuracy %</div>
              <div className="info-val">Not displayed (no fabricated stats)</div>
            </div>
            <div className="info-row">
              <div className="info-key">Roadmap</div>
              <div className="info-val text-[12px]">
                RASFF, spectral libraries, lab calibration — labelled Phase 2 only
              </div>
            </div>
          </div>
        </Card>
      </div>
    </AppLayout>
  )
}
