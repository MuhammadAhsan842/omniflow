# OmniFlow Workflow Engine Design

## Overview

The Workflow Engine is the orchestration backbone of OmniFlow. It manages long-running, multi-step business processes with human approval gates, error handling, and cross-module coordination.

## Architecture

### Workflow Model

```
Workflow = Sequence of Steps + Conditional Logic + Event Triggers

Example: Candidate Onboarding Workflow

Trigger: Event('candidate.hired')
  ↓
Step 1: Create Employee Record (HR System)
  ├─ Action: employee_record.create(candidate_id)
  ├─ Result: employee_id assigned
  └─ On Error: Notify HR Manager, Retry 3x
  
Step 2: Setup IT Equipment (Parallel)
  ├─ Action: laptop.order(employee_id)
  ├─ Action: email.setup(employee_id)
  ├─ Action: access.provision(employee_id)
  └─ Await All: 3 parallel tasks
  
Step 3: Conditional Branch on Salary
  ├─ IF salary > $100K:
  │  └─ Step 3a: Route to Finance for bonus setup
  └─ ELSE:
     └─ Step 3b: Standard salary only
     
Step 4: Human Approval Gate
  ├─ Pause Workflow
  ├─ Notify Department Head
  ├─ Wait for Approval (timeout: 24 hours)
  └─ On Timeout: Auto-escalate to HR Manager
  
Step 5: Send Welcome Communication
  ├─ Action: send_email('Welcome to OmniFlow')
  ├─ Action: schedule_meeting('1:1 with Manager')
  └─ Continue on success
  
Step 6: Log Completion
  └─ Mark workflow complete, update metrics
```

### Workflow Execution State Machine

```
┌─────────────┐
│   DRAFT     │ Not yet activated
└──────┬──────┘
       │ Activate
       ▼
┌─────────────┐
│   ACTIVE    │ Waiting for trigger
└──────┬──────┘
       │ Trigger received
       ▼
┌─────────────┐
│   RUNNING   │ Executing steps
├─────┬───────┤
│     │
├─────▼──────┐ ┌─────────────┐
│ PAUSED     │ │ FAILED      │ Step failed, no retry
│ (Human     │ │ (max retry) │
│  approval) │ └─────────────┘
│            │
│ RESUMED    │ User approved
└─────┬──────┘
      ▼
┌─────────────┐
│  COMPLETED  │ All steps finished
└─────────────┘
```

## Implementation with Temporal

Temporal is a microservice orchestration engine that handles:
- ✅ Durable execution (survives failures)
- ✅ Human-in-the-loop (pause/resume)
- ✅ Retry logic with exponential backoff
- ✅ Workflow history & audit trail
- ✅ Cross-service coordination

### Temporal Setup

```bash
# Docker Compose for local development
docker run -d \
  --name temporal \
  -p 7233:7233 \
  -p 8233:8233 \
  temporalio/auto-setup:latest
```

### TypeScript Workflow Definition

