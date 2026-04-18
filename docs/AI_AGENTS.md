# OmniFlow AI Agents with LangGraph

## LangGraph Architecture for OmniFlow

LangGraph is a framework for building stateful, multi-actor applications with LLMs. In OmniFlow, each agent (TalentAgent, FinanceAgent, etc.) is implemented as a LangGraph graph with:

- **State Management**: Persistent, serializable execution state
- **Tool Integration**: Access to module APIs and external integrations
- **Reasoning Transparency**: Complete audit trail of decisions
- **Guardrails**: Enforcement of autonomy levels and approval thresholds
- **Conditional Routing**: Dynamic decision paths based on context

## Project Structure

```
backend/src/agents/
├── base/
│   ├── agent-state.ts        # Shared state interface
│   ├── agent-executor.ts     # LangGraph executor wrapper
│   ├── guardrails.ts         # Autonomy & threshold checks
│   └── explainability.ts     # Reasoning chain builder
├── tools/
│   ├── module-tools.ts       # Module API wrappers
│   ├── integration-tools.ts  # Third-party integrations
│   └── tool-registry.ts      # Tool discovery & validation
├── talent/
│   ├── talent-agent.py       # LangGraph definition
│   ├── talent-tools.ts       # Talent-specific tools
│   └── talent-prompts.ts     # System prompts
├── finance/
│   ├── finance-agent.py
│   ├── finance-tools.ts
│   └── finance-prompts.ts
├── growth/
│   ├── growth-agent.py
│   ├── growth-tools.ts
│   └── growth-prompts.ts
├── market/
│   ├── market-agent.py
│   ├── market-tools.ts
│   └── market-prompts.ts
└── insight/
    ├── insight-agent.py
    ├── insight-tools.ts
    └── insight-prompts.ts
```

## Core Concepts

### 1. Agent State

The shared execution state for all operations:

```typescript
// backend/src/agents/base/agent-state.ts

interface AgentState {
  // Execution context
  execution_id: string;           // UUID for tracing
  tenant_id: string;              // Multi-tenant isolation
  user_id: string;                // Who triggered this
  agent_id: string;               // Which agent (talent, finance, etc.)
  
  // Input
  action: string;                 // What to do (e.g., "screen_candidate")
  context: Record<string, any>;   // Action parameters
  
  // Processing
  step: 'intake' | 'reasoning' | 'approval_check' | 'execution' | 'result';
  reasoning_chain: string[];      // Reasoning steps
  decisions: Record<string, any>; // Intermediate decisions
  
  // Guardrails
  autonomy_level: 'LOW' | 'MEDIUM' | 'HIGH';
  approval_threshold: number;     // $10K default
  requires_approval: boolean;
  approval_status?: 'pending' | 'approved' | 'rejected';
  
  // Output
  result: {
    decision: string;
    confidence: number;           // 0.0 to 1.0
    reasoning: string[];
    next_step?: string;
    action_taken?: boolean;
  };
  
  // Audit
  errors: string[];
  created_at: string;            // ISO timestamp
  completed_at?: string;
  
  // Rollback capability
  checkpoint?: string;            // Serialized state checkpoint
  rollback_window_hours: number;  // Default 72
}
```

### 2. LangGraph Graph Definition (Python)

Each agent is a state machine graph:

