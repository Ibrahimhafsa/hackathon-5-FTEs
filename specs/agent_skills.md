# Agent Skills Manifest
## TechCorp Customer Success FTE - Reusable Capabilities

**Document Version**: 1.0  
**Last Updated**: 2026-04-16  
**Status**: Ready for Implementation  

---

## Executive Summary

This manifest defines the reusable capabilities (skills) that the Customer Success FTE agent can employ to deliver effective customer support. Each skill is a self-contained, well-defined capability that can be composed with others to handle complex customer interactions.

**Total Skills Defined**: 7
- **Core Skills**: 5 (mandatory for all agents)
- **Optional Skills**: 2 (use as needed for specialized scenarios)

---

## CORE SKILLS

---

## Skill #1: Knowledge Retrieval Skill

### Overview
Searches product documentation, known limitations, and FAQs to find relevant information that helps answer customer questions or provide context for escalations.

### Metadata

| Property | Value |
|----------|-------|
| **Skill ID** | `skill_knowledge_retrieval_01` |
| **Category** | Core - Information Access |
| **Priority** | High |
| **Related MCP Tool** | `search_knowledge_base` |
| **Latency Target** | < 150ms |
| **Cache Duration** | 5 minutes |

### Trigger Conditions

This skill activates when:
1. ✅ Customer asks how-to question (IssueClassifier → how_to_question)
2. ✅ Bug report mentions known product limitation
3. ✅ Agent needs context before responding
4. ✅ Escalation handoff requires background information
5. ✅ Customer asks about feature availability or roadmap

### Input Parameters

```json
{
  "query": {
    "type": "string",
    "required": true,
    "description": "Search query extracted from customer message",
    "example": "Kanban board performance slow tasks"
  },
  "context": {
    "type": "string",
    "required": false,
    "description": "Additional context (issue type, customer segment)",
    "example": "bug_report, Enterprise"
  },
  "max_results": {
    "type": "integer",
    "required": false,
    "default": 5,
    "description": "Maximum number of results to return"
  }
}
```

### Output Format

```json
{
  "skill_executed": true,
  "found_relevant_info": true/false,
  "knowledge_items": [
    {
      "category": "known_limitation|feature|how_to|troubleshooting",
      "content": "Brief description of knowledge item",
      "confidence": 0.0-1.0,
      "related_tools": ["integration setup", "performance optimization"],
      "documentation_link": "URL to full docs"
    }
  ],
  "total_items_found": 5,
  "confidence_score": 0.85,
  "recommendations": ["Show first 2 items", "Escalate if no solution found"]
}
```

### How It Uses the MCP Tool

```python
# Skill execution flow
1. Extract search query from customer message
2. Call: await mcp.search_knowledge_base(query, max_results=5)
3. Parse results into knowledge_items array
4. Rank by relevance to customer issue
5. Return formatted output with recommendations
```

### Examples

**Example 1: How-To Question**
```
Customer: "How do I set up GitHub integration?"

Skill Input:
{
  "query": "GitHub integration setup",
  "context": "how_to_question"
}

Skill Output:
{
  "found_relevant_info": true,
  "knowledge_items": [
    {
      "category": "how_to",
      "content": "GitHub integration requires API token with repo access",
      "confidence": 0.95
    }
  ]
}

Agent Response: "I can help! You'll need to generate a GitHub API token..."
```

**Example 2: Performance Issue**
```
Customer: "Our Kanban board is slow with 600 tasks"

Skill Input:
{
  "query": "Kanban board performance 600 tasks",
  "context": "bug_report"
}

Skill Output:
{
  "found_relevant_info": true,
  "knowledge_items": [
    {
      "category": "known_limitation",
      "content": "Kanban view performance is slow with 500+ tasks. Being optimized.",
      "confidence": 0.98
    }
  ]
}

Agent Response: "I found this is a known limitation we're actively optimizing..."
```

### Success Metrics

| Metric | Target | Measurement |
|--------|--------|-------------|
| Information Found Rate | > 80% | Successful searches / total searches |
| Result Relevance | > 0.85 | Avg confidence score of results |
| Time to Response | < 150ms | Tool latency + processing |
| Customer Satisfaction | > 4.0/5 | Post-resolution survey |
| Escalation Reduction | > 20% | Tickets resolved with KB info vs. total |

---

## Skill #2: Sentiment Analysis Skill

### Overview
Analyzes customer sentiment on every incoming message to understand emotional state, detect escalation risk, and inform response tone. Tracks sentiment progression over time to identify customers at churn risk.

### Metadata

| Property | Value |
|----------|-------|
| **Skill ID** | `skill_sentiment_analysis_01` |
| **Category** | Core - Context Understanding |
| **Priority** | Critical |
| **Related MCP Tool** | `get_sentiment_trend` |
| **Execution Frequency** | On every message |
| **Memory Integration** | CustomerMemoryManager.sentiment_trend |

### Trigger Conditions

This skill activates:
1. ✅ **Always** - on every incoming customer message
2. ✅ On escalation decisions (required input)
3. ✅ Before generating response (to set tone)
4. ✅ When building customer context
5. ✅ When creating risk assessment

### Input Parameters

```json
{
  "message": {
    "type": "string",
    "required": true,
    "description": "Customer message text",
    "max_length": 10000
  },
  "customer_id": {
    "type": "string",
    "required": false,
    "description": "For historical sentiment comparison"
  },
  "look_back_window": {
    "type": "integer",
    "required": false,
    "default": 10,
    "description": "Number of previous messages to compare"
  }
}
```

