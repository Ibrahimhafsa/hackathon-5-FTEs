# TechCorp Customer Success - Escalation Rules

## Escalation Decision Tree

### IMMEDIATE ESCALATION (Within 15 minutes)
These must always be escalated to human team members immediately.

#### Level 1: Critical Severity
- **Data Loss / System Outage**: Missing data, deleted information, complete system unavailability
- **Security Incident**: Account compromise, data breach, unauthorized access
- **Billing Error**: Double charging, incorrect invoicing, payment processing failures
- **Customer Anger + Impact**: Angry tone + impact on 20+ people or critical deadline
- **VIP Customer + Any Issue**: Any Enterprise customer (marked as VIP) with any issue

**Action**: Route to Senior CS Agent immediately. Notify team lead.
**Response SLA**: 15 minutes

#### Level 2: High Priority + Emotional Escalation
- Frustrated/angry customer + technical bug
- High priority issue preventing work for team
- Enterprise feature request that blocks contract renewal
- Compliance/legal question

**Action**: Route to CS Agent with technical knowledge. Senior agent if available.
**Response SLA**: 1 hour

---

### HIGH PRIORITY (Requires prompt attention, within 4 hours)
Route to experienced CS agents who can handle complexity.

#### Level 3: High Priority Issues
- Performance degradation (system is slow but working)
- Integration failures (Slack, GitHub, Jira connections down)
- Feature bugs (specific features not working as intended)
- Account access issues (can't log in, password reset)
- Enterprise feature limitation
- High-value customer (SMB, ~$200+/month) with any issue

**Action**: Assign to available CS agent.
**Response SLA**: 2-4 hours

---

### MEDIUM PRIORITY (Resolve within 24 hours)
These can be handled by junior CS agents with supervisor review.

#### Level 4: Medium Priority Issues
- How-to questions (user confused about features)
- Feature requests from multiple segment customers
- Data export/import issues (not complete loss)
- Documentation/UI clarity questions
- Timezone/settings questions
- Mid-market customers with non-critical issues

**Action**: Route to junior CS agent. Provide documentation/templates.
**Response SLA**: 8-24 hours

---

### LOW PRIORITY (Standard ticket handling, within 48 hours)
Route to junior agents or automation.

#### Level 5: Low Priority / Feedback
- Positive feedback (thank yous, feature praise)
- Feature requests from Startup segment
- General questions about features
- Sales questions (pricing, plan comparison)
- Non-urgent settings questions
- Startup customers with non-critical issues

**Action**: Route to junior CS agent or automated response.
**Response SLA**: 24-48 hours

---

## Escalation Triggers - Sentiment & Signal Detection

### Emotional Escalation Signals
- **Angry/Furious**: Customer uses words like "unacceptable", "disgusted", "fired", threatens to leave
- **Frustrated**: Customer is exasperated, mentions wasted time/productivity loss
- **Concerned**: Customer mentions compliance, legal, security, or contract renewal concerns
- **VIP indicator**: Enterprise segment OR "vip: true" flag in ticket

### Functional Escalation Signals
- **CRITICAL**: Security, data loss, billing error, system down, missed deadline
- **HIGH**: Performance issue, integration failure, account access, enterprise feature request
- **MEDIUM**: Bug in specific feature, data consistency, non-critical access issue
- **LOW**: How-to, general feature request, positive feedback

---

## Team Skill Routing

### Senior CS Agent (Most experienced)
- Security incidents
- Compliance questions
- Angry/upset customers
- Enterprise issue resolution
- Complex technical troubleshooting
- Account recovery / data restoration

### Mid-Level CS Agent
- Technical issues (bugs, integrations)
- Account/access issues
- Complex how-to questions
- Feature limitation discussions
- Implementation support

### Junior CS Agent + Automation
- Positive feedback (auto-response)
- How-to questions (template responses)
- Simple feature questions
- Sales questions (pricing info)
- Settings questions

---

## Special Rules

### Rule 1: VIP Fast-Track
**Condition**: Customer marked as VIP OR Enterprise segment
**Action**: Escalate to senior agent immediately, regardless of issue type
**Response SLA**: 2 hours max

### Rule 2: Customer Anger + Impact
**Condition**: Sentiment = angry/frustrated AND (issue affects 10+ people OR blocking deadline)
**Action**: Escalate immediately, notify team lead
**Response SLA**: 15 minutes

### Rule 3: Data Integrity Issues
**Condition**: Any issue involving data loss, inconsistency, or system sync problems
**Action**: Escalate immediately to senior agent + technical team
**Response SLA**: 15 minutes

### Rule 4: Billing Issues
**Condition**: Any billing problem (double charge, incorrect invoice, payment failure)
**Action**: Escalate to finance team AND CS senior agent
**Response SLA**: 15 minutes

### Rule 5: Integration Failures
**Condition**: Third-party integration not working (Slack, GitHub, Jira, etc.)
**Action**: Route to agent with integration API knowledge
**Response SLA**: 2-4 hours

### Rule 6: Feature Gap / Limitation
**Condition**: Customer hits a documented product limitation (e.g., PDF export formatting, Kanban board with 500+ tasks)
**Action**: Acknowledge limitation, offer workaround, offer future feature notification
**Response SLA**: 4-8 hours

### Rule 7: Compliance / Security Question
**Condition**: Any mention of HIPAA, SOC 2, audit, compliance, BAA, on-premise, SSO
**Action**: Escalate to management/product team, involve legal if needed
**Response SLA**: 4 hours

---

## Automation Opportunities (Can be handled without human escalation)

✅ Positive feedback → Auto-response thanking customer + mark as closed
✅ Simple how-to questions → Template response with documentation links
✅ Pricing/plan questions → Auto-response with pricing table + comparison
✅ Settings questions (timezone, storage) → Documentation link
✅ Feature status inquiries → Roadmap status from database
❌ Anything marked as critical, high, or VIP → Always escalate

---

## Escalation to Product/Engineering

Escalate issues to Product/Engineering when:
1. Customer hits documented bug + data loss impact
2. Performance degradation affecting multiple customers
3. Integration failure affecting multiple customers
4. Feature request from 2+ Enterprise customers
5. Security vulnerability discovered
6. Critical infrastructure issue

**Process**: Create incident ticket + notify engineering lead + notify customer