```python
# backend/src/agents/talent/talent-agent.py

from langgraph.graph import StateGraph, START, END
from langgraph.types import Annotated
from typing import TypedDict, Sequence
import anthropic

class TalentAgentState(TypedDict):
    """Talent agent state extending base AgentState"""
    execution_id: str
    tenant_id: str
    user_id: str
    agent_id: str
    action: str
    context: dict
    step: str
    reasoning_chain: Sequence[str]
    decisions: dict
    autonomy_level: str
    approval_threshold: float
    requires_approval: bool
    approval_status: str
    result: dict
    errors: list
    created_at: str
    completed_at: str
    checkpoint: str
    rollback_window_hours: int

# Initialize LLM client
llm_client = anthropic.Anthropic()

# === NODE FUNCTIONS ===

def intake_node(state: TalentAgentState) -> TalentAgentState:
    """
    INTAKE NODE: Validate and parse user action
    
    Responsibilities:
    - Validate action format and required parameters
    - Check user permissions for this action
    - Normalize inputs
    - Return early if validation fails
    """
    print(f"🔍 INTAKE: Processing action '{state['action']}' for tenant {state['tenant_id']}")
    
    # Validate action
    valid_actions = [
        'screen_candidate',
        'schedule_interview',
        'create_offer',
        'update_onboarding',
        'schedule_review'
    ]
    
    if state['action'] not in valid_actions:
        state['errors'].append(f"Invalid action: {state['action']}")
        state['step'] = 'result'
        return state
    
    # Validate required context fields
    required_fields = {
        'screen_candidate': ['candidate_id', 'position_id'],
        'schedule_interview': ['candidate_id', 'interview_type'],
        'create_offer': ['candidate_id', 'offer_terms'],
        'update_onboarding': ['employee_id', 'onboarding_checklist'],
        'schedule_review': ['employee_id', 'review_type']
    }
    
    missing = [f for f in required_fields.get(state['action'], []) 
               if f not in state['context']]
    if missing:
        state['errors'].append(f"Missing fields: {missing}")
        state['step'] = 'result'
        return state
    
    print(f"✅ INTAKE: Validation passed")
    state['step'] = 'reasoning'
    return state

def reasoning_node(state: TalentAgentState) -> TalentAgentState:
    """
    REASONING NODE: Use Claude to analyze the situation
    
    Responsibilities:
    - Call Claude API for analysis
    - Generate reasoning chain explaining the decision
    - Check guardrails to determine if approval needed
    - Return structured decision
    """
    print(f"🧠 REASONING: Analyzing {state['action']}")
    
    # Build context for Claude
    system_prompt = f"""
You are TalentAgent, an AI assistant for HR operations in OmniFlow.
Your role is to analyze talent-related tasks and provide recommendations.

Current State:
- Tenant: {state['tenant_id']}
- User: {state['user_id']}
- Action: {state['action']}
- Autonomy Level: {state['autonomy_level']}

Respond in JSON format with:
{{
  "analysis": "Your detailed analysis",
  "reasoning_steps": ["step 1", "step 2", ...],
  "recommendation": "PROCEED / ESCALATE / REJECT",
  "confidence": 0.95,
  "requires_human_approval": true/false,
  "reason_for_escalation": "If applicable"
}}
"""
    
    user_message = f"""
Action: {state['action']}
Context: {state['context']}

Analyze this action and determine if it requires human approval based on the autonomy level.
"""
    
    response = llm_client.messages.create(
        model="claude-3-5-sonnet-20241022",
        max_tokens=1000,
        system=system_prompt,
        messages=[{"role": "user", "content": user_message}]
    )
    
    # Parse Claude response
    response_text = response.content[0].text
    try:
        import json
        decision = json.loads(response_text)
    except json.JSONDecodeError:
        # Fallback if Claude doesn't return JSON
        decision = {
            "analysis": response_text,
            "reasoning_steps": ["Claude analysis completed"],
            "recommendation": "ESCALATE",
            "confidence": 0.5,
            "requires_human_approval": True
        }
    
    # Update state with reasoning
    state['reasoning_chain'].append(decision['analysis'])
    state['reasoning_chain'].extend(decision['reasoning_steps'])
    state['decisions']['recommendation'] = decision['recommendation']
    state['decisions']['confidence'] = decision['confidence']
    
    # Determine if approval needed
    autonomy_rules = {
        'LOW': True,      # Always require approval
        'MEDIUM': decision['requires_human_approval'],  # Use Claude's judgment
        'HIGH': False     # Never require approval (unless threshold)
    }
    
    state['requires_approval'] = autonomy_rules.get(state['autonomy_level'], True)
    
    print(f"✅ REASONING: Confidence {decision['confidence']}, Approval required: {state['requires_approval']}")
    state['step'] = 'approval_check'
    return state

def approval_check_node(state: TalentAgentState) -> TalentAgentState:
    """
    APPROVAL CHECK NODE: Route to approval or execution
    
    Responsibilities:
    - Check if action requires human approval
    - Validate approval status if already approved
    - Set next step
    """
    print(f"🚦 APPROVAL_CHECK: Requires approval: {state['requires_approval']}")
    
    if state['requires_approval'] and state['approval_status'] != 'approved':
        print(f"⏸️  PAUSING: Waiting for human approval")
        state['step'] = 'approval'
        state['approval_status'] = 'pending'
        return state
    
    if state['approval_status'] == 'rejected':
        print(f"❌ REJECTED: User rejected this action")
        state['errors'].append("Action rejected by approver")
        state['step'] = 'result'
        return state
    
    print(f"✅ PROCEEDING: Approved to execute")
    state['step'] = 'execution'
    return state

def execution_node(state: TalentAgentState) -> TalentAgentState:
    """
    EXECUTION NODE: Perform the actual action
    
    Responsibilities:
    - Call appropriate tools/APIs to execute action
    - Update relevant systems (HR system, workflow engine, etc.)
    - Capture results for audit trail
    """
    print(f"⚡ EXECUTION: Executing {state['action']}")
    
    action = state['action']
    context = state['context']
    
    try:
        if action == 'screen_candidate':
            # Call talent tools
            result = screen_candidate_tool(
                candidate_id=context['candidate_id'],
                position_id=context['position_id'],
                tenant_id=state['tenant_id']
            )
            
        elif action == 'schedule_interview':
            result = schedule_interview_tool(
                candidate_id=context['candidate_id'],
                interview_type=context['interview_type'],
                tenant_id=state['tenant_id']
            )
            
        elif action == 'create_offer':
            result = create_offer_tool(
                candidate_id=context['candidate_id'],
                offer_terms=context['offer_terms'],
                tenant_id=state['tenant_id']
            )
            
        elif action == 'update_onboarding':
            result = update_onboarding_tool(
                employee_id=context['employee_id'],
                checklist=context['onboarding_checklist'],
                tenant_id=state['tenant_id']
            )
            
        elif action == 'schedule_review':
            result = schedule_review_tool(
                employee_id=context['employee_id'],
                review_type=context['review_type'],
                tenant_id=state['tenant_id']
            )
        
        state['decisions']['execution_result'] = result
        state['result']['action_taken'] = True
        print(f"✅ EXECUTION: Success")
        
    except Exception as e:
        state['errors'].append(f"Execution error: {str(e)}")
        state['result']['action_taken'] = False
        print(f"❌ EXECUTION: Failed - {str(e)}")
    
    state['step'] = 'result'
    return state

def result_node(state: TalentAgentState) -> TalentAgentState:
    """
    RESULT NODE: Format and return outcome
    
    Responsibilities:
    - Consolidate decision and execution results
    - Build explainability chain for audit
    - Log to audit trail
    - Return final result
    """
    print(f"📊 RESULT: Formatting output")
    
    state['result'] = {
        'decision': state['decisions'].get('recommendation', 'UNKNOWN'),
        'confidence': state['decisions'].get('confidence', 0.0),
        'reasoning': state['reasoning_chain'],
        'next_step': state['decisions'].get('next_action', 'None specified'),
        'action_taken': state['decisions'].get('execution_result', {}).get('success', False),
        'errors': state['errors']
    }
    
    state['completed_at'] = __import__('datetime').datetime.utcnow().isoformat()
    return state

# === TOOL FUNCTIONS ===

def screen_candidate_tool(candidate_id: str, position_id: str, tenant_id: str):
    """Wrapper for candidate screening logic"""
    return {
        'success': True,
        'message': f'Candidate {candidate_id} screened for position {position_id}',
        'next_step': 'technical_assessment'
    }

def schedule_interview_tool(candidate_id: str, interview_type: str, tenant_id: str):
    """Wrapper for interview scheduling"""
    return {
        'success': True,
        'message': f'Interview scheduled: {interview_type}',
        'interview_id': f'int_{candidate_id}_{interview_type}'
    }

def create_offer_tool(candidate_id: str, offer_terms: dict, tenant_id: str):
    """Wrapper for offer creation"""
    return {
        'success': True,
        'message': f'Offer created for candidate {candidate_id}',
        'offer_id': f'offer_{candidate_id}'
    }

def update_onboarding_tool(employee_id: str, checklist: dict, tenant_id: str):
    """Wrapper for onboarding updates"""
    return {
        'success': True,
        'message': f'Onboarding updated for employee {employee_id}',
        'items_completed': len(checklist)
    }

def schedule_review_tool(employee_id: str, review_type: str, tenant_id: str):
    """Wrapper for review scheduling"""
    return {
        'success': True,
        'message': f'Review scheduled: {review_type}',
        'review_id': f'review_{employee_id}_{review_type}'
    }

# === BUILD GRAPH ===

def create_talent_agent_graph():
    """Construct the LangGraph state machine"""
    
    graph = StateGraph(TalentAgentState)
    
    # Add nodes
    graph.add_node('intake', intake_node)
    graph.add_node('reasoning', reasoning_node)
    graph.add_node('approval_check', approval_check_node)
    graph.add_node('execution', execution_node)
    graph.add_node('result', result_node)
    
    # Define edges
    graph.add_edge(START, 'intake')
    graph.add_edge('intake', 'reasoning')
    graph.add_edge('reasoning', 'approval_check')
    graph.add_edge('approval_check', 'execution')  # Conditional in real implementation
    graph.add_edge('approval_check', 'result')     # Or to result if rejected
    graph.add_edge('execution', 'result')
    graph.add_edge('result', END)
    
    return graph.compile()

# Create the compiled graph
talent_agent_graph = create_talent_agent_graph()
```

