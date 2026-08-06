/**
 * Design System v1.0 — live showcase.
 *
 * Demo route at /design-system. Renders every new primitive against
 * the live token system through Next.js's own build pipeline.
 * Density toggle in the header proves the data-density="comfortable"
 * mechanism reskins the subtree without prop changes.
 */
'use client'

import * as React from 'react'

import { Button } from '@/components/ui/Button'
import { RiskBadge } from '@/components/ui/RiskBadge'
import { StatusBadge } from '@/components/ui/StatusBadge'
import { TraceCell } from '@/components/ui/TraceCell'
import { ProviderBadge } from '@/components/ui/ProviderBadge'

type Density = 'compact' | 'comfortable'

const SAMPLE_TRACE = [
  { tool: 'crm.getDeal', outcome: 'ok' as const, latencyMs: 142, provider: 'openai' },
  { tool: 'crm.listContacts', outcome: 'ok' as const, latencyMs: 210, provider: 'openai' },
  { tool: 'crm.updateDealStage', outcome: 'fail' as const, latencyMs: 2401, provider: 'openai' },
  { tool: 'growth.notifySlack', outcome: 'skipped' as const, provider: 'local' },
  { tool: 'finance.payout', outcome: 'stub' as const, latencyMs: 8, provider: 'stub' },
]

function Section({ title, subtitle, children }: { title: string; subtitle?: string; children: React.ReactNode }) {
  return (
    <section className="rounded-ds-lg border border-border-subtle bg-surface-1 p-6 shadow-elev-1">
      <header className="mb-5">
        <h2 className="text-ds-lg font-semibold text-fg-primary tracking-tight">{title}</h2>
        {subtitle && <p className="mt-1 text-ds-sm text-fg-tertiary">{subtitle}</p>}
      </header>
      <div className="flex flex-wrap items-start gap-4">{children}</div>
    </section>
  )
}

function Caption({ children }: { children: React.ReactNode }) {
  return (
    <span className="text-ds-xs uppercase tracking-wide text-fg-tertiary font-mono">{children}</span>
  )
}

function Cluster({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div className="flex flex-col gap-2">
      <Caption>{label}</Caption>
      <div className="flex flex-wrap items-center gap-2">{children}</div>
    </div>
  )
}

