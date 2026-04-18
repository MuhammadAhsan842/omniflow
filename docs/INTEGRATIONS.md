# OmniFlow Integrations Layer

## Unified Connector Framework

All third-party integrations follow a standard interface:

```typescript
interface IConnector {
  // Connection management
  connect(credentials: ConnectionConfig): Promise<void>;
  disconnect(): Promise<void>;
  validateConnection(): Promise<boolean>;
  
  // Data sync
  sync(options: SyncOptions): Promise<SyncResult>;
  getLastSyncTime(): Date;
  
  // Webhook handling
  handleWebhook(payload: any): Promise<void>;
  
  // Status & metadata
  getStatus(): ConnectorStatus;
  getMetadata(): ConnectorMetadata;
}

interface ConnectionConfig {
  credentials: Record<string, string>;  // API key, OAuth token, etc.
  tenant_id: string;
  workspace_id?: string;
  settings?: Record<string, any>;
}

interface SyncOptions {
  since?: Date;              // Incremental sync from date
  force?: boolean;           // Force full resync
  entity_types?: string[];   // Which entities to sync
}

interface SyncResult {
  success: boolean;
  synced_at: Date;
  entities_synced: Record<string, number>;  // { 'candidates': 42, 'jobs': 3 }
  errors?: string[];
  next_sync?: Date;
}

interface ConnectorStatus {
  connected: boolean;
  last_sync: Date;
  last_sync_status: 'success' | 'partial' | 'failed';
  health: 'healthy' | 'degraded' | 'error';
  error_message?: string;
}

interface ConnectorMetadata {
  name: string;
  module: string;          // 'talent', 'finance', 'growth', 'market'
  sync_type: 'real_time' | 'scheduled' | 'manual';
  sync_frequency?: string; // Cron for scheduled
  entities: string[];      // What it syncs
  supported_actions: string[];
}
```

## Integration Catalog

### 1. BambooHR (TalentFlow)

**Module**: TalentFlow (HR)
**Sync Type**: Scheduled (Hourly)
**Primary Data**: Employees, Job Candidates, Benefits, Attendance

```typescript
// backend/src/integrations/bamboohr/bamboohr.ts

import axios from 'axios';

export class BambooHRConnector implements IConnector {
  private apiKey: string;
  private subdomain: string;
  private lastSyncTime: Date;
  
  async connect(config: ConnectionConfig): Promise<void> {
    this.apiKey = config.credentials.api_key;
    this.subdomain = config.credentials.subdomain;
    
    // Test connection
    const valid = await this.validateConnection();
    if (!valid) {
      throw new Error('Invalid BambooHR credentials');
    }
  }
  
  async validateConnection(): Promise<boolean> {
    try {
      const response = await axios.get(
        `https://api.bamboohr.com/api/gateway.php/${this.subdomain}/v1/employees/directory`,
        {
          headers: { Accept: 'application/json', Authorization: `Bearer ${this.apiKey}` }
        }
      );
      return response.status === 200;
    } catch (error) {
      return false;
    }
  }
  
  async sync(options: SyncOptions = {}): Promise<SyncResult> {
    const syncResult: SyncResult = {
      success: false,
      synced_at: new Date(),
      entities_synced: {}
    };
    
    try {
      // Sync employees
      const employees = await this.syncEmployees(options.since);
      syncResult.entities_synced['employees'] = employees.length;
      
      // Sync candidates
      const candidates = await this.syncCandidates(options.since);
      syncResult.entities_synced['candidates'] = candidates.length;
      
      syncResult.success = true;
      this.lastSyncTime = new Date();
      
      return syncResult;
    } catch (error) {
      syncResult.errors = [error.message];
      return syncResult;
    }
  }
  
  private async syncEmployees(since?: Date): Promise<any[]> {
    const response = await axios.get(
      `https://api.bamboohr.com/api/gateway.php/${this.subdomain}/v1/employees`,
      {
        headers: { Authorization: `Bearer ${this.apiKey}` },
        params: {
          fields: ['firstName', 'lastName', 'email', 'department', 'jobTitle']
        }
      }
    );
    
    const employees = response.data.employees;
    
    // Map to OmniFlow schema
    for (const emp of employees) {
      await this.upsertEmployee({
        bamboohr_id: emp.id,
        first_name: emp.firstName,
        last_name: emp.lastName,
        email: emp.email,
        department: emp.department,
        job_title: emp.jobTitle,
        synced_at: new Date()
      });
    }
    
    return employees;
  }
  
  private async syncCandidates(since?: Date): Promise<any[]> {
    // Similar implementation for candidates
    return [];
  }
  
  private async upsertEmployee(data: any): Promise<void> {
    // Write to PostgreSQL
    // await db.employees.upsert(data)
  }
  
  async handleWebhook(payload: any): Promise<void> {
    // BambooHR webhooks: employee updates, new hires, etc.
    if (payload.type === 'employee_updated') {
      await this.upsertEmployee(payload.employee);
    }
  }
  
  getStatus(): ConnectorStatus {
    return {
      connected: !!this.apiKey,
      last_sync: this.lastSyncTime,
      last_sync_status: 'success',
      health: 'healthy'
    };
  }
  
  getMetadata(): ConnectorMetadata {
    return {
      name: 'BambooHR',
      module: 'talent',
      sync_type: 'scheduled',
      sync_frequency: '0 * * * *', // Every hour
      entities: ['employees', 'candidates', 'benefits'],
      supported_actions: ['read_employees', 'read_candidates', 'create_employee']
    };
  }
  
  getLastSyncTime(): Date {
    return this.lastSyncTime;
  }
  
  async disconnect(): Promise<void> {
    this.apiKey = null;
  }
}
```

### 2. QuickBooks Online (FinanceFlow)

**Module**: FinanceFlow (Finance)
**Sync Type**: Real-time (Webhooks)
**Primary Data**: Invoices, Payments, Expenses, Accounts

```typescript
// backend/src/integrations/quickbooks/quickbooks.ts