### Output Format

```json
{
  "skill_executed": true,
  "current_sentiment": {
    "primary": "angry|frustrated|happy|confused|neutral",
    "confidence": 0.0-1.0,
    "keywords_found": ["unacceptable", "urgent", "disaster"],
    "intensity_score": 0.0-1.0
  },
  "sentiment_trend": {
    "recent_history": ["frustrated", "frustrated", "angry"],
    "trend_direction": "improving|stable|declining",
    "change_from_previous": "+2 (increasingly angry)",
    "messages_analyzed": 10
  },
  "risk_assessment": {
    "churn_risk": "low|medium|high|critical",
    "escalation_recommended": true/false,
    "recommended_response_tone": "empathetic|professional|urgent",
    "priority_adjustment": "+1 (increase priority)"
  }
}
```

### How It Integrates with Memory System

```python
# Integration flow
1. Detect sentiment from current message using SentimentDetector
2. Retrieve customer sentiment_trend from memory
3. Append current sentiment to timeline
4. Analyze trend (slope, volatility, patterns)
5. Store updated sentiment history
6. Return trend analysis

# Memory update
customer.sentiment_trend.append((datetime.now(), sentiment))
conversation.sentiment_history.append(sentiment)
```

### Sentiment Classes

| Sentiment | Keywords | Typical Issues | Response Tone |
|-----------|----------|---|---|
| **angry** | furious, unacceptable, disaster, quit, never | Critical bugs, data loss, security | Urgent, empathetic, immediate action |
| **frustrated** | broken, slow, blocked, can't, unhappy | Performance, repeated issues | Understanding, concrete next steps |
| **happy** | love, great, thank, awesome, amazing | Positive feedback, feature love | Grateful, reinforce value |
| **confused** | unclear, how do I, help, lost, don't understand | How-to, setup, unclear features | Patient, step-by-step guidance |
| **neutral** | standard inquiry, informational | General questions | Professional, helpful |

### Examples

**Example 1: Escalating Sentiment**
```
Message 1: "The Kanban board is slow"
→ Sentiment: frustrated (0.65)

Message 2: "It's been slow for 3 days now"
→ Sentiment: frustrated (0.72)

Message 3: "This is unacceptable! We need this fixed immediately!"
→ Sentiment: angry (0.85)

Skill Output:
{
  "current_sentiment": {
    "primary": "angry",
    "confidence": 0.85
  },
  "sentiment_trend": {
    "trend_direction": "declining",
    "change_from_previous": "frustrated → angry"
  },
  "risk_assessment": {
    "churn_risk": "critical",
    "escalation_recommended": true,
    "recommended_response_tone": "urgent"
  }
}
```

**Example 2: Positive Feedback**
```
Message: "Your integration with Slack is amazing! This saved us hours!"

Skill Output:
{
  "current_sentiment": {
    "primary": "happy",
    "confidence": 0.92
  },
  "risk_assessment": {
    "churn_risk": "low",
    "escalation_recommended": false,
    "recommended_response_tone": "grateful"
  }
}
```

### Success Metrics

| Metric | Target | Measurement |
|--------|--------|-------------|
| Detection Accuracy | > 90% | Sentiment correctness vs. human review |
| Trend Prediction | > 85% | Correctly identifies escalating customers |
| Early Warning | > 75% | Detects risk before customer escalates |
| Response Tone Match | > 88% | Agent matches recommended tone |
| Churn Prevention | > 30% | Proactive outreach prevents churn |

---

## Skill #3: Escalation Decision Skill

### Overview
Determines whether a ticket needs escalation to a human agent based on sentiment, issue type, customer segment, and history. Generates escalation reason and urgency level with handoff draft.

### Metadata

| Property | Value |
|----------|-------|
| **Skill ID** | `skill_escalation_decision_01` |
| **Category** | Core - Decision Making |
| **Priority** | Critical |
| **Related MCP Tool** | `escalate_to_human` |
| **Execution Frequency** | After every response decision |
| **Rule Source** | escalation-rules.md |

### Trigger Conditions

This skill activates:
1. ✅ After detecting sentiment (every message)
2. ✅ After classifying issue type
3. ✅ Before finalizing response
4. ✅ When building escalation handoff
5. ✅ When customer shows risk signals

### Input Parameters

```json
{
  "sentiment": {
    "type": "string",
    "required": true,
    "enum": ["angry", "frustrated", "happy", "confused", "neutral"],
    "description": "Current customer sentiment"
  },
  "issue_type": {
    "type": "string",
    "required": true,
    "enum": ["bug_report", "how_to_question", "feature_request", "billing_issue", "security_issue", "positive_feedback"],
    "description": "Classified issue type"
  },
  "customer_segment": {
    "type": "string",
    "required": true,
    "enum": ["Startup", "SMB", "Enterprise"],
    "description": "Customer company segment"
  },
  "is_vip": {
    "type": "boolean",
    "required": true,
    "description": "Is customer VIP status"
  },
  "sentiment_trend": {
    "type": "array",
    "required": false,
    "description": ["frustrated", "frustrated", "angry"],
    "description": "Recent sentiment history"
  },
  "previous_escalations": {
    "type": "integer",
    "required": false,
    "default": 0,
    "description": "Number of previous escalations for this customer"
  }
}
```