export default function DesignSystemPage() {
  const [density, setDensity] = React.useState<Density>('compact')

  return (
    <main
      data-density={density}
      className="min-h-screen bg-surface-0 text-fg-primary"
      style={{ fontFamily: 'var(--font-sans-ds)' }}
    >
      <div className="mx-auto max-w-[1100px] px-8 py-12">
        <header className="mb-10 flex items-end justify-between gap-6 border-b border-border-subtle pb-6">
          <div>
            <p className="text-ds-xs uppercase tracking-wide text-fg-tertiary font-mono">
              OmniFlow · Design System v1.0
            </p>
            <h1 className="mt-2 text-ds-3xl font-semibold tracking-tight">
              Token-driven primitives, dark by default
            </h1>
            <p className="mt-2 max-w-[640px] text-ds-base text-fg-secondary">
              Substrate-only: every chip, button, and trace cell consumes the v1.0 token chain
              (<code className="font-mono text-ds-sm text-fg-primary">--surface-*</code>,{' '}
              <code className="font-mono text-ds-sm text-fg-primary">--fg-*</code>,{' '}
              <code className="font-mono text-ds-sm text-fg-primary">--risk-*</code>,{' '}
              <code className="font-mono text-ds-sm text-fg-primary">--status-*</code>,{' '}
              <code className="font-mono text-ds-sm text-fg-primary">--trace-*</code>,{' '}
              <code className="font-mono text-ds-sm text-fg-primary">--viz-*</code>). Existing pages
              are untouched.
            </p>
          </div>

          <div className="flex flex-col items-end gap-2">
            <Caption>Density</Caption>
            <div className="inline-flex rounded-ds-md border border-border-default p-0.5">
              <Button
                variant={density === 'compact' ? 'secondary' : 'ghost'}
                size="sm"
                onClick={() => setDensity('compact')}
              >
                Compact
              </Button>
              <Button
                variant={density === 'comfortable' ? 'secondary' : 'ghost'}
                size="sm"
                onClick={() => setDensity('comfortable')}
              >
                Comfortable
              </Button>
            </div>
          </div>
        </header>

        <div className="flex flex-col gap-6">
          <Section
            title="Button"
            subtitle="Six variants, four sizes, density-aware heights via --button-h."
          >
            <Cluster label="Variants">
              <Button variant="primary">Approve run</Button>
              <Button variant="secondary">Cancel</Button>
              <Button variant="outline">View trace</Button>
              <Button variant="ghost">Skip</Button>
              <Button variant="destructive">Reject</Button>
              <Button variant="link">See details</Button>
            </Cluster>
            <Cluster label="Sizes">
              <Button size="sm">Small</Button>
              <Button size="md">Medium</Button>
              <Button size="lg">Large</Button>
            </Cluster>
            <Cluster label="With icon">
              <Button
                iconLeft={
                  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                    <polyline points="20 6 9 17 4 12" />
                  </svg>
                }
              >
                Approve
              </Button>
              <Button
                variant="destructive"
                iconLeft={
                  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                    <line x1="18" y1="6" x2="6" y2="18" />
                    <line x1="6" y1="6" x2="18" y2="18" />
                  </svg>
                }
              >
                Reject
              </Button>
            </Cluster>
            <Cluster label="Disabled">
              <Button disabled>Cannot proceed</Button>
              <Button variant="secondary" disabled>
                Locked
              </Button>
            </Cluster>
          </Section>

          <Section
            title="RiskBadge"
            subtitle="First-class risk visualization. Bands: low (<0.3) / med (<0.7) / high (≥0.7)."
          >
            <Cluster label="All bands">
              <RiskBadge score={0.12} />
              <RiskBadge score={0.5} />
              <RiskBadge score={0.85} />
            </Cluster>
            <Cluster label="Sizes">
              <RiskBadge score={0.82} size="sm" />
              <RiskBadge score={0.82} size="md" />
            </Cluster>
            <Cluster label="Corner placement">
              <div className="relative w-[320px] rounded-ds-md border border-border-subtle bg-surface-2 p-4 pr-[120px]">
                <RiskBadge score={0.82} variant="corner" />
                <div className="text-ds-base font-medium text-fg-primary">
                  Step 4 · finance.payout
                </div>
                <div className="mt-1 text-ds-sm text-fg-tertiary">
                  Approval gate triggered — $42,000 requested.
                </div>
              </div>
            </Cluster>
            <Cluster label="Stripe variant">
              <div className="relative w-[360px] overflow-hidden rounded-ds-md border border-border-subtle bg-surface-2 py-3 pl-5 pr-[120px]">
                <RiskBadge score={0.91} variant="stripe" />
                <div className="text-ds-base font-medium text-fg-primary">
                  Step 6 · talent.send_offer
                </div>
                <div className="mt-1 text-ds-sm text-fg-tertiary">
                  Unverified manager signature on file.
                </div>
              </div>
            </Cluster>
          </Section>

          <Section
            title="StatusBadge"
            subtitle="Five canonical run/step states. Indicator pulses on `pending` and `needs-review`."
          >
            <Cluster label="All states">
              <StatusBadge status="success" />
              <StatusBadge status="pending" />
              <StatusBadge status="needs-review" />
              <StatusBadge status="error" />
              <StatusBadge status="stub" />
            </Cluster>
            <Cluster label="Sizes">
              <StatusBadge status="needs-review" size="sm" />
              <StatusBadge status="needs-review" size="md" />
            </Cluster>
            <Cluster label="Custom labels">
              <StatusBadge status="success" label="Approved" />
              <StatusBadge status="error" label="Rolled back" />
              <StatusBadge status="stub" label="Mock provider" />
            </Cluster>
          </Section>

          <Section
            title="ProviderBadge"
            subtitle="Which provider actually ran the step — never what was planned."
          >
            <Cluster label="Known providers">
              <ProviderBadge provider="openai" />
              <ProviderBadge provider="anthropic" />
              <ProviderBadge provider="google" />
              <ProviderBadge provider="azure" />
              <ProviderBadge provider="aws-bedrock" />
              <ProviderBadge provider="cohere" />
              <ProviderBadge provider="mistral" />
              <ProviderBadge provider="local" />
              <ProviderBadge provider="stub" />
            </Cluster>
            <Cluster label="Unknown vendor (passthrough)">
              <ProviderBadge provider="custom-on-prem-llm" />
            </Cluster>
            <Cluster label="Sizes & surfaces">
              <ProviderBadge provider="anthropic" size="sm" />
              <ProviderBadge provider="anthropic" size="md" />
              <ProviderBadge provider="anthropic" surface="outline" />
            </Cluster>
          </Section>

          <Section
            title="TraceCell — the trace is the product"
            subtitle="One tool call per row. Clickable, focus-ringed, monospace latency. Combines outcome + provider in one scannable surface."
          >
            <div className="flex w-full flex-col gap-2">
              <Caption>Sample tool_trace (5 calls)</Caption>
              <div className="flex flex-col gap-2">
                {SAMPLE_TRACE.map((row) => (
                  <TraceCell
                    key={row.tool}
                    tool={row.tool}
                    outcome={row.outcome}
                    latencyMs={row.latencyMs}
                    provider={row.provider}
                    layout="row"
                  />
                ))}
              </div>
              <p className="mt-2 text-ds-sm text-fg-tertiary">
                Notice how a failing <code className="font-mono">crm.updateDealStage</code> and a{' '}
                <code className="font-mono">stub</code> finance call would each be invisible if we
                only trusted the assistant&apos;s top-line message. The trace surface flags both.
              </p>
            </div>
          </Section>

          <Section title="Combined surface" subtitle="What a Run Detail step row could look like.">
            <article className="relative w-full overflow-hidden rounded-ds-md border border-border-subtle bg-surface-2 py-3 pl-5 pr-4">
              <RiskBadge score={0.82} variant="stripe" />
              <div className="flex items-center justify-between gap-3">
                <div className="min-w-0">
                  <div className="flex items-center gap-2">
                    <span className="text-ds-base font-medium text-fg-primary">
                      Step 4 · agent.finance.payout_writer
                    </span>
                    <StatusBadge status="needs-review" />
                    <ProviderBadge provider="openai" />
                  </div>
                  <div className="mt-1 text-ds-sm text-fg-secondary">
                    Requested $42,000 transfer to vendor &ldquo;Acme Coffee Roasters&rdquo;.
                  </div>
                  <div className="mt-3 flex flex-wrap gap-1.5">
                    <TraceCell tool="crm.getVendor" outcome="ok" latencyMs={84} />
                    <TraceCell tool="finance.lookupBudget" outcome="ok" latencyMs={120} />
                    <TraceCell tool="finance.payout" outcome="stub" latencyMs={8} />
                  </div>
                </div>
                <div className="flex shrink-0 flex-col gap-2">
                  <Button variant="primary" size="sm">
                    Approve
                  </Button>
                  <Button variant="destructive" size="sm">
                    Reject
                  </Button>
                </div>
              </div>
            </article>
          </Section>
        </div>

        <footer className="mt-12 border-t border-border-subtle pt-6 text-ds-sm text-fg-tertiary">
          <p>
            All primitives consume only v1.0 token utilities. Toggle density above to see{' '}
            <code className="font-mono">--button-h</code> swap from <code className="font-mono">32px</code> →
            <code className="font-mono"> 38px</code> across the entire surface.
          </p>
        </footer>
      </div>
    </main>
  )
}
