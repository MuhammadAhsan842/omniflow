"""LangGraph AI Agent framework."""

from typing import Dict, Any, List
from dataclasses import dataclass, field
from enum import Enum
import json


class AgentAutonomy(str, Enum):
    """Agent autonomy level."""
    MANUAL = "manual"  # Requires human approval for all actions
    SUPERVISED = "supervised"  # Requires approval for high-value actions
    AUTONOMOUS = "autonomous"  # Can execute all actions within thresholds


class AgentDecision(Enum):
    """Agent decision types."""
    CONTINUE = "continue"
    APPROVE = "approve"
    REJECT = "reject"
    ESCALATE = "escalate"


@dataclass
class AgentState:
    """Base state for all agents."""
    
    task_id: str
    task_type: str
    tenant_id: str
    user_id: str
    input_data: Dict[str, Any] = field(default_factory=dict)
    reasoning_chain: List[str] = field(default_factory=list)
    decision: AgentDecision = AgentDecision.CONTINUE
    confidence_score: float = 0.0
    requires_approval: bool = False
    error_message: str = None
    metadata: Dict[str, Any] = field(default_factory=dict)


class TalentAgentState(AgentState):
    """TalentAgent specific state."""
    
    candidate_data: Dict[str, Any] = field(default_factory=dict)
    screening_score: float = 0.0
    recommendation: str = None


class FinanceAgentState(AgentState):
    """FinanceAgent specific state."""
    
    invoice_data: Dict[str, Any] = field(default_factory=dict)
    risk_score: float = 0.0
    payment_recommendation: str = None


class SalesAgentState(AgentState):
    """SalesAgent specific state."""
    
    opportunity_data: Dict[str, Any] = field(default_factory=dict)
    deal_probability: float = 0.0
    next_action: str = None


class MarketingAgentState(AgentState):
    """MarketingAgent specific state."""
    
    campaign_data: Dict[str, Any] = field(default_factory=dict)
    roi_prediction: float = 0.0
    launch_recommendation: bool = False


class BaseAgent:
    """Base agent class with common functionality."""
    
    def __init__(self, name: str, autonomy: AgentAutonomy = AgentAutonomy.SUPERVISED):
        self.name = name
        self.autonomy = autonomy
        self.approval_threshold = 0.7  # Decisions with confidence > 70% auto-approve if supervised
    
    async def reason(self, state: AgentState) -> AgentState:
        """Reasoning step for decision making."""
        raise NotImplementedError
    
    async def decide(self, state: AgentState) -> AgentState:
        """Decision making step."""
        if self.autonomy == AgentAutonomy.MANUAL:
            state.requires_approval = True
            state.decision = AgentDecision.ESCALATE
        elif self.autonomy == AgentAutonomy.SUPERVISED:
            if state.confidence_score >= self.approval_threshold:
                state.decision = AgentDecision.APPROVE
            else:
                state.requires_approval = True
                state.decision = AgentDecision.ESCALATE
        else:  # AUTONOMOUS
            state.decision = AgentDecision.APPROVE
        
        return state
    
    async def execute(self, state: AgentState) -> AgentState:
        """Execute agent logic."""
        # Add reasoning step to chain
        state.reasoning_chain.append(f"{self.name} analyzing: {state.task_type}")
        
        # Perform reasoning
        state = await self.reason(state)
        
        # Make decision
        state = await self.decide(state)
        
        return state


class TalentAgent(BaseAgent):
    """AI agent for talent management and screening."""
    
    def __init__(self, autonomy: AgentAutonomy = AgentAutonomy.SUPERVISED):
        super().__init__("TalentAgent", autonomy)
    
    async def reason(self, state: TalentAgentState) -> TalentAgentState:
        """Screen candidates based on skills and experience."""
        candidate = state.candidate_data
        job_requirements = state.input_data.get("job_requirements", [])
        
        # Simple scoring: 0-1 based on skill matches
        matched_skills = len([s for s in candidate.get("skills", []) if s in job_requirements])
        total_required = len(job_requirements)
        
        skill_match = matched_skills / total_required if total_required > 0 else 0
        experience_score = min(candidate.get("experience_years", 0) / 5, 1.0)  # Cap at 5 years
        
        state.screening_score = (skill_match * 0.6) + (experience_score * 0.4)
        state.confidence_score = skill_match  # Use skill match as confidence
        
        if state.screening_score >= 0.7:
            state.recommendation = "RECOMMEND"
        elif state.screening_score >= 0.5:
            state.recommendation = "MAYBE"
        else:
            state.recommendation = "REJECT"
        
        state.reasoning_chain.append(f"Skill match: {skill_match:.1%}, Experience score: {experience_score:.1%}")
        state.reasoning_chain.append(f"Final recommendation: {state.recommendation}")
        
        return state