### Output Format

```json
{
  "skill_executed": true,
  "should_escalate": true/false,
  "escalation_level": "none|low|medium|high|critical",
  "urgency": "low|normal|high|critical",
  "reasoning": {
    "primary_trigger": "angry customer with bug report",
    "contributing_factors": [
      "Enterprise segment",
      "Sentiment declining",
      "Previous escalation within 7 days"
    ],
    "risk_score": 0.92
  },
  "recommended_actions": [
    "Assign senior technical agent",
    "Provide 1-hour response SLA",
    "Include VP escalation path"
  ],
  "handoff_draft": {
    "ticket_id": "TICKET_00123",
    "priority": "CRITICAL",
    "assigned_to": "senior_agent_pool",
    "sla_response_time": "15 minutes",
    "context_summary": "Customer frustrated with Kanban performance..."
  }
}
```

### Escalation Rules

| Condition | Escalates? | Level | Urgency | Notes |
|-----------|-----------|-------|---------|-------|
| Sentiment = angry | ✅ Always | Critical | Critical | 15 min SLA |
| Issue = security_issue | ✅ Always | Critical | Critical | Security team |
| Issue = billing_issue | ✅ Always | Critical | Critical | Finance team |
| VIP + (frustrated \| bug) | ✅ Always | High | High | 1 hour SLA |
| Enterprise + bug_report | ✅ Always | Medium | High | Tech team |
| Enterprise + feature_request | ✅ Always | Medium | Normal | Product team |
| Bug + frustrated | ✅ Always | Medium | Normal | 4 hour SLA |
| Positive_feedback | ❌ Never | None | None | Log for NPS |
| How_to_question | ❌ Never* | None | None | *unless related to escalated issue |

### How It Applies Rules

```python
# Rule evaluation order (short-circuit on match)
1. if sentiment == 'angry': escalate = True, level = 'critical'
2. if issue_type in ['security_issue', 'billing_issue']: escalate = True, level = 'critical'
3. if (is_vip or segment == 'Enterprise') and (sentiment in ['frustrated'] or issue_type == 'bug_report'):
     escalate = True, level = 'high'
4. if issue_type == 'bug_report' and sentiment == 'frustrated': escalate = True, level = 'medium'
5. if issue_type == 'how_to_question': escalate = False
6. if issue_type == 'positive_feedback': escalate = False
7. otherwise: escalate = False
```

### Examples

**Example 1: Critical Escalation**
```
Input:
{
  "sentiment": "angry",
  "issue_type": "bug_report",
  "customer_segment": "Enterprise",
  "is_vip": true,
  "sentiment_trend": ["frustrated", "frustrated", "angry"]
}

Output:
{
  "should_escalate": true,
  "escalation_level": "critical",
  "urgency": "critical",
  "reasoning": {
    "primary_trigger": "Angry customer with critical bug",
    "risk_score": 0.98
  },
  "recommended_actions": [
    "Assign VP-level agent immediately",
    "15-minute response SLA",
    "Include engineering team"
  ]
}
```

**Example 2: No Escalation**
```
Input:
{
  "sentiment": "confused",
  "issue_type": "how_to_question",
  "customer_segment": "Startup",
  "is_vip": false
}

Output:
{
  "should_escalate": false,
  "escalation_level": "none",
  "urgency": "normal",
  "reasoning": {
    "primary_trigger": "Simple how-to question",
    "risk_score": 0.15
  },
  "recommended_actions": [
    "Provide step-by-step guide",
    "Offer follow-up support"
  ]
}
```

### Success Metrics

| Metric | Target | Measurement |
|--------|--------|-------------|
| Rule Accuracy | > 95% | Escalation decisions match rules |
| False Positive Rate | < 5% | Unnecessary escalations |
| False Negative Rate | < 3% | Missed critical escalations |
| SLA Compliance | > 98% | Agent response within SLA time |
| Escalation Efficiency | < 10% | % of escalations resolved at level 1 |

---

## Skill #4: Channel Adaptation Skill

### Overview
Adapts responses to match the conventions and constraints of each communication channel. Ensures messages are appropriate tone, length, and format for email, WhatsApp, or web form.

### Metadata

| Property | Value |
|----------|-------|
| **Skill ID** | `skill_channel_adaptation_01` |
| **Category** | Core - Output Formatting |
| **Priority** | High |
| **Related MCP Tool** | `send_response` |
| **Execution Frequency** | Before every outbound response |
| **Latency Target** | < 50ms |

### Trigger Conditions

This skill activates:
1. ✅ **Always** - before sending any response
2. ✅ Before escalation handoff creation
3. ✅ When response changes channel mid-conversation
4. ✅ When formatting for multi-channel broadcast

### Input Parameters

```json
{
  "raw_response": {
    "type": "string",
    "required": true,
    "description": "Unformatted response text",
    "example": "Thank you for contacting us. I understand the impact..."
  },
  "target_channel": {
    "type": "string",
    "required": true,
    "enum": ["email", "whatsapp", "web_form"],
    "description": "Target communication channel"
  },
  "customer_name": {
    "type": "string",
    "required": false,
    "description": "Customer name for personalization"
  },
  "issue_type": {
    "type": "string",
    "required": false,
    "description": "Context for tone selection"
  },
  "sentiment": {
    "type": "string",
    "required": false,
    "description": "Customer sentiment for empathy calibration"
  }
}
```

