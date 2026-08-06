import type { Meta, StoryObj } from '@storybook/react'

import { RiskBadge } from './RiskBadge'

const meta = {
  title: 'Design System v1.0 / RiskBadge',
  component: RiskBadge,
  parameters: {
    layout: 'centered',
    docs: {
      description: {
        component:
          'Surfaces a 0.0–1.0 risk score as a first-class visual citizen. Bands: low (<0.3), med (<0.7), high (≥0.7).',
      },
    },
  },
  argTypes: {
    score: { control: { type: 'range', min: 0, max: 1, step: 0.05 } },
    variant: { control: 'select', options: ['inline', 'corner', 'stripe'] },
    size: { control: 'select', options: ['sm', 'md'] },
    showScore: { control: 'boolean' },
  },
  args: { score: 0.82, variant: 'inline', size: 'sm', showScore: true },
} satisfies Meta<typeof RiskBadge>

export default meta
type Story = StoryObj<typeof meta>

export const High: Story = { args: { score: 0.82 } }
export const Medium: Story = { args: { score: 0.5 } }
export const Low: Story = { args: { score: 0.12 } }

export const AllBands: Story = {
  render: () => (
    <div style={{ display: 'flex', gap: 12, flexWrap: 'wrap' }}>
      <RiskBadge score={0.1} />
      <RiskBadge score={0.45} />
      <RiskBadge score={0.85} />
    </div>
  ),
}

export const Sizes: Story = {
  render: () => (
    <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
      <RiskBadge score={0.8} size="sm" />
      <RiskBadge score={0.8} size="md" />
    </div>
  ),
}

export const InCard: Story = {
  parameters: { layout: 'padded' },
  render: () => (
    <div
      style={{
        position: 'relative',
        width: 360,
        padding: 16,
        background: 'hsl(var(--surface-1))',
        border: '1px solid hsl(var(--bd-subtle))',
        borderRadius: 'var(--ds-radius-md)',
      }}
    >
      <RiskBadge score={0.82} variant="corner" />
      <p style={{ color: 'hsl(var(--fg-secondary))', fontSize: 13, paddingRight: 100 }}>
        crm.updateDealStage returned <code>ok=false</code> but the assistant
        message claimed success.
      </p>
    </div>
  ),
}

export const StripeInCard: Story = {
  parameters: { layout: 'padded' },
  render: () => (
    <div
      style={{
        position: 'relative',
        width: 420,
        padding: '14px 16px 14px 20px',
        background: 'hsl(var(--surface-1))',
        border: '1px solid hsl(var(--bd-subtle))',
        borderRadius: 'var(--ds-radius-md)',
        overflow: 'hidden',
      }}
    >
      <RiskBadge score={0.91} variant="stripe" />
      <div style={{ color: 'hsl(var(--fg-primary))', fontSize: 14, fontWeight: 500, marginRight: 110 }}>
        Step 4 · agent.finance.payout_writer
      </div>
      <div style={{ color: 'hsl(var(--fg-tertiary))', fontSize: 12, marginTop: 4 }}>
        Requested $42,000 transfer — approval gate triggered.
      </div>
    </div>
  ),
}
