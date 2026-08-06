import { redirect } from 'next/navigation'

// No run id → open the seeded flagship run.
export default function RunsIndexPage() {
  redirect('/runs/acme-q3-pipeline')
}