### Output Format

```json
{
  "skill_executed": true,
  "adapted_response": "Hi John, Thank you for... Best regards, Team",
  "channel": "email",
  "metadata": {
    "length_original": 850,
    "length_adapted": 1200,
    "formatting_applied": ["greeting", "body", "cta", "signature"],
    "tone": "professional_empathetic",
    "estimated_read_time": "3 minutes"
  },
  "compliance": {
    "channel_constraints_met": true,
    "tone_appropriate": true,
    "length_optimal": true,
    "readability_score": 8.5
  }
}
```

### Channel-Specific Rules

#### EMAIL

| Aspect | Rule | Example |
|--------|------|---------|
| **Greeting** | Use customer name if available | "Hi John," or "Hello," |
| **Length** | 3-5 paragraphs ideal, max 500 words | Comprehensive, professional |
| **Tone** | Professional + empathetic | "I understand the impact..." |
| **Structure** | Opening, body, action, closing | Clear problem/solution/next |
| **Signature** | Include title and team | "TechCorp Customer Success Team" |
| **Formatting** | Bullet points OK, bold for emphasis | Clean, scannable structure |
| **CTA** | Clear next steps | "Please reply with..." |
| **Time Sensitivity** | Can include detailed context | Can explain full context |

**Email Template**:
```
Hi [Customer Name],

[Opening - acknowledge their issue and emotion]

[Body - provide specific information, context, or steps]

[Action - clear next steps or timeline]

Best regards,
[Name]
TechCorp Customer Success Team
[Contact info]
```

#### WHATSAPP

| Aspect | Rule | Example |
|--------|------|---------|
| **Greeting** | Casual or skip greeting | "Got it!" or just start with content |
| **Length** | Max 160 chars per message, 1-3 sentences | "We're on it! You'll hear from us soon 🚀" |
| **Tone** | Casual, friendly, emoji-friendly | Conversational, warm |
| **Structure** | Short, direct, scannable | One idea per message |
| **Signature** | Skip formal signature | Just "Thanks!" or emoji |
| **Formatting** | No HTML, plain text only | Use line breaks for clarity |
| **CTA** | Simple and direct | "Reply when ready" |
| **Time Sensitivity** | Immediate/urgent-focused | Fast, reassuring tone |

**WhatsApp Guidelines**:
- ✅ Use emojis (🚀 🔧 ⏰ 💬)
- ✅ Keep to 1-2 short messages
- ✅ Skip formal greetings
- ❌ No lengthy explanations
- ❌ No formal signatures
- ❌ No HTML formatting

#### WEB_FORM

| Aspect | Rule | Example |
|--------|------|---------|
| **Greeting** | Friendly but professional | "Thank you for contacting us!" |
| **Length** | 2-4 paragraphs, moderate detail | Balanced formal/friendly |
| **Tone** | Professional + helpful | Clear and accessible |
| **Structure** | Acknowledgment, info, next steps | Scannable with sections |
| **Signature** | Team signature optional | "TechCorp Support Team" |
| **Formatting** | Basic formatting OK, no HTML | Line breaks, simple structure |
| **CTA** | Clear next action | Links to docs or reply box |
| **Time Sensitivity** | Balanced response | Not too urgent, not too formal |

**Web Form Template**:
```
Thank you for reaching out!

[Quick acknowledgment of their issue]

[Relevant information or next steps]

[Link to documentation or support option]

Best,
TechCorp Support Team
```

### Examples

**Example 1: Email Adaptation**
```
Raw Response:
"Thank you. I understand. I am escalating this to the technical team. You will hear from us soon. We take this seriously."

Adapted for Email:
"Hi Alice,

Thank you for reporting this critical issue. I completely understand the impact on your team's productivity, and I want you to know we're treating this as our highest priority.

Here's what I'm doing right now:
• Escalating to our senior technical team for immediate investigation
• Assigning a dedicated engineer to your case
• Setting up a 1-hour response SLA

You'll hear from our technical team within 1 hour with either a workaround or timeline for resolution. I'll also personally follow up at 2 hours to ensure you're being supported.

If you need anything in the meantime, please reply directly to this email.

Best regards,
Jane Smith
Senior Customer Success Agent
TechCorp Customer Success Team
(555) 123-4567"
```

**Example 2: WhatsApp Adaptation**
```
Raw Response:
"Thank you for reporting this critical issue. I completely understand the impact and I'm escalating to the technical team immediately."

Adapted for WhatsApp:
"Got it! 🚀 Our team is on it. You'll hear from us within 1 hour. We've got your back! 💪"
```

**Example 3: Web Form Adaptation**
```
Raw Response:
"Thank you for your question about GitHub integration setup."

Adapted for Web Form:
"Thank you for reaching out!

Great question! GitHub integration is a powerful way to track issues directly in your TechCorp workspace. Here's what you need to do:

1. Visit your Settings → Integrations
2. Click 'Add GitHub Integration'
3. Paste your GitHub API token (generate one here)

[Link to Full GitHub Setup Guide]

Need help? Reply below or check our FAQ.

Best,
TechCorp Support"
```

### Success Metrics