### 3. TypeScript Executor Wrapper

```typescript
// backend/src/agents/base/agent-executor.ts

import { spawn } from 'child_process';
import { promises as fs } from 'fs';
import path from 'path';

export class AgentExecutor {
  private pythonProcess: string = 'python3';
  
  async executeAgent(
    agentType: 'talent' | 'finance' | 'growth' | 'market' | 'insight',
    state: AgentState,
    approvalHandler?: (state: AgentState) => Promise<'approved' | 'rejected'>
  ): Promise<AgentState> {
    
    // Prepare Python execution
    const agentScript = path.join(
      __dirname,
      `../${agentType}/${agentType}-agent.py`
    );
    
    // Write state to temp file
    const tempStateFile = `/tmp/agent_state_${state.execution_id}.json`;
    await fs.writeFile(tempStateFile, JSON.stringify(state));
    
    return new Promise((resolve, reject) => {
      // Spawn Python process
      const process = spawn(this.pythonProcess, [agentScript, tempStateFile]);
      
      let output = '';
      let error = '';
      
      process.stdout.on('data', (data) => {
        output += data.toString();
        console.log(`[${agentType}-agent] ${data}`);
      });
      
      process.stderr.on('data', (data) => {
        error += data.toString();
        console.error(`[${agentType}-agent ERROR] ${data}`);
      });
      
      process.on('close', async (code) => {
        try {
          // Read resulting state from Python
          const resultStateJson = await fs.readFile(tempStateFile, 'utf-8');
          const resultState: AgentState = JSON.parse(resultStateJson);
          
          // Handle approval if needed
          if (resultState.approval_status === 'pending' && approvalHandler) {
            const decision = await approvalHandler(resultState);
            resultState.approval_status = decision;
            
            // Re-run execution if approved
            if (decision === 'approved') {
              // Trigger execution node
              resultState.step = 'execution';
              await fs.writeFile(tempStateFile, JSON.stringify(resultState));
              
              // Re-run Python (continuation)
              process.kill();
              resolve(await this.executeAgent(agentType, resultState, approvalHandler));
              return;
            }
          }
          
          // Cleanup
          await fs.unlink(tempStateFile).catch(() => {});
          
          resolve(resultState);
        } catch (err) {
          reject(err);
        }
      });
    });
  }
}
```

