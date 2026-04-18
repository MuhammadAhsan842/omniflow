# OmniFlow RBAC (Role-Based Access Control)

## Permission Model

### 7 Distinct Roles

```
┌─────────────────────────────────────────────────────────────┐
│ SUPER ADMIN                                                 │
│ - Full system access                                        │
│ - Manage all tenants, users, settings                       │
│ - Configure integrations & SSO                              │
│ - Access compliance/audit logs                              │
└─────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────┐
│ OPS MANAGER (Operations)                                    │
│ - System monitoring & alerts                                │
│ - Workflow execution oversight                              │
│ - Integration sync management                               │
│ - Agent performance dashboard                               │
│ - Cannot modify core settings                               │
└─────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────┐
│ HR DIRECTOR                                                 │
│ - Full TalentFlow access                                    │
│ - Create/manage jobs, candidates, employees                │
│ - Trigger TalentAgent actions                               │
│ - Approve hires > approval threshold                        │
│ - View salary ranges (no Finance details)                   │
│ - Schedule reviews & onboarding                             │
│ - Limited FinanceFlow: payroll only                         │
└─────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────┐
│ FINANCE MANAGER                                             │
│ - Full FinanceFlow access                                   │
│ - Manage invoices, payments, budgets                        │
│ - Trigger FinanceAgent actions                              │
│ - Approve payments > approval threshold                     │
│ - View audit trails for financial actions                   │
│ - Cannot modify HR or Sales data                            │
│ - Limited GrowthFlow: revenue reporting only                │
└─────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────┐
│ SALES LEAD                                                  │
│ - Full GrowthFlow access                                    │
│ - Manage leads, opportunities, deals                        │
│ - Trigger GrowthAgent actions                               │
│ - Access sales analytics & forecasting                      │
│ - View limited FinanceFlow: revenue pipeline                │
│ - Cannot access HR or Marketing data                        │
│ - Manage team's sales activities                            │
└─────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────┐
│ MARKETING HEAD                                              │
│ - Full MarketFlow access                                    │
│ - Manage campaigns, ads, email marketing                    │
│ - Trigger MarketAgent actions                               │
│ - Access campaign analytics & A/B testing                   │
│ - View limited GrowthFlow: lead gen metrics                 │
│ - Cannot access HR or Finance data                          │
│ - Manage team's marketing activities                        │
└─────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────┐
│ VIEWER (Read-Only)                                          │
│ - View-only access to all modules                           │
│ - Cannot create, modify, or delete                          │
│ - Cannot trigger agent actions                              │
│ - Can access dashboards & reports                           │
│ - Cannot approve actions                                    │
│ - Cannot access audit logs (exception: own actions)         │
└─────────────────────────────────────────────────────────────┘
```

### Permission Matrix

```
                   Super   Ops    HR     Finance Sales  Market Viewer
                   Admin   Mgr    Dir    Mgr     Lead   Head
────────────────────────────────────────────────────────────────────
talent:jobs:*       ✓      ✗      ✓      ✗      ✗      ✗     R
talent:candidates:* ✓      ✗      ✓      ✗      ✗      ✗     R
talent:employees:*  ✓      ✗      ✓      ✗      ✗      ✗     R
talent:approve      ✓      ✗      ✓      ✗      ✗      ✗     ✗

finance:invoices:*  ✓      ✗      ✗      ✓      ✗      ✗     R
finance:payments:*  ✓      ✗      ✗      ✓      ✗      ✗     R
finance:budget:*    ✓      ✗      ✗      ✓      ✗      ✗     R
finance:approve     ✓      ✗      ✗      ✓      ✗      ✗     ✗
finance:payroll:*   ✓      ✗      ✓      ✓      ✗      ✗     R

growth:leads:*      ✓      ✗      ✗      ✗      ✓      ✗     R
growth:opps:*       ✓      ✗      ✗      ✗      ✓      ✗     R
growth:deals:*      ✓      ✗      ✗      ✗      ✓      ✗     R
growth:activities:* ✓      ✗      ✗      ✗      ✓      ✗     R

market:campaigns:*  ✓      ✗      ✗      ✗      ✗      ✓     R
market:ads:*        ✓      ✗      ✗      ✗      ✗      ✓     R
market:email:*      ✓      ✗      ✗      ✗      ✗      ✓     R

workflow:triggers:* ✓      ✓      ✓      ✓      ✓      ✓     ✗
agents:execute      ✓      ✓      ✓      ✓      ✓      ✓     ✗
agents:approve      ✓      ✗      ✓      ✓      ✗      ✗     ✗

integrations:*      ✓      ✓      ✗      ✗      ✗      ✗     R
settings:*          ✓      ✗      ✗      ✗      ✗      ✗     ✗
audit:logs          ✓      ✓      Limited Limited Limited Limited Limited
security:mfa        ✓      ✓      ✓      ✓      ✓      ✓     ✓
────────────────────────────────────────────────────────────────────
Legend: ✓ = Full access, R = Read-only, ✗ = No access, Limited = Scoped access
```