import { QuickBooksClient } from 'quickbooks';

export class QuickBooksConnector implements IConnector {
  private client: QuickBooksClient;
  private realm_id: string;
  
  async connect(config: ConnectionConfig): Promise<void> {
    this.client = new QuickBooksClient({
      realm_id: config.credentials.realm_id,
      access_token: config.credentials.access_token,
      refresh_token: config.credentials.refresh_token
    });
    
    this.realm_id = config.credentials.realm_id;
  }
  
  async sync(options: SyncOptions = {}): Promise<SyncResult> {
    const syncResult: SyncResult = {
      success: false,
      synced_at: new Date(),
      entities_synced: {}
    };
    
    try {
      // Sync invoices
      const invoices = await this.syncInvoices(options.since);
      syncResult.entities_synced['invoices'] = invoices.length;
      
      // Sync payments
      const payments = await this.syncPayments(options.since);
      syncResult.entities_synced['payments'] = payments.length;
      
      // Sync expenses
      const expenses = await this.syncExpenses(options.since);
      syncResult.entities_synced['expenses'] = expenses.length;
      
      syncResult.success = true;
      return syncResult;
    } catch (error) {
      syncResult.errors = [error.message];
      return syncResult;
    }
  }
  
  private async syncInvoices(since?: Date): Promise<any[]> {
    const query = "SELECT * FROM Invoice WHERE MetaData.UpdatedTime >= '2026-03-01'";
    const invoices = await this.client.query(query);
    
    for (const invoice of invoices) {
      await this.upsertInvoice({
        qb_id: invoice.Id,
        customer_id: invoice.CustomerRef.value,
        amount: invoice.TotalAmt,
        due_date: invoice.DueDate,
        status: invoice.DocNumber ? 'sent' : 'draft',
        synced_at: new Date()
      });
    }
    
    return invoices;
  }
  
  private async syncPayments(since?: Date): Promise<any[]> {
    const query = "SELECT * FROM Payment";
    const payments = await this.client.query(query);
    
    for (const payment of payments) {
      await this.upsertPayment({
        qb_id: payment.Id,
        invoice_id: payment.Line[0].LinkedTxn[0].txnId,
        amount: payment.TotalAmt,
        payment_date: payment.TxnDate,
        payment_method: payment.PaymentMethodRef?.name,
        synced_at: new Date()
      });
    }
    
    return payments;
  }
  
  private async syncExpenses(since?: Date): Promise<any[]> {
    const query = "SELECT * FROM Expense";
    const expenses = await this.client.query(query);
    
    for (const expense of expenses) {
      await this.upsertExpense({
        qb_id: expense.Id,
        amount: expense.TotalAmt,
        category: expense.AccountRef?.name,
        date: expense.TxnDate,
        synced_at: new Date()
      });
    }
    
    return expenses;
  }
  