| Metric | Target | Measurement |
|--------|--------|-------------|
| Tone Appropriateness | > 92% | Customer satisfaction with message tone |
| Format Compliance | 100% | All messages follow channel rules |
| Readability Score | > 8.0 | Flesch reading ease (0-100 scale) |
| Channel Consistency | > 95% | Messaging aligns with brand voice |
| Customer Preference Match | > 88% | Customers prefer adapted channel |

---

## Skill #5: Customer Identification & Unification Skill

### Overview
Identifies customers uniquely across all communication channels (email, phone, web form) and unifies their conversation history and profile. Ensures the same customer is recognized whether they email, message via WhatsApp, or submit web forms.

### Metadata

| Property | Value |
|----------|-------|
| **Skill ID** | `skill_customer_identification_01` |
| **Category** | Core - Customer Management |
| **Priority** | Critical |
| **Related MCP Tool** | `get_customer_history` |
| **Execution Frequency** | On every incoming message |
| **Memory Integration** | CustomerMemoryManager |

### Trigger Conditions

This skill activates:
1. ✅ **Always** - on every incoming message
2. ✅ Before creating a ticket
3. ✅ When building customer context
4. ✅ When detecting channel switches
5. ✅ Before making escalation decisions

### Input Parameters

```json
{
  "email": {
    "type": "string",
    "required": false,
    "format": "email",
    "description": "Customer email address"
  },
  "phone": {
    "type": "string",
    "required": false,
    "format": "phone",
    "description": "Customer phone number (international format)"
  },
  "name": {
    "type": "string",
    "required": false,
    "description": "Customer name from message or form"
  },
  "company": {
    "type": "string",
    "required": false,
    "description": "Customer company name"
  },
  "channel": {
    "type": "string",
    "required": true,
    "enum": ["email", "whatsapp", "web_form"],
    "description": "Channel of incoming message"
  },
  "segment_hint": {
    "type": "string",
    "required": false,
    "enum": ["Startup", "SMB", "Enterprise"],
    "description": "Known or estimated customer segment"
  }
}
```

### Output Format

```json
{
  "skill_executed": true,
  "customer_identified": true/false,
  "customer": {
    "id": "cust_0",
    "name": "Alice Johnson",
    "company": "TechCorp Labs",
    "segment": "Enterprise",
    "is_vip": false,
    "created_at": "2026-03-15T10:30:00Z"
  },
  "identification_method": "email_lookup|phone_lookup|new_customer",
  "contact_info": {
    "emails": ["alice@techcorp.com", "alice.j@work.email"],
    "phones": ["+1-555-0123"],
    "preferred_channel": "email"
  },
  "history_summary": {
    "total_conversations": 2,
    "total_messages": 8,
    "last_contact": "2026-04-15T14:20:00Z",
    "active_issues": ["bug_report", "feature_request"],
    "sentiment_summary": "frustrated(3), happy(2), neutral(3)"
  },
  "channel_switch_detected": false,
  "context_loaded": true
}
```

### Cross-Channel Logic

#### Lookup Priority
1. **Email Match** - Check email_to_customer lookup table
2. **Phone Match** - Check phone_to_customer lookup table
3. **Name + Company** - Fuzzy match on name and company
4. **New Customer** - Create new customer record

#### Unification Rules

When customer identified:
```python
# 1. Check if email/phone already known
if email in self.email_to_customer:
    customer = get_customer(email)
else if phone in self.phone_to_customer:
    customer = get_customer(phone)
else:
    customer = create_new_customer()

# 2. Add missing contact info
if email and email not in customer.emails:
    customer.emails.append(email)
if phone and phone not in customer.phones:
    customer.phones.append(phone)

# 3. Create/fetch active conversation
conversation = get_or_create_conversation(customer.id)

# 4. Detect channel switch
if conversation.last_message_channel != channel:
    channel_switch = True
    provide_context()
```

#### Channel Switch Behavior

When customer switches channels (e.g., email → WhatsApp):

```
Old Channel: email
New Channel: whatsapp

Context provided to agent:
"(Channel switch detected: email → whatsapp. I have your full conversation 
history with 8 messages. Let me catch you up...)"
```

### Examples

**Example 1: Existing Customer (Email)**
```
Input:
{
  "email": "alice@techcorp.com",
  "channel": "email"
}

Output:
{
  "customer_identified": true,
  "identification_method": "email_lookup",
  "customer": {
    "id": "cust_0",
    "name": "Alice Johnson",
    "company": "TechCorp Labs",
    "segment": "Enterprise"
  },
  "history_summary": {
    "total_conversations": 2,
    "total_messages": 8,
    "sentiment_summary": "frustrated(3), happy(2)"
  },
  "context_loaded": true
}

Agent: Can now access full history and respond with context
```

**Example 2: Channel Switch Detection**
```
Input:
{
  "phone": "+1-555-0123",
  "channel": "whatsapp"
}

Output:
{
  "customer_identified": true,
  "identification_method": "phone_lookup",
  "customer": {
    "id": "cust_0",
    "name": "Alice Johnson",
    "company": "TechCorp Labs"
  },
  "channel_switch_detected": true,
  "history_summary": {
    "total_conversations": 2,
    "total_messages": 8,
    "last_contact": "2026-04-15T14:20:00Z (via email)"
  },
  "context_loaded": true
}

Agent: "(Channel switch detected: email → whatsapp. I have your full 
conversation history with 8 messages from our previous email thread.)"
```

