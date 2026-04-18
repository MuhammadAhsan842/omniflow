"""Configuration & Settings"""

from pydantic_settings import BaseSettings, SettingsConfigDict
from typing import List


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        case_sensitive=True,
        extra="ignore",
    )
    """Application settings"""
    
    # App
    APP_NAME: str = "OmniFlow"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = False
    
    # API
    API_PREFIX: str = "/api/v1"
    ALLOWED_HOSTS: List[str] = ["localhost", "127.0.0.1"]
    CORS_ORIGINS: List[str] = [
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "http://localhost:8000",
        "http://127.0.0.1:8000",
    ]
    
    # Database
    DATABASE_URL: str = "postgresql+asyncpg://omniflow:omniflow@localhost:5432/omniflow"
    DATABASE_ECHO: bool = False
    
    # Redis
    REDIS_URL: str = "redis://localhost:6379"
    
    # Kafka
    KAFKA_BROKERS: str = "localhost:9092"
    KAFKA_TOPIC_PREFIX: str = "omniflow"
    
    # JWT
    JWT_SECRET_KEY: str = "your-secret-key-change-in-production"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 15
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7
    
    # SAML
    SAML_ENABLED: bool = False
    SAML_METADATA_URL: str = ""
    
    # MFA
    MFA_ISSUER: str = "OmniFlow"
    MFA_ENABLED: bool = True
    
    # Temporal
    TEMPORAL_HOST: str = "localhost"
    TEMPORAL_PORT: int = 7233
    
    # LLM — agent stack (src/agents/llm_gateway.py, embeddings.py)
    # LLM_MODE: auto | openai | openai_compatible | groq | anthropic | ollama | offline
    # auto: OpenAI key → openai; else Groq key → groq; else Anthropic key → anthropic; else Ollama
    LLM_MODE: str = "auto"
    OPENAI_API_KEY: str = ""
    OPENAI_BASE_URL: str = "https://api.openai.com/v1"
    # Primary chat model (gpt-5.* uses max_completion_tokens on Chat Completions, not max_tokens)
    OPENAI_CHAT_MODEL: str = "gpt-5.4-nano"
    # Used when primary fails (HTTP/parse/validation) before optional Ollama structured fallback
    OPENAI_CHAT_FALLBACK_MODEL: str = "gpt-4o-mini"
    OPENAI_CHAT_MAX_TOKENS: int = 4096
    # Groq (OpenAI-compatible HTTP; set GROQ_API_KEY and LLM_MODE=groq or rely on auto)
    GROQ_API_KEY: str = ""
    GROQ_BASE_URL: str = "https://api.groq.com/openai/v1"
    GROQ_CHAT_MODEL: str = "llama-3.3-70b-versatile"
    # Anthropic Messages API (native; not OpenAI-compatible)
    ANTHROPIC_API_KEY: str = ""
    ANTHROPIC_BASE_URL: str = "https://api.anthropic.com/v1"
    ANTHROPIC_CHAT_MODEL: str = "claude-sonnet-4-20250514"
    ANTHROPIC_MAX_TOKENS: int = 4096
    OPENAI_EMBEDDING_ENABLED: bool = False
    OPENAI_EMBEDDING_MODEL: str = "text-embedding-3-small"
    OLLAMA_FALLBACK_ENABLED: bool = True
    OLLAMA_BASE_URL: str = "http://127.0.0.1:11434"
    OLLAMA_MODEL: str = "qwen3.5:0.8b"
    OLLAMA_EMBEDDING_MODEL: str = "qwen3-embedding:0.6b"
    OLLAMA_TIMEOUT_SECONDS: int = 600

    # Agents API — set AGENTS_AUTH_DISABLED=false in production to enforce JWT + RBAC
    AGENTS_AUTH_DISABLED: bool = True
    AGENTS_DEV_USER_ID: str = "dev-user"
    AGENTS_DEV_TENANT_ID: str = "default"
    AGENTS_RATE_LIMIT_PER_MINUTE: int = 120
    AGENTS_IDEMPOTENCY_TTL_SECONDS: int = 86400
    AGENTS_JOB_QUEUE_ENABLED: bool = False
    AGENTS_JOB_WORKER_STALE_SECONDS: int = 120
    # In-app OmniInAppNotification on run complete / HITL / failure (requires DB + user_id)
    AGENTS_SMART_NOTIFY_ENABLED: bool = True
    AGENTS_WEBHOOK_SECRET: str = ""
    AGENT_OUTCOMES_WINDOW_DAYS: int = 30
    OMNI_GRAPH_VERSION: str = "1"
    OMNI_TOOL_SCHEMA_VERSION: str = "1"
    # Goal → LLM PlanDAG → parallel waves (asyncio.gather per level) → replan on failure (see planner_engine.py)
    OMNI_PLAN_MAX_PASSES: int = 2
    # When True, `interrupt` tool steps pause the DAG until POST .../interrupts/{id}/resolve
    OMNI_HITL_PAUSE_ENABLED: bool = True
    # Autonomous agent policy (see agent_guardrails.py)
    AGENT_AUTO_APPROVE_MAX_USD: float = 10_000.0
    AGENT_HIGH_RISK_SCORE: float = 0.72
    # Distributed wait_event: Redis LPUSH/BRPOP across workers; falls back to in-memory if Redis fails
    OMNI_WAIT_EVENT_REDIS: bool = True
    # Dev-only: on API startup, if wait-event Redis ping fails, run ``docker compose up -d`` once.
    # Requires OMNI_DEV_STACK_COMPOSE_FILE, docker on PATH, and DEBUG=true unless IGNORE_DEBUG is set.
    OMNI_DEV_STACK_AUTO_START: bool = False
    OMNI_DEV_STACK_AUTO_START_IGNORE_DEBUG: bool = False
    # Path to repo-root docker-compose.dev.yml (absolute recommended when cwd varies)
    OMNI_DEV_STACK_COMPOSE_FILE: str = ""
    DDG_WEB_SEARCH_ENABLED: bool = False
    DDG_MAX_QUERIES_PER_AGENT: int = 3
    DDG_MAX_RESULTS_PER_QUERY: int = 5
    DDG_WEB_SYNTHESIS_SECOND_PASS: bool = False
    DDG_APPEND_RAW_SNIPPETS_AFTER_SYNTHESIS: bool = False
    DDG_WEB_SYNTHESIS_MAX_SNIPPET_CHARS: int = 4000
    ACP_REDIS_ENABLED: bool = False
    ACP_STREAM_PREFIX: str = "omniflow:acp"
    ACP_USE_PROTOBUF_PAYLOAD: bool = False
    ACP_CONSUMER_GROUP: str = "omniflow-workers"
    
    # Integrations
    BAMBOOHR_API_KEY: str = ""
    # BambooHR API subdomain (company slug), e.g. "acme" for acme.bamboohr.com
    BAMBOOHR_SUBDOMAIN: str = ""
    QUICKBOOKS_CLIENT_ID: str = ""
    QUICKBOOKS_CLIENT_SECRET: str = ""
    SALESFORCE_CLIENT_ID: str = ""
    SALESFORCE_CLIENT_SECRET: str = ""
    # CRM adapter (`SalesforceCRM`): instance URL + bearer (from connected app / OAuth)
    SALESFORCE_INSTANCE_URL: str = ""
    SALESFORCE_ACCESS_TOKEN: str = ""
    # Generic REST CRM adapter (provider `rest`)
    CRM_REST_BASE_URL: str = ""
    CRM_REST_TOKEN: str = ""
    CRM_REST_AUTH_HEADER: str = "Bearer"
    # CRM gateway resilience (applies to all adapters via crm/gateway.py)
    CRM_GATEWAY_RETRIES: int = 1
    CRM_GATEWAY_RETRY_BACKOFF_MS: int = 200
    STRIPE_API_KEY: str = ""
    SLACK_BOT_TOKEN: str = ""
    # Slack slash commands / Events: verify with signing secret (see integrations/bridge_routes.py)
    SLACK_SIGNING_SECRET: str = ""
    SLACK_DEFAULT_TENANT_ID: str = "default"
    # Teams / Power Automate / internal tools: Bearer token for POST .../integrations/teams/approval
    INTEGRATIONS_BRIDGE_TOKEN: str = ""
    # NL→structured query row cap
    NL_SQL_MAX_ROWS: int = 500
    # Background report schedule worker (croniter + omni_report_schedules)
    OMNI_SCHEDULE_WORKER_ENABLED: bool = True
    OMNI_SCHEDULE_TICK_SECONDS: int = 120
    # Integration sync job worker (OmniSyncJob queue)
    OMNI_SYNC_WORKER_ENABLED: bool = True
    OMNI_SYNC_TICK_SECONDS: int = 45
    # LangGraph demo endpoint (POST /api/v1/agents/langgraph/run-demo)
    LANGGRAPH_RUNTIME_ENABLED: bool = True
    # Google / Microsoft OAuth for Sheets & Excel push (see analytics/oauth_routes.py)
    GOOGLE_OAUTH_CLIENT_ID: str = ""
    GOOGLE_OAUTH_CLIENT_SECRET: str = ""
    GOOGLE_OAUTH_REDIRECT_URI: str = "http://localhost:8000/api/v1/analytics/oauth/google/callback"
    MICROSOFT_OAUTH_CLIENT_ID: str = ""
    MICROSOFT_OAUTH_CLIENT_SECRET: str = ""
    MICROSOFT_OAUTH_REDIRECT_URI: str = "http://localhost:8000/api/v1/analytics/oauth/microsoft/callback"
    OAUTH_SUCCESS_REDIRECT_FRONTEND: str = "http://localhost:3000/settings"
    GOOGLE_ADS_DEVELOPER_TOKEN: str = ""
    MAILCHIMP_API_KEY: str = ""
    DOCUSIGN_CLIENT_ID: str = ""

    # Twenty CRM (self-hosted Core REST)
    TWENTY_SERVER_URL: str = ""
    TWENTY_API_KEY: str = ""
    TWENTY_API_KEY_JANE: str = ""
    TWENTY_REST_PREFIX: str = "/rest"

    # Mailpit (SMTP + HTTP API for scenario tests)
    MAILPIT_SMTP_HOST: str = "localhost"
    MAILPIT_SMTP_PORT: int = 1025
    MAILPIT_HTTP_BASE: str = "http://localhost:8025"
    MAILPIT_FROM_ADDRESS: str = "omniflow@techventures.test"

    # @mention outbound (after in-app OmniInAppNotification): SMTP + optional Twilio / push webhook
    MENTION_EMAIL_ENABLED: bool = True
    SMTP_HOST: str = ""
    SMTP_PORT: int = 587
    SMTP_FROM: str = ""
    SMTP_USER: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_USE_TLS: bool = True
    TWILIO_ACCOUNT_SID: str = ""
    TWILIO_AUTH_TOKEN: str = ""
    TWILIO_FROM_NUMBER: str = ""

    # DataOps pandas subprocess sandbox (POST /api/v1/agents/dataops/pandas-sandbox)
    DATAOPS_PANDAS_TIMEOUT_SEC: float = 12.0

    # TechVentures lifecycle demo (Twenty + Mailpit)
    TECHVENTURES_SIMULATE_JANE_DENIAL: bool = True
    TECHVENTURES_AUDIT_TIMESTAMPS: str = "13:30,13:31,13:42"
    MARK_STEVENS_EMAIL: str = "mark.stevens@techventures.test"
    SARAH_COOPER_EMAIL: str = "sarah.cooper@techventures.test"
    TECHVENTURES_APPROVAL_THRESHOLD_USD: float = 10_000.0
    TECHVENTURES_DEAL_AMOUNT_USD: float = 250_000.0
    TECHVENTURES_OPPORTUNITY_ID: str = ""

    # Ridgeline Construction scenario (Twenty + Mailpit) — see integrations/ridgeline_construction_scenario.py
    RIDGELINE_SIMULATE_FIELD_DENIAL: bool = True
    RIDGELINE_AUDIT_TIMESTAMPS: str = "07:45,07:46,07:52"
    RIDGELINE_CO_THRESHOLD_USD: float = 50_000.0
    RIDGELINE_CO_AMOUNT_USD: float = 180_000.0
    RIDGELINE_PROJECT_EXEC_EMAIL: str = "nina.patel@ridgeline.build"
    RIDGELINE_AP_EMAIL: str = "ap.clerk@ridgeline.build"
    RIDGELINE_TWENTY_COMPANY_ID: str = ""

settings = Settings()
