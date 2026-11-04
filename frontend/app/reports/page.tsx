'use client'

import React from 'react'
import Link from 'next/link'
import { AppLayout } from '@/components/Layout'
import { Card } from '@/components/UIComponents'

export default function ReportsPage() {
  return (
    <AppLayout>
      <div className="p-6 max-w-3xl mx-auto space-y-4">
        <h1 className="text-[20px] font-semibold text-txt-primary">Reports</h1>
        <Card className="!p-4 text-[13px] text-txt-secondary space-y-2">
          <p>
            Dossiers are produced by the Report Writer during an inspection run. Open a case, run
            inspection, and review the report step output plus the audit trail on the case page.
          </p>
          <p className="text-txt-muted text-[12px]">
            Roadmap / Phase 2: RASFF export, adulterant spectral libraries, and lab calibration are not
            implemented in this demo.
          </p>
          <Link href="/cases" className="text-brand text-[13px] inline-block mt-2">
            Go to cases →
          </Link>
        </Card>
      </div>
    </AppLayout>
  )
}