class FinanceAgent(BaseAgent):
    """AI agent for invoice and payment processing."""
    
    def __init__(self, autonomy: AgentAutonomy = AgentAutonomy.SUPERVISED):
        super().__init__("FinanceAgent", autonomy)
    
    async def reason(self, state: FinanceAgentState) -> FinanceAgentState:
        """Analyze invoice for payment risk."""
        invoice = state.invoice_data
        
        # Risk factors
        risk_factors = []
        risk_score = 0.0
        
        # Check for overdue invoices
        if invoice.get("status") == "overdue":
            risk_score += 0.3
            risk_factors.append("Invoice is overdue")
        
        # Check invoice amount against historical average
        amount = invoice.get("amount", 0)
        avg_amount = state.input_data.get("avg_invoice_amount", amount)
        if amount > avg_amount * 1.5:
            risk_score += 0.2
            risk_factors.append("Unusual amount for this customer")
        
        # Check client history
        payment_history = state.input_data.get("payment_history", [])
        if payment_history:
            on_time_payments = sum(1 for p in payment_history if p.get("on_time"))
            on_time_rate = on_time_payments / len(payment_history)
            if on_time_rate < 0.8:
                risk_score += 0.2
                risk_factors.append("Client has poor payment history")
        
        state.risk_score = min(risk_score, 1.0)
        state.confidence_score = 0.9  # High confidence in financial analysis
        
        if risk_score < 0.3:
            state.payment_recommendation = "APPROVE"
        elif risk_score < 0.6:
            state.payment_recommendation = "REVIEW"
        else:
            state.payment_recommendation = "HOLD"
        
        state.reasoning_chain.append(f"Risk factors: {', '.join(risk_factors) or 'None'}")
        state.reasoning_chain.append(f"Risk score: {state.risk_score:.1%}")
        state.reasoning_chain.append(f"Recommendation: {state.payment_recommendation}")
        
        return state


class MarketingAgent(BaseAgent):
    """AI agent for marketing campaigns and optimization."""
    
    def __init__(self, autonomy: AgentAutonomy = AgentAutonomy.AUTONOMOUS):
        super().__init__("MarketingAgent", autonomy)
    
    async def reason(self, state: MarketingAgentState) -> MarketingAgentState:
        """Predict campaign ROI and recommend launch."""
        campaign = state.campaign_data
        
        # ROI prediction factors
        budget = campaign.get("budget", 1000)
        target_audience_size = state.input_data.get("target_audience_size", 10000)
        estimated_ctr = state.input_data.get("estimated_ctr", 0.02)
        estimated_conversion_rate = state.input_data.get("estimated_conversion_rate", 0.05)
        avg_order_value = state.input_data.get("avg_order_value", 100)
        
        # Calculate projected revenue
        impressions = target_audience_size
        clicks = impressions * estimated_ctr
        conversions = clicks * estimated_conversion_rate
        projected_revenue = conversions * avg_order_value
        
        state.roi_prediction = (projected_revenue - budget) / budget if budget > 0 else 0
        state.confidence_score = 0.75  # Moderate confidence in ROI prediction
        
        if state.roi_prediction > 3.0:  # 300% ROI
            state.launch_recommendation = True
        elif state.roi_prediction > 1.0:  # 100% ROI
            state.launch_recommendation = True
        else:
            state.launch_recommendation = False
        
        state.reasoning_chain.append(f"Projected conversions: {conversions:.0f}")
        state.reasoning_chain.append(f"Projected revenue: ${projected_revenue:.2f}")
        state.reasoning_chain.append(f"ROI prediction: {state.roi_prediction:.1%}")
        state.reasoning_chain.append(f"Launch recommendation: {'YES' if state.launch_recommendation else 'NO'}")
        
        return state


# Agent registry
AGENT_REGISTRY = {
    "talent": TalentAgent,
    "finance": FinanceAgent,
    "marketing": MarketingAgent,
}


async def get_agent(agent_type: str, autonomy: AgentAutonomy = AgentAutonomy.SUPERVISED) -> BaseAgent:
    """Get agent instance."""
    agent_class = AGENT_REGISTRY.get(agent_type)
    if not agent_class:
        raise ValueError(f"Unknown agent type: {agent_type}")
    
    return agent_class(autonomy)