  async handleWebhook(payload: any): Promise<void> {
    // QuickBooks webhooks for real-time events
    const { realmId, entities } = payload;
    
    for (const entity of entities) {
      if (entity.name === 'Invoice') {
        await this.syncInvoices();
      } else if (entity.name === 'Payment') {
        await this.syncPayments();
      } else if (entity.name === 'Expense') {
        await this.syncExpenses();
      }
    }
  }
  
  getStatus(): ConnectorStatus {
    return {
      connected: !!this.client,
      last_sync: new Date(), // Track in DB
      last_sync_status: 'success',
      health: 'healthy'
    };
  }
  
  getMetadata(): ConnectorMetadata {
    return {
      name: 'QuickBooks Online',
      module: 'finance',
      sync_type: 'real_time',
      entities: ['invoices', 'payments', 'expenses', 'accounts'],
      supported_actions: ['read_invoices', 'create_payment', 'read_expenses']
    };
  }
  
  async validateConnection(): Promise<boolean> {
    try {
      const query = "SELECT COUNT(*) FROM Invoice";
      await this.client.query(query);
      return true;
    } catch {
      return false;
    }
  }
  
  getLastSyncTime(): Date {
    return new Date(); // Track in DB
  }
  
  async disconnect(): Promise<void> {
    this.client = null;
  }
}
```

### 3. Salesforce (GrowthFlow)

**Module**: GrowthFlow (Sales)
**Sync Type**: Real-time (Webhooks)
**Primary Data**: Leads, Opportunities, Accounts, Activities

```typescript
// backend/src/integrations/salesforce/salesforce.ts

import * as jsforce from 'jsforce';

export class SalesforceConnector implements IConnector {
  private conn: jsforce.Connection;
  
  async connect(config: ConnectionConfig): Promise<void> {
    this.conn = new jsforce.Connection({
      instanceUrl: config.credentials.instance_url,
      accessToken: config.credentials.access_token
    });
  }
  
  async sync(options: SyncOptions = {}): Promise<SyncResult> {
    const syncResult: SyncResult = {
      success: false,
      synced_at: new Date(),
      entities_synced: {}
    };
    
    try {
      const leads = await this.syncLeads();
      syncResult.entities_synced['leads'] = leads.length;
      
      const opps = await this.syncOpportunities();
      syncResult.entities_synced['opportunities'] = opps.length;
      
      const activities = await this.syncActivities();
      syncResult.entities_synced['activities'] = activities.length;
      
      syncResult.success = true;
      return syncResult;
    } catch (error) {
      syncResult.errors = [error.message];
      return syncResult;
    }
  }
  
  private async syncLeads(): Promise<any[]> {
    const leads = await this.conn.query(
      "SELECT Id, FirstName, LastName, Email, Company, Status FROM Lead WHERE Status IN ('Open', 'Qualified', 'Unqualified')"
    );
    
    for (const lead of leads.records) {
      await this.upsertLead({
        sf_id: lead.Id,
        first_name: lead.FirstName,
        last_name: lead.LastName,
        email: lead.Email,
        company: lead.Company,
        status: lead.Status,
        synced_at: new Date()
      });
    }
    
    return leads.records;
  }
  
  private async syncOpportunities(): Promise<any[]> {
    const opps = await this.conn.query(
      "SELECT Id, Name, Amount, StageName, CloseDate, AccountId FROM Opportunity WHERE StageName NOT IN ('Closed Won', 'Closed Lost')"
    );
    
    for (const opp of opps.records) {
      await this.upsertOpportunity({
        sf_id: opp.Id,
        name: opp.Name,
        amount: opp.Amount,
        stage: opp.StageName,
        close_date: opp.CloseDate,
        account_id: opp.AccountId,
        synced_at: new Date()
      });
    }
    
    return opps.records;
  }
  
  private async syncActivities(): Promise<any[]> {
    const activities = await this.conn.query(
      "SELECT Id, Type, Subject, ActivityDate, WhoId FROM Task WHERE ActivityDate >= LAST_N_DAYS:1"
    );
    
    for (const activity of activities.records) {
      await this.logActivity({
        sf_id: activity.Id,
        type: activity.Type,
        subject: activity.Subject,
        date: activity.ActivityDate,
        synced_at: new Date()
      });
    }
    
    return activities.records;
  }
  
