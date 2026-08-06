import type { Meta, StoryObj } from '@storybook/react'

import { TraceCell } from './TraceCell'

const meta = {
  title: 'Design System v1.0 / TraceCell',
  component: TraceCell,
  parameters: {
    layout: 'centered',
    docs: {
      description: {
        component:
          'One tool call from a tool_trace. Clickable so every result has a one-click path to its full trace ("the trace is the product").',
      },
    },
  },
  argTypes: {
    outcome: { control: 'select', options: ['ok', 'fail', 'stub', 'skipped'] },
    layout: { control: 'select', options: ['inline', 'row'] },
    latencyMs: { control: { type: 'number' } },
  },
  args: {
    tool: 'crm.getDeal',
    outcome: 'ok',
    layout: 'inline',
    latencyMs: 142,
  },
} satisfies Meta<typeof TraceCell>

export default meta
type Story = StoryObj<typeof meta>

export const OK: Story = { args: { outcome: 'ok' } }
export const Fail: Story = { args: { outcome: 'fail', tool: 'crm.updateDealStage', latencyMs: 2401 } }
export const Stub: Story = { args: { outcome: 'stub', tool: 'finance.payout', latencyMs: 8 } }
export const Skipped: Story = { args: { outcome: 'skipped', tool: 'growth.notifySlack' } }

export const RowLayout: Story = {
  parameters: { layout: 'padded' },
  args: { layout: 'row', provider: 'anthropic' },
  render: (args) => (
    <div style={{ width: 460, display: 'flex', flexDirection: 'column', gap: 8 }}>
      <TraceCell {...args} tool="crm.getDeal" outcome="ok" latencyMs={142} provider="openai" />
      <TraceCell {...args} tool="crm.listContacts" outcome="ok" latencyMs={210} provider="openai" />
      <TraceCell
        {...args}
        tool="crm.updateDealStage"
        outcome="fail"
        latencyMs={2401}
        provider="openai"
      />
      <TraceCell {...args} tool="growth.notifySlack" outcome="skipped" provider="local" />
      <TraceCell {...args} tool="finance.payout" outcome="stub" latencyMs={8} provider="stub" />
    </div>
  ),
}

export const AllOutcomes: Story = {
  parameters: { layout: 'padded' },
  render: () => (
    <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
      <TraceCell tool="crm.getDeal" outcome="ok" latencyMs={142} />
      <TraceCell tool="crm.updateDealStage" outcome="fail" latencyMs={2401} />
      <TraceCell tool="finance.payout" outcome="stub" latencyMs={8} />
      <TraceCell tool="growth.notifySlack" outcome="skipped" />
    </div>
  ),
}
