'use client'

import React from 'react'

export type FlowStep = { id: string; label: string; active?: boolean }

export function FlowStepper({ steps }: { steps: FlowStep[] }) {
  return (
    <div className="flow-stepper">
      {steps.map((step, i) => (
        <React.Fragment key={step.id}>
          <div className="flow-step" data-active={step.active ? 'true' : 'false'}>
            <div className="flow-step-dot" />
            <span className="flow-step-label">{step.label}</span>
          </div>
          {i < steps.length - 1 && (
            <div className="flow-connector" aria-hidden>
              <div className="flow-connector-line" />
              <svg
                width="12"
                height="12"
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                strokeWidth="2"
                className="shrink-0 mx-0.5"
              >
                <path d="M5 12h14M12 5l7 7-7 7" />
              </svg>
            </div>
          )}
        </React.Fragment>
      ))}
    </div>
  )
}