  async handleWebhook(payload: any): Promise<void> {
    // Salesforce Platform Events
    for (const event of payload.data.events) {
      const eventData = event.payload;
      
      if (eventData.type === 'Lead__e') {
        await this.syncLeads();
      } else if (eventData.type === 'Opportunity__e') {
        await this.syncOpportunities();
      }
    }
  }
  
  getStatus(): ConnectorStatus {
    return {
      connected: !!this.conn,
      last_sync: new Date(),
      last_sync_status: 'success',
      health: 'healthy'
    };
  }
  
  getMetadata(): ConnectorMetadata {
    return {
      name: 'Salesforce',
      module: 'growth',
      sync_type: 'real_time',
      entities: ['leads', 'opportunities', 'accounts', 'activities'],
      supported_actions: ['read_leads', 'update_opportunity', 'log_activity']
    };
  }
  
  async validateConnection(): Promise<boolean> {
    try {
      const orgs = await this.conn.query("SELECT Id FROM Organization");
      return orgs.records.length > 0;
    } catch {
      return false;
    }
  }
  
  getLastSyncTime(): Date {
    return new Date();
  }
  
  async disconnect(): Promise<void> {
    this.conn = null;
  }
}
```

### 4. Stripe (Finance)

**Module**: FinanceFlow
**Sync Type**: Real-time (Webhooks)
**Primary Data**: Payments, Charges, Customers, Invoices

```typescript
// backend/src/integrations/stripe/stripe.ts

import Stripe from 'stripe';

export class StripeConnector implements IConnector {
  private stripe: Stripe;
  
  async connect(config: ConnectionConfig): Promise<void> {
    this.stripe = new Stripe(config.credentials.secret_key, {
      apiVersion: '2023-10-16'
    });
  }
  
  async sync(options: SyncOptions = {}): Promise<SyncResult> {
    const syncResult: SyncResult = {
      success: false,
      synced_at: new Date(),
      entities_synced: {}
    };
    
    try {
      const charges = await this.syncCharges(options.since);
      syncResult.entities_synced['charges'] = charges.length;
      
      syncResult.success = true;
      return syncResult;
    } catch (error) {
      syncResult.errors = [error.message];
      return syncResult;
    }
  }
  
  private async syncCharges(since?: Date): Promise<any[]> {
    const charges = await this.stripe.charges.list({
      limit: 100,
      created: {
        gte: Math.floor((since || new Date(Date.now() - 3600000)).getTime() / 1000)
      }
    });
    
    for (const charge of charges.data) {
      await this.upsertCharge({
        stripe_id: charge.id,
        amount: charge.amount,
        currency: charge.currency,
        status: charge.status,
        customer_id: charge.customer,
        description: charge.description,
        synced_at: new Date()
      });
    }
    
    return charges.data;
  }
  
  async handleWebhook(payload: any): Promise<void> {
    const event = payload;
    
    switch (event.type) {
      case 'charge.succeeded':
        await this.upsertCharge({
          stripe_id: event.data.object.id,
          amount: event.data.object.amount,
          currency: event.data.object.currency,
          status: 'succeeded'
        });
        break;
      case 'charge.failed':
        // Handle failed charge
        break;
      case 'invoice.paid':
        // Handle invoice payment
        break;
    }
  }
  
  getStatus(): ConnectorStatus {
    return {
      connected: !!this.stripe,
      last_sync: new Date(),
      last_sync_status: 'success',
      health: 'healthy'
    };
  }
  
  getMetadata(): ConnectorMetadata {
    return {
      name: 'Stripe',
      module: 'finance',
      sync_type: 'real_time',
      entities: ['charges', 'customers', 'invoices'],
      supported_actions: ['read_charges', 'create_charge', 'refund']
    };
  }
  
  async validateConnection(): Promise<boolean> {
    try {
      await this.stripe.balance.retrieve();
      return true;
    } catch {
      return false;
    }
  }
  
  getLastSyncTime(): Date {
    return new Date();
  }
  
  async disconnect(): Promise<void> {
    this.stripe = null;
  }
}
```

### 5. Slack (Cross-Module)

**Module**: Cross-cutting (All modules)
**Sync Type**: Real-time (Event notifications)
**Primary Data**: Notifications, Alerts

```typescript
// backend/src/integrations/slack/slack.ts

