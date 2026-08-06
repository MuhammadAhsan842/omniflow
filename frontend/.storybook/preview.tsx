import type { Preview } from '@storybook/react'
import * as React from 'react'

// Pulls in @import "tailwindcss", legacy tokens, v1.0 design tokens,
// the @theme inline mapping, and the existing component CSS.
import '../app/globals.css'

const preview: Preview = {
  parameters: {
    layout: 'centered',
    backgrounds: {
      default: 'surface-0',
      values: [
        { name: 'surface-0', value: 'hsl(224 14% 6%)' },
        { name: 'surface-1', value: 'hsl(224 14% 9%)' },
        { name: 'surface-2', value: 'hsl(224 14% 12%)' },
        { name: 'light', value: 'hsl(0 0% 100%)' },
      ],
    },
    controls: {
      matchers: { color: /(background|color)$/i, date: /Date$/i },
    },
    a11y: { test: 'todo' },
  },
  globalTypes: {
    theme: {
      description: 'Color theme (root class)',
      defaultValue: 'dark',
      toolbar: {
        title: 'Theme',
        icon: 'paintbrush',
        items: [
          { value: 'dark', title: 'Dark' },
          { value: 'light', title: 'Light' },
        ],
        dynamicTitle: true,
      },
    },
    density: {
      description: 'UI density (data-density)',
      defaultValue: 'compact',
      toolbar: {
        title: 'Density',
        icon: 'arrowleftright',
        items: [
          { value: 'compact', title: 'Compact (default)' },
          { value: 'comfortable', title: 'Comfortable' },
        ],
        dynamicTitle: true,
      },
    },
  },
  decorators: [
    (Story, context) => {
      const theme = (context.globals.theme as string) ?? 'dark'
      const density = (context.globals.density as string) ?? 'compact'
      return (
        <div
          className={theme}
          data-density={density}
          style={{
            background: 'hsl(var(--surface-0))',
            color: 'hsl(var(--fg-primary))',
            padding: 32,
            minWidth: 240,
            borderRadius: 'var(--ds-radius-lg)',
          }}
        >
          <Story />
        </div>
      )
    },
  ],
}

export default preview