## Implementation

### Permission String Format

```typescript
// Standard format: "module:resource:action"

// Examples:
"talent:candidates:create"
"talent:candidates:review"
"talent:employees:view"
"finance:invoices:approve"
"finance:payments:process"
"growth:deals:update"
"market:campaigns:create"
"workflow:triggers:execute"
"agents:talent:execute"
"agents:finance:approve"
"settings:integrations:configure"
"audit:logs:view"

// Group permissions
"talent:*:*"           // All talent operations
"talent:candidates:*"  // All candidate operations
"talent:*:view"        // All talent views
```

### Database Schema

```sql
-- Roles table
CREATE TABLE roles (
  id UUID PRIMARY KEY,
  tenant_id UUID NOT NULL,
  name VARCHAR(100) NOT NULL,  -- 'HR Director', 'Finance Manager', etc.
  description TEXT,
  is_system BOOLEAN DEFAULT false,  -- System roles can't be deleted
  created_at TIMESTAMP DEFAULT NOW(),
  UNIQUE(tenant_id, name)
);

-- Permissions table
CREATE TABLE permissions (
  id UUID PRIMARY KEY,
  role_id UUID NOT NULL REFERENCES roles(id) ON DELETE CASCADE,
  permission_string VARCHAR(255) NOT NULL,  -- "module:resource:action"
  conditions JSONB,  -- Optional: {"approval_threshold": 10000, "entity_scope": "own_department"}
  created_at TIMESTAMP DEFAULT NOW(),
  UNIQUE(role_id, permission_string)
);

-- User-Role assignment
CREATE TABLE user_roles (
  id UUID PRIMARY KEY,
  user_id UUID NOT NULL,
  role_id UUID NOT NULL REFERENCES roles(id) ON DELETE CASCADE,
  tenant_id UUID NOT NULL,
  assigned_at TIMESTAMP DEFAULT NOW(),
  assigned_by UUID,  -- Super admin who assigned
  UNIQUE(user_id, role_id, tenant_id)
);

-- Audit trail for permission changes
CREATE TABLE permission_audit (
  id UUID PRIMARY KEY,
  user_id UUID NOT NULL,
  tenant_id UUID NOT NULL,
  action VARCHAR(50),  -- 'ROLE_ASSIGNED', 'PERMISSION_GRANTED', 'PERMISSION_REVOKED'
  subject_user_id UUID,
  role_id UUID,
  permission_string VARCHAR(255),
  timestamp TIMESTAMP DEFAULT NOW()
);

-- Create indexes
CREATE INDEX idx_user_roles_user ON user_roles(user_id);
CREATE INDEX idx_user_roles_tenant ON user_roles(tenant_id);
CREATE INDEX idx_permissions_role ON permissions(role_id);
CREATE INDEX idx_permission_audit_tenant ON permission_audit(tenant_id);
```

### Runtime RBAC Checker (TypeScript)