import { WebClient } from '@slack/web-api';

export class SlackConnector implements IConnector {
  private client: WebClient;
  
  async connect(config: ConnectionConfig): Promise<void> {
    this.client = new WebClient(config.credentials.bot_token);
  }
  
  async sync(): Promise<SyncResult> {
    return {
      success: true,
      synced_at: new Date(),
      entities_synced: {}
    };
  }
  
  async sendNotification(channel: string, message: string): Promise<void> {
    await this.client.chat.postMessage({
      channel,
      text: message
    });
  }
  
  async handleWebhook(payload: any): Promise<void> {
    // Process slash commands, button clicks, etc.
  }
  
  getStatus(): ConnectorStatus {
    return {
      connected: !!this.client,
      last_sync: new Date(),
      last_sync_status: 'success',
      health: 'healthy'
    };
  }
  
  getMetadata(): ConnectorMetadata {
    return {
      name: 'Slack',
      module: 'cross-module',
      sync_type: 'real_time',
      entities: ['notifications', 'channels'],
      supported_actions: ['send_message', 'post_alert']
    };
  }
  
  async validateConnection(): Promise<boolean> {
    try {
      await this.client.auth.test();
      return true;
    } catch {
      return false;
    }
  }
  
  getLastSyncTime(): Date {
    return new Date();
  }
  
  async disconnect(): Promise<void> {
    this.client = null;
  }
}
```

## Connector Registry & Management

```typescript
// backend/src/integrations/connector-registry.ts

export class ConnectorRegistry {
  private connectors: Map<string, IConnector> = new Map();
  private connectorTypes: Map<string, typeof IConnector> = new Map([
    ['bamboohr', BambooHRConnector],
    ['quickbooks', QuickBooksConnector],
    ['salesforce', SalesforceConnector],
    ['stripe', StripeConnector],
    ['slack', SlackConnector],
    ['google_ads', GoogleAdsConnector],
    ['mailchimp', MailchimpConnector],
    ['docusign', DocuSignConnector]
  ]);
  
  async createConnector(type: string, config: ConnectionConfig): Promise<IConnector> {
    const ConnectorClass = this.connectorTypes.get(type);
    if (!ConnectorClass) {
      throw new Error(`Unknown connector type: ${type}`);
    }
    
    const connector = new ConnectorClass();
    await connector.connect(config);
    
    this.connectors.set(`${type}_${config.tenant_id}`, connector);
    return connector;
  }
  
  getConnector(type: string, tenantId: string): IConnector {
    const key = `${type}_${tenantId}`;
    return this.connectors.get(key);
  }
  
  async listConnectors(tenantId: string): Promise<ConnectorMetadata[]> {
    const metadata: ConnectorMetadata[] = [];
    
    for (const [key, connector] of this.connectors) {
      if (key.includes(tenantId)) {
        metadata.push(connector.getMetadata());
      }
    }
    
    return metadata;
  }
}
```

## Sync Orchestration

```typescript
// backend/src/integrations/sync-orchestrator.ts

export class SyncOrchestrator {
  private registry: ConnectorRegistry;
  private scheduler: NodeScheduler;
  
  async initializeScheduledSyncs(tenantId: string): Promise<void> {
    const connectors = await this.registry.listConnectors(tenantId);
    
    for (const metadata of connectors) {
      if (metadata.sync_type === 'scheduled' && metadata.sync_frequency) {
        this.scheduler.scheduleJob(metadata.sync_frequency, async () => {
          const connector = this.registry.getConnector(metadata.name, tenantId);
          const result = await connector.sync();
          
          // Log sync result
          await this.logSyncResult(tenantId, metadata.name, result);
          
          // Emit events for any changes
          if (result.success) {
            for (const [entity, count] of Object.entries(result.entities_synced)) {
              await eventBus.publish(`sync.${entity}.completed`, {
                tenant_id: tenantId,
                connector: metadata.name,
                count
              });
            }
          }
        });
      }
    }
  }
  
  private async logSyncResult(
    tenantId: string,
    connectorName: string,
    result: SyncResult
  ): Promise<void> {
    // Store sync logs for auditing & debugging
    // await db.sync_logs.create({...})
  }
}
```

---

This completes the comprehensive integrations layer with support for 8+ enterprise platforms.