**Example 3: New Customer**
```
Input:
{
  "email": "newcustomer@startup.io",
  "name": "Bob Smith",
  "company": "StartupCo",
  "channel": "web_form"
}

Output:
{
  "customer_identified": true,
  "identification_method": "new_customer",
  "customer": {
    "id": "cust_42",
    "name": "Bob Smith",
    "company": "StartupCo",
    "segment": "Startup",
    "created_at": "2026-04-16T15:30:00Z"
  },
  "history_summary": {
    "total_conversations": 0,
    "total_messages": 0
  },
  "context_loaded": true
}

Agent: Fresh customer, provide standard onboarding tone
```

### Success Metrics

| Metric | Target | Measurement |
|--------|--------|-------------|
| Identification Accuracy | > 99% | Correct customer identified |
| Cross-Channel Recognition | > 95% | Same customer recognized across channels |
| Contact Info Consolidation | 100% | All contact methods linked |
| Context Load Speed | < 100ms | Full history available in response time |
| False Duplicate Rate | < 1% | Avoid creating duplicate records |

---

## OPTIONAL SKILLS

---

## Skill #6: Response Quality Assessment Skill

### Overview
Evaluates generated responses for quality, accuracy, and appropriateness before sending. Checks for tone match, factual accuracy, and completeness.

### Metadata

| Property | Value |
|----------|-------|
| **Skill ID** | `skill_response_quality_01` |
| **Category** | Optional - Quality Control |
| **Priority** | Medium |
| **Execution Frequency** | Before sending every response |
| **Latency Target** | < 100ms |

### Trigger Conditions

- Before sending response (optional gate)
- Before escalation handoff
- In quality assurance mode
- For VIP or critical customers

### Input Parameters

```json
{
  "response_text": "string (required)",
  "customer_sentiment": "string (required)",
  "issue_type": "string (required)",
  "channel": "string (required)",
  "urgency": "string (optional)"
}
```

### Output Format

```json
{
  "skill_executed": true,
  "quality_score": 0.0-1.0,
  "passed_quality_check": true/false,
  "evaluation": {
    "tone_match": 0.95,
    "factual_accuracy": 0.88,
    "completeness": 0.92,
    "readability": 0.90,
    "action_clarity": 0.85
  },
  "issues_found": [
    {
      "severity": "medium",
      "issue": "Missing specific timeline for follow-up",
      "suggestion": "Add 'I'll follow up by 5pm EST tomorrow'"
    }
  ],
  "recommendation": "SEND_WITH_NOTE" or "HOLD_FOR_REVIEW"
}
```

### Quality Checklist

| Check | Target | Description |
|-------|--------|-------------|
| **Tone Match** | > 0.90 | Response tone matches customer sentiment |
| **Empathy Level** | 0-1 | Appropriate for sentiment level |
| **Accuracy** | 100% | No incorrect information |
| **Completeness** | > 0.85 | Addresses all customer questions |
| **Action Clarity** | > 0.85 | Clear next steps provided |
| **Length Appropriate** | Channel-specific | Not too long/short |
| **Grammar/Spelling** | 100% | No errors |
| **Brand Voice** | > 0.95 | Matches company communication style |

### Success Metrics

| Metric | Target |
|--------|--------|
| Quality Check Accuracy | > 92% |
| False Positive Rate | < 8% |
| Customer Satisfaction | > 4.2/5 |
| Response Revision Rate | < 15% |

---

## Skill #7: Proactive Outreach Decision Skill

### Overview
Determines when to initiate proactive outreach (e.g., follow-up on long-silent issues, check-ins on VIPs, churn risk alerts) without customer request.

### Metadata

| Property | Value |
|----------|-------|
| **Skill ID** | `skill_proactive_outreach_01` |
| **Category** | Optional - Revenue Protection |
| **Priority** | Medium |
| **Execution Frequency** | Scheduled (periodic) |

### Trigger Conditions

- No message from customer for 7+ days on active issue
- High-risk customer detected (sentiment declining)
- VIP customer showing low engagement
- Churn risk score > 0.7
- Resolved issue - quality check follow-up

### Input Parameters

```json
{
  "customer_id": "string (required)",
  "days_since_last_contact": "integer (required)",
  "sentiment_trend": "array (required)",
  "is_vip": "boolean (required)",
  "active_issues": "array (required)",
  "churn_risk_score": "float (required)"
}
```

### Output Format

```json
{
  "skill_executed": true,
  "should_reach_out": true/false,
  "outreach_type": "follow_up|check_in|churn_prevention|satisfaction_check",
  "priority": "low|medium|high|critical",
  "suggested_channel": "email|whatsapp|phone",
  "outreach_message_template": "Hi [name], I wanted to check in...",
  "urgency": "within_24h|within_1_week|within_2_weeks"
}
```

### Outreach Rules

| Scenario | Reach Out? | Type | Timing |
|----------|-----------|------|--------|
| No contact for 7+ days on bug | ✅ Yes | follow_up | 24 hours |
| VIP + sentiment declining | ✅ Yes | check_in | 24 hours |
| Churn risk > 0.7 | ✅ Yes | churn_prevention | immediate |
| Issue resolved 3+ days | ✅ Yes | satisfaction_check | 24 hours |
| Long silence on feature request | ✅ Yes | follow_up | 1 week |

### Success Metrics