```typescript
// backend/src/workflow/workflows.ts

import {
  proxyActivities,
  defineSignal,
  defineQuery,
  setHandler,
  getWorkflowInfo,
  workflowInfo
} from '@temporalio/workflow';

import type * as activities from './activities';

// Proxy activities (stub calls to actual implementations)
const { 
  createEmployeeRecord,
  orderLaptop,
  setupEmail,
  provisionAccess,
  sendWelcomeEmail,
  scheduleOnboarding1on1
} = proxyActivities<typeof activities>({
  startToCloseTimeout: '10 minute',
  retryPolicy: {
    initialInterval: '1 second',
    maximumInterval: '1 minute',
    maximumAttempts: 3
  }
});

// Define signals for human interaction
export const approvalSignal = defineSignal<[boolean]>('approval');
export const cancelSignal = defineSignal<[]>('cancel');

// Define queries for workflow status
export const statusQuery = defineQuery<WorkflowStatus>('status');

interface WorkflowInput {
  candidateId: string;
  tenantId: string;
  salary: number;
  departmentHead: string;
}

interface WorkflowStatus {
  currentStep: string;
  status: 'running' | 'paused' | 'completed' | 'failed';
  approvalPending: boolean;
}

/**
 * Candidate Onboarding Workflow
 * Triggered when a candidate is hired
 */
export async function candidateOnboardingWorkflow(input: WorkflowInput) {
  const { candidateId, tenantId, salary, departmentHead } = input;
  
  let currentStep = 'init';
  let approved = false;
  let status: WorkflowStatus = {
    currentStep,
    status: 'running',
    approvalPending: false
  };
  
  // Set up signal handlers
  setHandler(approvalSignal, (decision: boolean) => {
    approved = decision;
    console.log(`Approval signal received: ${decision}`);
  });
  
  setHandler(cancelSignal, () => {
    throw new Error('Workflow cancelled by user');
  });
  
  // Set up query handler
  setHandler(statusQuery, () => status);
  
  try {
    // === STEP 1: Create Employee Record ===
    currentStep = 'create_employee_record';
    status = { ...status, currentStep, status: 'running' };
    
    const employeeId = await createEmployeeRecord({
      candidate_id: candidateId,
      tenant_id: tenantId,
      start_date: new Date().toISOString()
    });
    
    console.log(`✅ Employee created: ${employeeId}`);
    
    // === STEP 2: Parallel Setup Tasks ===
    currentStep = 'parallel_setup';
    status = { ...status, currentStep };
    
    // Run in parallel using Promise.all
    await Promise.all([
      orderLaptop({ employee_id: employeeId, tenant_id: tenantId }),
      setupEmail({ employee_id: employeeId, tenant_id: tenantId }),
      provisionAccess({ employee_id: employeeId, tenant_id: tenantId })
    ]);
    
    console.log(`✅ IT setup complete`);
    
    // === STEP 3: Conditional Branch ===
    currentStep = 'conditional_salary_check';
    status = { ...status, currentStep };
    
    if (salary > 100000) {
      // Trigger Finance workflow for bonus setup
      console.log(`📊 Salary > $100K, routing to Finance`);
      // In real implementation, would start bonus setup workflow
    }
    
    // === STEP 4: Human Approval Gate ===
    currentStep = 'human_approval';
    status = { ...status, currentStep, status: 'paused', approvalPending: true };
    
    console.log(`⏸️  Waiting for approval from ${departmentHead}`);
    
    // Wait for approval signal with 24-hour timeout
    const approvalTimeout = 24 * 60 * 60 * 1000; // 24 hours in ms
    
    // Temporal's condition waiting (this blocks until signal received)
    let approvalReceived = false;
    const startTime = Date.now();
    
    while (!approvalReceived && (Date.now() - startTime) < approvalTimeout) {
      if (approved) {
        approvalReceived = true;
        break;
      }
      // Sleep briefly to avoid busy loop
      await new Promise(resolve => setTimeout(resolve, 1000));
    }
    
    if (!approvalReceived) {
      console.log(`⚠️  Approval timeout, auto-escalating`);
      // In production, escalate to higher authority
    }
    
    status = { ...status, status: 'running', approvalPending: false };
    
    // === STEP 5: Send Communications ===
    currentStep = 'communications';
    status = { ...status, currentStep };
    
    await Promise.all([
      sendWelcomeEmail({ employee_id: employeeId, tenant_id: tenantId }),
      scheduleOnboarding1on1({ 
        employee_id: employeeId,
        manager_id: departmentHead,
        tenant_id: tenantId
      })
    ]);
    
    console.log(`✅ Communications sent`);
    
    // === COMPLETE ===
    status = { ...status, currentStep: 'complete', status: 'completed' };
    console.log(`✅ Onboarding workflow complete for ${employeeId}`);
    
    return {
      success: true,
      employee_id: employeeId,
      workflow_id: workflowInfo().workflowId
    };
    
  } catch (error) {
    status = { ...status, status: 'failed' };
    console.error(`❌ Workflow failed at step ${currentStep}:`, error);
    throw error;
  }
}
```

### Activity Implementations