## Agent Implementations

### TalentAgent: HR & Recruitment

```
Responsibilities:
├─ Candidate screening (resume → score)
├─ Interview scheduling
├─ Offer generation & negotiation assistance
├─ Onboarding automation
└─ Performance review scheduling

Tools:
├─ resume_analyzer()      # PDF → structured data
├─ culture_fit_checker()  # LinkedIn → score
├─ calendar_integrator()  # Schedule interviews
├─ offer_generator()      # Params → offer document
└─ bamboohr_sync()        # BambooHR integration
```

### FinanceAgent: Accounting & Payments

```
Responsibilities:
├─ Invoice matching (PO → Receipt → Invoice)
├─ Payment processing & flagging
├─ Expense anomaly detection
├─ Budget variance monitoring
└─ Payroll processing

Tools:
├─ invoice_matcher()      # Match triples
├─ payment_validator()    # Fraud detection
├─ expense_analyzer()     # Outlier detection
├─ quickbooks_sync()      # Real-time sync
└─ stripe_processor()     # Payment execution
```

### GrowthAgent: Sales Pipeline

```
Responsibilities:
├─ Lead scoring
├─ Opportunity forecasting
├─ Sales activity logging
├─ Follow-up scheduling
└─ Pipeline health alerts

Tools:
├─ lead_scorer()          # Qualification score
├─ forecast_calculator()  # Revenue prediction
├─ activity_logger()      # CRM updates
├─ salesforce_sync()      # Real-time Salesforce
└─ email_scheduler()      # Follow-ups
```

