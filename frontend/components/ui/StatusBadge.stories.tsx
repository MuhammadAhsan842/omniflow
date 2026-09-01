import type { Meta, StoryObj } from '@storybook/react'

import { StatusBadge } from './StatusBadge'

const meta = {
  title: 'Design System v1.0 / StatusBadge',
  component: StatusBadge,
  parameters: {
    layout: 'centered',
    docs: {
      description: {
        component:
          'Run / step state pill. Indicator dots pulse on `pending` and `needs-review` to draw the eye.',
      },
    },
  },
  argTypes: {
    status: {
      control: 'select',
      options: ['success', 'pending', 'needs-review', 'error', 'stub'],
    },
    size: { control: 'select', options: ['sm', 'md'] },
    hideIndicator: { control: 'boolean' },
  },
  args: { status: 'success', size: 'sm', hideIndicator: false },
} satisfies Meta<typeof StatusBadge>

export default meta
type Story = StoryObj<typeof meta>

export const Success: Story = { args: { status: 'success' } }
export const Pending: Story = { args: { status: 'pending' } }
export const NeedsReview: Story = { args: { status: 'needs-review' } }
export const Error: Story = { args: { status: 'error' } }
export const Stub: Story = { args: { status: 'stub' } }

export const AllStates: Story = {
  parameters: { layout: 'padded' },
  render: () => (
    <div style={{ display: 'flex', gap: 12, flexWrap: 'wrap' }}>
      <StatusBadge status="success" />
      <StatusBadge status="pending" />
      <StatusBadge status="needs-review" />
      <StatusBadge status="error" />
      <StatusBadge status="stub" />
    </div>
  ),
}

export const Sizes: Story = {
  parameters: { layout: 'padded' },
  render: () => (
    <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
      <StatusBadge status="needs-review" size="sm" />
      <StatusBadge status="needs-review" size="md" />
    </div>
  ),
}

export const CustomLabels: Story = {
  parameters: { layout: 'padded' },
  render: () => (
    <div style={{ display: 'flex', gap: 12 }}>
      <StatusBadge status="success" label="Approved" />
      <StatusBadge status="error" label="Rolled back" />
      <StatusBadge status="stub" label="Mock provider" />
    </div>
  ),
}