```typescript
// backend/src/auth/rbac.ts

import { createClient } from '@supabase/supabase-js';

interface User {
  id: string;
  tenant_id: string;
  roles: string[];  // Role IDs
}

interface PermissionCheckRequest {
  user: User;
  permission: string;  // "module:resource:action"
  resource_id?: string;
  context?: Record<string, any>;
}

interface PermissionCheckResult {
  allowed: boolean;
  reason?: string;
  conditions?: Record<string, any>;
}

export class RBACService {
  private supabase = createClient(process.env.SUPABASE_URL, process.env.SUPABASE_KEY);
  
  /**
   * Check if user has permission
   */
  async checkPermission(req: PermissionCheckRequest): Promise<PermissionCheckResult> {
    const { user, permission, resource_id, context } = req;
    
    try {
      // Get user's permissions
      const permissions = await this.getUserPermissions(user.id, user.tenant_id);
      
      // Check exact match or wildcard match
      const hasPermission = this.matchPermission(permissions, permission);
      
      if (!hasPermission) {
        return {
          allowed: false,
          reason: `User lacks permission: ${permission}`
        };
      }
      
      // Check additional conditions (e.g., approval thresholds)
      const conditionsMet = await this.checkConditions(
        user,
        permission,
        resource_id,
        context
      );
      
      if (!conditionsMet) {
        return {
          allowed: false,
          reason: `Permission conditions not met`
        };
      }
      
      return { allowed: true };
      
    } catch (error) {
      console.error(`RBAC check failed: ${error}`);
      return {
        allowed: false,
        reason: 'RBAC check error'
      };
    }
  }
  
  /**
   * Get all permissions for a user
   */
  private async getUserPermissions(userId: string, tenantId: string): Promise<string[]> {
    const { data: userRoles } = await this.supabase
      .from('user_roles')
      .select('role_id')
      .eq('user_id', userId)
      .eq('tenant_id', tenantId);
    
    if (!userRoles || userRoles.length === 0) {
      return [];
    }
    
    const roleIds = userRoles.map(ur => ur.role_id);
    
    const { data: permissions } = await this.supabase
      .from('permissions')
      .select('permission_string, conditions')
      .in('role_id', roleIds);
    
    return permissions ? permissions.map(p => p.permission_string) : [];
  }
  
  /**
   * Match permission string with wildcards
   */
  private matchPermission(permissions: string[], target: string): boolean {
    for (const perm of permissions) {
      if (perm === target) return true;
      
      // Handle wildcards: "talent:*:*", "talent:candidates:*", etc.
      const permParts = perm.split(':');
      const targetParts = target.split(':');
      
      if (permParts.length !== targetParts.length) continue;
      
      let matches = true;
      for (let i = 0; i < permParts.length; i++) {
        if (permParts[i] !== '*' && permParts[i] !== targetParts[i]) {
          matches = false;
          break;
        }
      }
      
      if (matches) return true;
    }
    
    return false;
  }
  
  /**
   * Check additional conditions (e.g., approval thresholds)
   */
  private async checkConditions(
    user: User,
    permission: string,
    resourceId?: string,
    context?: Record<string, any>
  ): Promise<boolean> {
    // Example: Check if payment amount exceeds user's approval threshold
    if (permission === 'finance:payments:approve' && context?.amount) {
      const userApprovalThreshold = 10000; // Get from settings
      if (context.amount > userApprovalThreshold) {
        return false; // Requires higher approval
      }
    }
    
    // Example: Department head can only approve own department hires
    if (permission === 'talent:candidates:approve' && context?.department) {
      const userDepartment = await this.getUserDepartment(user.id);
      if (context.department !== userDepartment) {
        return false;
      }
    }
    
    return true;
  }
  
  private async getUserDepartment(userId: string): Promise<string> {
    // Fetch from user profile or employment table
    return 'engineering'; // Placeholder
  }
}

// Middleware for Express
export function rbacMiddleware(requiredPermission: string) {
  return async (req: any, res: any, next: any) => {
    const rbac = new RBACService();
    
    const result = await rbac.checkPermission({
      user: req.user,
      permission: requiredPermission,
      context: {
        ...req.body,
        ...req.query,
        resource_id: req.params.id
      }
    });
    
    if (!result.allowed) {
      return res.status(403).json({
        error: 'Forbidden',
        reason: result.reason
      });
    }
    
    next();
  };
}

// Usage in route
app.post(
  '/api/v1/finance/payments/approve',
  rbacMiddleware('finance:payments:approve'),
  approvePaymentController
);
```

## UI Integration

### Navigation with RBAC

```typescript
// frontend/src/components/Sidebar.tsx

interface NavItem {
  label: string;
  href: string;
  permission: string;
  icon: React.ReactNode;
}

const navItems: NavItem[] = [
  { label: 'Dashboard', href: '/dashboard', permission: 'dashboard:view', icon: <DashboardIcon /> },
  { label: 'TalentFlow', href: '/talent', permission: 'talent:*:*', icon: <PeopleIcon /> },
  { label: 'FinanceFlow', href: '/finance', permission: 'finance:*:*', icon: <DollarIcon /> },
  { label: 'GrowthFlow', href: '/growth', permission: 'growth:*:*', icon: <TrendingIcon /> },
  { label: 'MarketFlow', href: '/market', permission: 'market:*:*', icon: <MarketingIcon /> },
  { label: 'Integrations', href: '/integrations', permission: 'integrations:view', icon: <PlugIcon /> },
  { label: 'Settings', href: '/settings', permission: 'settings:view', icon: <SettingsIcon /> },
];

export function Sidebar({ userPermissions }: { userPermissions: string[] }) {
  const rbac = new RBACClient(userPermissions);
  
  return (
    <nav className="sidebar">
      {navItems.map((item) => {
        const hasPermission = rbac.checkPermission(item.permission);
        
        return (
          <Link
            key={item.href}
            href={item.href}
            className={`nav-item ${hasPermission ? '' : 'disabled'}`}
            style={{
              opacity: hasPermission ? 1 : 0.28,  // Per spec
              pointerEvents: hasPermission ? 'auto' : 'none',
              cursor: hasPermission ? 'pointer' : 'not-allowed'
            }}
          >
            {item.icon}
            <span>{item.label}</span>
          </Link>
        );
      })}
    </nav>
  );
}
```

---

This completes the RBAC implementation guide. The system enforces permissions at both backend (middleware) and frontend (UI hints) layers for security and UX.