### MarketAgent: Marketing Automation

```
Responsibilities:
├─ Campaign optimization recommendations
├─ Budget reallocation suggestions
├─ A/B testing analysis
├─ Audience segmentation
└─ Performance alerting

Tools:
├─ campaign_analyzer()    # Performance metrics
├─ budget_optimizer()     # ROI calculations
├─ google_ads_sync()      # Hourly sync
├─ mailchimp_sync()       # Email campaigns
└─ segment_generator()    # Audience rules
```

### InsightAgent: Cross-Functional Analytics

```
Responsibilities:
├─ Hiring velocity ↔ Revenue correlation
├─ Cost trends vs. revenue trends
├─ Department performance benchmarking
├─ Anomaly detection across all modules
└─ Executive dashboard insights

Tools:
├─ multi_module_query()   # Cross-module aggregation
├─ correlation_analyzer() # Statistical analysis
├─ benchmark_calculator() # Industry comparison
└─ alert_generator()      # Anomalies
```

## Guardrails & Autonomy

### Autonomy Levels

```
LOW (Always require approval):
├─ Hiring decisions > $0 (salaries)
├─ Payments > $1K
├─ All HR actions on C-suite
└─ Compliance-sensitive actions

MEDIUM (Use judgment):
├─ Candidate screening (no approval)
├─ Invoice matching > $50K (manual approval)
├─ Marketing spend reallocation > 20%
└─ Workflow triggers based on context

HIGH (Autonomous):
├─ Candidate screening
├─ Email campaign optimization
├─ Invoice processing < $10K
├─ Performance alerts & notifications
└─ Routine onboarding steps
```

### Approval Threshold Model