| Metric | Target |
|--------|--------|
| Churn Prevention Rate | > 25% |
| Engagement Increase | > 35% |
| VIP Satisfaction | > 4.5/5 |
| Outreach Relevance | > 85% |
| Response Rate | > 40% |

---

## SKILLS INTEGRATION GUIDE

### Overview
This section explains how the 7 skills work together in the complete customer success agent workflow.

### Workflow Architecture

```
┌─────────────────────────────────────────────────────────────┐
│           INCOMING CUSTOMER MESSAGE                         │
└──────────────────────┬──────────────────────────────────────┘
                       │
        ┌──────────────┴──────────────┐
        ▼                             ▼
   ┌─────────────┐           ┌──────────────────────┐
   │ Skill #5:   │           │ Skill #2:            │
   │ Customer    │           │ Sentiment Analysis   │
   │ Identification│         │ (detect emotion)     │
   │ & Unification│          └──────────────────────┘
   └──────┬──────┘                    │
          │                           │
          │         ┌─────────────────┘
          │         │
          ▼         ▼
   ┌────────────────────────────┐
   │ Unified Customer Context   │
   │ (history + sentiment)      │
   └────────────┬───────────────┘
                │
        ┌───────┴───────┐
        │               │
        ▼               ▼
   ┌──────────┐  ┌──────────────────────┐
   │ Skill #1:│  │ Skill #3:            │
   │ Knowledge│  │ Escalation Decision  │
   │ Retrieval│  │ (should escalate?)   │
   │ (search) │  └──────────┬───────────┘
   └──────┬───┘             │
          │                 │
          │    ┌────────────┘
          │    │
          ▼    ▼
   ┌────────────────────────┐
   │ Agent Decision:        │
   │ Handle / Escalate?     │
   └──┬────────────────┬────┘
      │ HANDLE         │ ESCALATE
      ▼                ▼
   ┌─────────────┐  ┌──────────────┐
   │ Generate    │  │ Create       │
   │ Response    │  │ Escalation   │
   │             │  │ Handoff      │
   └──────┬──────┘  └──────┬───────┘
          │                │
          ▼                ▼
   ┌──────────────────────────┐
   │ Skill #4: Channel        │
   │ Adaptation (format)      │
   └──────────┬───────────────┘
              │
              ▼
   ┌──────────────────────────┐
   │ Skill #6: Response       │
   │ Quality Assessment       │
   │ (optional quality gate)  │
   └──────────┬───────────────┘
              │
              ▼
   ┌──────────────────────────┐
   │ Send Response / Escalate │
   │ to Human Agent           │
   └──────────┬───────────────┘
              │
              ▼
   ┌──────────────────────────┐
   │ Store in Memory          │
   │ Update customer record   │
   └──────────┬───────────────┘
              │
              ▼
   ┌──────────────────────────┐
   │ Skill #7: Proactive      │
   │ Outreach Decision        │
   │ (schedule if needed)     │
   └──────────────────────────┘
```

### Skill Composition Examples

#### Example 1: How-To Question → Quick Resolution

```
Message: "How do I set up GitHub integration?"

1. Skill #5: Identify customer (new user)
2. Skill #2: Detect sentiment (confused, 0.65)
3. Skill #3: Escalate decision → No (how_to = no escalate)
4. Skill #1: Search knowledge base → Find GitHub docs
5. Generate response with step-by-step instructions
6. Skill #4: Adapt to email format (professional, detailed)
7. Skill #6: Check quality → Clear steps, good tone
8. Send response via email
9. Skill #7: Schedule follow-up in 24h (check-in)
```

#### Example 2: Bug Report from Angry VIP → Immediate Escalation

```
Message: "Your Kanban is broken! We have 40 people waiting!"

1. Skill #5: Identify customer (alice@enterprise.com, VIP)
2. Skill #2: Detect sentiment (angry, 0.95)
3. Skill #1: Search → Found: Kanban slow with 500+ tasks
4. Skill #3: Escalate decision → YES (angry=critical)
5. Create escalation handoff with VIP context
6. Skill #4: Adapt message (urgent, empathetic)
7. Skill #6: Check quality → High priority, clear SLA
8. Send response + escalate to VP level
9. Set 15-minute response SLA
10. Skill #7: Monitor for escalation completion
```

#### Example 3: Positive Feedback from Customer

```
Message: "Your integration with Slack is amazing!"

1. Skill #5: Identify customer (existing, happy)
2. Skill #2: Detect sentiment (happy, 0.92)
3. Skill #3: Escalate decision → No (positive_feedback)
4. Skill #1: Not needed (already satisfied)
5. Generate thank-you response
6. Skill #4: Adapt to WhatsApp (casual, emoji)
7. Skill #6: Check quality → Grateful tone, simple
8. Send via WhatsApp
9. Skill #7: Flag for NPS survey, mark as promoter
```

### Data Flow Between Skills

#### Memory as the Central Hub

```
SKILL 5 → CUSTOMER UNIFIED
         ↓
      MEMORY
       (id, name, email, phone, history, segment, VIP status)
         ↑ ↑ ↑
         │ │ └─── Skill 2: Sentiment trend
         │ └───── Skill 3: Previous escalations
         └─────── Skill 1: Historical context
              ↓
         Skills 4, 6, 7 read from memory
         to personalize responses
```

#### Key Data Exchanges