```typescript
// backend/src/workflow/activities.ts

import { Context } from '@temporalio/activity';

export async function createEmployeeRecord(input: {
  candidate_id: string;
  tenant_id: string;
  start_date: string;
}): Promise<string> {
  console.log(`Activity: Creating employee record for ${input.candidate_id}`);
  
  // This runs in activity executor (separate process)
  // Can make API calls, database writes, etc.
  
  const employeeId = `emp_${Date.now()}`;
  
  // Write to database
  // await db.employees.create({...})
  
  // Post event to event bus
  // await eventBus.publish('employee.created', {...})
  
  return employeeId;
}

export async function orderLaptop(input: {
  employee_id: string;
  tenant_id: string;
}): Promise<{ order_id: string; estimated_delivery: string }> {
  console.log(`Activity: Ordering laptop for ${input.employee_id}`);
  
  // Call external IT system API
  // const order = await itSystem.order('laptop', {...})
  
  return {
    order_id: `laptop_${Date.now()}`,
    estimated_delivery: new Date(Date.now() + 7 * 24 * 60 * 60 * 1000).toISOString()
  };
}

export async function setupEmail(input: {
  employee_id: string;
  tenant_id: string;
}): Promise<string> {
  console.log(`Activity: Setting up email for ${input.employee_id}`);
  
  // Call email provider API (Google Workspace, Office 365, etc.)
  // const email = await emailProvider.create(...)
  
  return `${input.employee_id}@omniflow.com`;
}

export async function provisionAccess(input: {
  employee_id: string;
  tenant_id: string;
}): Promise<boolean> {
  console.log(`Activity: Provisioning access for ${input.employee_id}`);
  
  // Call identity management system
  // await idm.createUser({...})
  
  return true;
}

export async function sendWelcomeEmail(input: {
  employee_id: string;
  tenant_id: string;
}): Promise<boolean> {
  console.log(`Activity: Sending welcome email to ${input.employee_id}`);
  
  // Call email service
  // await emailService.send({...})
  
  return true;
}

export async function scheduleOnboarding1on1(input: {
  employee_id: string;
  manager_id: string;
  tenant_id: string;
}): Promise<string> {
  console.log(`Activity: Scheduling 1:1 for ${input.employee_id}`);
  
  // Call calendar system
  // const event = await calendar.create({...})
  
  return `meeting_${Date.now()}`;
}
```

### Workflow Client (Trigger & Manage)

```typescript
// backend/src/workflow/workflow-client.ts

import { Client, Connection } from '@temporalio/client';

export class WorkflowClient {
  private client: Client;
  
  async initialize() {
    const connection = await Connection.connect({ address: 'localhost:7233' });
    this.client = new Client({ connection });
  }
  
  async triggerCandidateOnboarding(candidateData: {
    candidate_id: string;
    tenant_id: string;
    salary: number;
    department_head: string;
  }): Promise<string> {
    const workflowId = `onboarding_${candidateData.candidate_id}_${Date.now()}`;
    
    const handle = await this.client.workflow.start(
      'candidateOnboardingWorkflow',
      {
        args: [candidateData],
        taskQueue: 'default',
        workflowId,
        workflowRunTimeout: '30 days'
      }
    );
    
    console.log(`Workflow started: ${workflowId}`);
    return workflowId;
  }
  
  async getWorkflowStatus(workflowId: string): Promise<any> {
    const handle = this.client.workflow.getHandle(workflowId);
    
    // Query the workflow for current status
    const status = await handle.query('status');
    return status;
  }
  
  async approveWorkflow(workflowId: string): Promise<void> {
    const handle = this.client.workflow.getHandle(workflowId);
    
    // Send approval signal
    await handle.signal('approval', [true]);
    console.log(`Approval sent to workflow ${workflowId}`);
  }
  
  async rejectWorkflow(workflowId: string): Promise<void> {
    const handle = this.client.workflow.getHandle(workflowId);
    
    // Send rejection signal
    await handle.signal('approval', [false]);
    console.log(`Rejection sent to workflow ${workflowId}`);
  }
  
  async cancelWorkflow(workflowId: string): Promise<void> {
    const handle = this.client.workflow.getHandle(workflowId);
    
    // Send cancel signal
    await handle.signal('cancel', []);
    console.log(`Cancellation sent to workflow ${workflowId}`);
  }
  
  async getWorkflowHistory(workflowId: string): Promise<any[]> {
    const handle = this.client.workflow.getHandle(workflowId);
    const execution = await handle.describe();
    return execution.history;
  }
}
```

### API Endpoints