```typescript
// Guardrail enforcement
interface ApprovalRule {
  action: string;
  threshold: number;          // Dollar amount or count
  autonomy_overrides: {
    LOW: boolean;             // LOW always requires
    MEDIUM: boolean;          // MEDIUM conditional
    HIGH: boolean;            // HIGH can override
  };
  escalation_group: string;   // Who reviews (e.g., "finance_managers")
  escalation_timeout: number; // Hours before auto-escalate
}

// Examples:
const approvalRules: ApprovalRule[] = [
  {
    action: 'hire_employee',
    threshold: 0,             // All hires need approval
    autonomy_overrides: { LOW: true, MEDIUM: true, HIGH: true },
    escalation_group: 'hr_directors',
    escalation_timeout: 24
  },
  {
    action: 'process_payment',
    threshold: 10000,         // Over $10K needs approval
    autonomy_overrides: { LOW: true, MEDIUM: true, HIGH: false },
    escalation_group: 'finance_managers',
    escalation_timeout: 4
  },
  {
    action: 'screen_candidate',
    threshold: 0,             // No threshold (skills-based)
    autonomy_overrides: { LOW: true, MEDIUM: false, HIGH: false },
    escalation_group: null,   // No escalation
    escalation_timeout: 0
  }
];

function checkApprovalRequired(
  action: string,
  amount: number,
  autonomyLevel: string
): boolean {
  const rule = approvalRules.find(r => r.action === action);
  if (!rule) return false; // Unknown action, don't approve auto
  
  if (amount > rule.threshold) {
    return rule.autonomy_overrides[autonomyLevel] === true;
  }
  
  return false;
}
```

## Explainability & Audit

Every agent decision produces an immutable audit record:

```json
{
  "execution_id": "exec_abc123",
  "timestamp": "2026-03-31T14:22:33Z",
  "agent": "talent-agent",
  "action": "screen_candidate",
  "user_id": "user_456",
  "tenant_id": "tenant_001",
  
  "reasoning_chain": [
    "Parsed candidate screen request for position Software Engineer",
    "Retrieved candidate profile: John Doe, 12 years experience",
    "Analyzed resume: Matches 8/10 job requirements",
    "Calculated culture fit: 8.2/10 from LinkedIn profile",
    "Technical assessment score: 7.5/10 (data structures weak)",
    "Decision threshold: 0.75 confidence minimum",
    "Overall confidence: 0.82 (PASS)",
    "Autonomy level MEDIUM allows this screening",
    "No approval required: confidence > threshold"
  ],
  
  "decision": "PROCEED_WITH_TECHNICAL_ASSESSMENT",
  "confidence": 0.82,
  "approval_required": false,
  "approved_by": null,
  "approved_at": null,
  
  "execution": {
    "status": "success",
    "actions_taken": [
      "Updated candidate status to TECHNICAL_ASSESSMENT_SCHEDULED",
      "Scheduled assessment for 2026-04-07 10:00 AM",
      "Sent notification to candidate",
      "Logged event to workflow engine"
    ]
  },
  
  "rollback_window": {
    "start": "2026-03-31T14:22:33Z",
    "end": "2026-04-03T14:22:33Z", // 72 hours
    "can_rollback": true,
    "rollback_actions": [
      "Revert candidate status",
      "Cancel assessment",
      "Notify all stakeholders"
    ]
  }
}
```

---

## Deployment

### Production Deployment

```bash
# Build Python agent containers
docker build -f Dockerfile.agents -t omniflow/agents:latest .

# Deploy with Kubernetes
kubectl apply -f agents-deployment.yaml

# Set up agent APIs
POST /api/v1/agents/talent/execute
POST /api/v1/agents/finance/execute
POST /api/v1/agents/growth/execute
POST /api/v1/agents/market/execute
POST /api/v1/agents/insight/execute
```

### Monitoring Agent Performance

```
Metrics tracked per agent:
├─ Accuracy: % of decisions that align with human approvals
├─ Latency: Time from request to decision
├─ Throughput: Decisions per hour
├─ Approval rate: % requiring human review
├─ Rollback rate: % of decisions rolled back
└─ Error rate: % of failed executions

Target SLA:
├─ Accuracy: > 95%
├─ Latency: < 5 seconds
├─ Availability: 99.8%
└─ Error rate: < 0.1%
```

---

This completes the LangGraph agent implementation strategy for OmniFlow.