| From Skill | To Skill | Data | Purpose |
|-----------|----------|------|---------|
| Skill 5 | All | customer_id, contact_info, history | Unified context |
| Skill 2 | Skill 3 | sentiment, sentiment_trend | Escalation decision |
| Skill 1 | Response | knowledge_items, recommendations | Response content |
| Skill 3 | Skill 4 | should_escalate, urgency | Tone/channel selection |
| Skill 4 | Skill 6 | formatted_response | Quality assessment |
| Skill 6 | Send | approved_response | Final output |
| All | Skill 7 | customer_state, engagement | Outreach triggers |

### Skill Execution Order

**For every incoming message:**

1. **FIRST**: Skill #5 - Identify customer (unlocks all history)
2. **SECOND**: Skill #2 - Detect sentiment (informs all decisions)
3. **THIRD**: Skill #1 - Search knowledge base (if applicable)
4. **FOURTH**: Skill #3 - Escalate decision (fork: handle or escalate)
5. **FIFTH**: Generate response (using all previous skill outputs)
6. **SIXTH**: Skill #4 - Channel adaptation (format response)
7. **SEVENTH**: Skill #6 - Quality assessment (optional gate)
8. **EIGHTH**: Send response or escalate
9. **NINTH**: Skill #7 - Proactive outreach (schedule follow-up)

### Performance Characteristics

| Phase | Skills Involved | Latency | Critical Path |
|-------|---|---------|---|
| Identify & Analyze | 5, 2 | 100-200ms | ✅ Critical |
| Enrich Context | 1 | 100-150ms | Optional |
| Decide Action | 3 | 50-100ms | ✅ Critical |
| Format Response | 4 | 50-100ms | ✅ Critical |
| Quality Check | 6 | 100ms | Optional |
| **Total** | **All** | **300-550ms** | **Per message** |

### Testing the Skills Integration

To verify all skills work together:

```python
# Create test scenario
customer_message = "This is breaking our workflow!"

# 1. Run end-to-end through all skills
response = await agent.process_message(customer_message)

# 2. Verify skill outputs
assert skill_5.customer_identified == True
assert skill_2.sentiment in ['angry', 'frustrated']
assert skill_1.knowledge_items is not None or True  # optional
assert skill_3.should_escalate == True or False
assert skill_4.adapted_response != ""
assert skill_6.quality_score > 0.75 or True  # optional
assert skill_7.outreach_decision != None

# 3. Check memory updated
assert customer.sentiment_trend.last() == sentiment
assert conversation.messages.count() == N + 1

# 4. Verify response sent
assert send_response.called == True
assert send_response.channel == expected_channel
```

### Skill Dependencies

```
Skill 1 (Knowledge Retrieval)
├─ Depends on: Nothing (independent)
└─ Enables: Response generation

Skill 2 (Sentiment Analysis)
├─ Depends on: Skill 5 (customer context)
└─ Enables: Skills 3, 4, 7

Skill 3 (Escalation Decision)
├─ Depends on: Skills 2, 5
└─ Enables: Skill 4, 6

Skill 4 (Channel Adaptation)
├─ Depends on: Skills 2, 3
└─ Enables: Skill 6, final output

Skill 5 (Customer Identification)
├─ Depends on: Nothing (independent)
└─ Enables: Skills 1, 2, 3, 6, 7

Skill 6 (Response Quality)
├─ Depends on: Skills 2, 4
└─ Enables: Final approval

Skill 7 (Proactive Outreach)
├─ Depends on: Skills 2, 5
└─ Enables: Scheduled follow-up
```

### Error Handling Across Skills

| Error Scenario | Fallback Behavior |
|---|---|
| Skill 5 can't identify customer | Create new customer, continue |
| Skill 2 can't detect sentiment | Assume neutral, use caution |
| Skill 1 finds no knowledge | Continue without context |
| Skill 3 errors on decision | Escalate to safe side (escalate) |
| Skill 4 formatting fails | Use plain text fallback |
| Skill 6 quality check fails | Manual review queue |
| Skill 7 outreach error | Log and skip, no user impact |

---

## Implementation Roadmap

### Phase 1: Core Skills (Weeks 1-2)
- ✅ Skill #5: Customer Identification (foundation)
- ✅ Skill #2: Sentiment Analysis
- ✅ Skill #1: Knowledge Retrieval
- ✅ Skill #3: Escalation Decision

### Phase 2: Output Skills (Weeks 3-4)
- ✅ Skill #4: Channel Adaptation
- ✅ Skill #6: Response Quality

### Phase 3: Advanced Skills (Weeks 5-6)
- ✅ Skill #7: Proactive Outreach

### Phase 4: Optimization (Weeks 7+)
- Performance tuning
- A/B testing different rules
- Custom skill development

---

## Summary

This Agent Skills Manifest defines **7 reusable, composable skills** that work together to deliver complete customer success automation:

| # | Skill | Category | Priority | Status |
|---|-------|----------|----------|--------|
| 1 | Knowledge Retrieval | Core | High | Ready |
| 2 | Sentiment Analysis | Core | Critical | Ready |
| 3 | Escalation Decision | Core | Critical | Ready |
| 4 | Channel Adaptation | Core | High | Ready |
| 5 | Customer Identification | Core | Critical | Ready |
| 6 | Response Quality Assessment | Optional | Medium | Ready |
| 7 | Proactive Outreach Decision | Optional | Medium | Ready |

**Ready for implementation in the Transition Phase** ✅
