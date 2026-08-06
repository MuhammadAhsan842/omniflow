import type { Meta, StoryObj } from '@storybook/react'

import { ProviderBadge } from './ProviderBadge'

const meta = {
  title: 'Design System v1.0 / ProviderBadge',
  component: ProviderBadge,
  parameters: {
    layout: 'centered',
    docs: {
      description: {
        component:
          'Shows the model provider that actually executed a step. The planner sometimes dispatches to the wrong provider; this badge surfaces what was used, not what was planned.',
      },
    },
  },
  argTypes: {
    provider: {
      control: 'select',
      options: ['openai', 'anthropic', 'google', 'azure', 'aws-bedrock', 'cohere', 'mistral', 'local', 'stub', 'unknown-vendor'],
    },
    size: { control: 'select', options: ['sm', 'md'] },
    surface: { control: 'select', options: ['muted', 'outline'] },
    hideDot: { control: 'boolean' },
  },
  args: { provider: 'openai', size: 'sm', surface: 'muted', hideDot: false },
} satisfies Meta<typeof ProviderBadge>

export default meta
type Story = StoryObj<typeof meta>

export const OpenAI: Story = { args: { provider: 'openai' } }
export const Anthropic: Story = { args: { provider: 'anthropic' } }
export const Local: Story = { args: { provider: 'local' } }
export const Stub: Story = { args: { provider: 'stub' } }
export const Unknown: Story = { args: { provider: 'unknown-vendor' } }

export const AllProviders: Story = {
  parameters: { layout: 'padded' },
  render: () => (
    <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
      <ProviderBadge provider="openai" />
      <ProviderBadge provider="anthropic" />
      <ProviderBadge provider="google" />
      <ProviderBadge provider="azure" />
      <ProviderBadge provider="aws-bedrock" />
      <ProviderBadge provider="cohere" />
      <ProviderBadge provider="mistral" />
      <ProviderBadge provider="local" />
      <ProviderBadge provider="stub" />
      <ProviderBadge provider="custom-vendor" />
    </div>
  ),
}

export const Sizes: Story = {
  parameters: { layout: 'padded' },
  render: () => (
    <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
      <ProviderBadge provider="anthropic" size="sm" />
      <ProviderBadge provider="anthropic" size="md" />
    </div>
  ),
}

export const Surfaces: Story = {
  parameters: { layout: 'padded' },
  render: () => (
    <div style={{ display: 'flex', gap: 8 }}>
      <ProviderBadge provider="openai" surface="muted" />
      <ProviderBadge provider="openai" surface="outline" />
    </div>
  ),
}