```typescript
// backend/src/routes/workflows.ts

import express from 'express';
import { WorkflowClient } from '../workflow/workflow-client';
import { rbacMiddleware } from '../auth/rbac';

const router = express.Router();
const workflowClient = new WorkflowClient();

// Trigger workflow
router.post(
  '/workflows/:type/trigger',
  rbacMiddleware('workflow:triggers:execute'),
  async (req, res) => {
    const { type } = req.params;
    const { input } = req.body;
    
    try {
      const workflowId = await workflowClient.triggerCandidateOnboarding({
        candidate_id: input.candidate_id,
        tenant_id: req.user.tenant_id,
        salary: input.salary,
        department_head: input.department_head
      });
      
      res.json({ workflow_id: workflowId, status: 'started' });
    } catch (error) {
      res.status(500).json({ error: error.message });
    }
  }
);

// Get workflow status
router.get(
  '/workflows/:workflowId/status',
  async (req, res) => {
    try {
      const status = await workflowClient.getWorkflowStatus(req.params.workflowId);
      res.json(status);
    } catch (error) {
      res.status(500).json({ error: error.message });
    }
  }
);

// Get workflow history
router.get(
  '/workflows/:workflowId/history',
  async (req, res) => {
    try {
      const history = await workflowClient.getWorkflowHistory(req.params.workflowId);
      res.json({ events: history });
    } catch (error) {
      res.status(500).json({ error: error.message });
    }
  }
);

// Send approval
router.post(
  '/workflows/:workflowId/approve',
  rbacMiddleware('workflow:approve'),
  async (req, res) => {
    try {
      await workflowClient.approveWorkflow(req.params.workflowId);
      res.json({ status: 'approved' });
    } catch (error) {
      res.status(500).json({ error: error.message });
    }
  }
);

// Send rejection
router.post(
  '/workflows/:workflowId/reject',
  rbacMiddleware('workflow:approve'),
  async (req, res) => {
    try {
      await workflowClient.rejectWorkflow(req.params.workflowId);
      res.json({ status: 'rejected' });
    } catch (error) {
      res.status(500).json({ error: error.message });
    }
  }
);

export default router;
```

## Workflow Types

### Event-Triggered Workflows

```typescript
// Trigger: Integration event (e.g., payment cleared)
Event('payment.cleared', { payment_id, amount })
  └─ Workflow: Post-Payment Processing
      ├─ Update GL
      ├─ Send receipt
      └─ Trigger revenue recognition
```

### Scheduled Workflows

```typescript
// Cron: 0 9 * * 1 (Every Monday 9 AM)
Cron: Weekly Report Generation
  ├─ Aggregate data from all modules
  ├─ Generate executive summary
  ├─ Send to stakeholders
  └─ Archive report
```

### Manual Workflows

```typescript
// User-triggered: "Run Workflow" button
Manual: Employee Performance Review Cycle
  ├─ Select employees
  ├─ Define review period
  ├─ Notify managers
  ├─ Collect feedback
  ├─ Schedule calibration meetings
  └─ Publish ratings
```

## Workflow DSL (Optional Future Enhancement)

For non-technical users, workflows could be defined via visual editor:

```yaml
# YAML Workflow Definition
name: "Candidate Onboarding"
trigger:
  type: event
  event: candidate.hired
  
steps:
  - id: create_employee
    action: hr.create_employee
    input: "{{ trigger.candidate_id }}"
    on_error:
      retry: 3
      backoff: exponential
    
  - id: parallel_setup
    type: parallel
    steps:
      - action: it.order_laptop
        input: "{{ create_employee.employee_id }}"
      - action: it.setup_email
        input: "{{ create_employee.employee_id }}"
      - action: it.provision_access
        input: "{{ create_employee.employee_id }}"
    
  - id: salary_check
    type: conditional
    condition: "{{ trigger.salary > 100000 }}"
    then:
      - action: finance.setup_bonus
        input: "{{ create_employee.employee_id }}"
    
  - id: approval_gate
    type: human_approval
    assignee: "{{ trigger.department_head }}"
    timeout: "24h"
    on_timeout: escalate
    
  - id: send_comms
    type: parallel
    steps:
      - action: email.send_welcome
      - action: calendar.schedule_1on1
```

---

This completes the Workflow Engine design with Temporal. The system supports durable, resumable, auditable business process automation.
