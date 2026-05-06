# Transition Plan: Incubation to Production
## Code Mapping & Refactoring Strategy

**Document Version**: 1.0  
**Date**: 2026-04-16  
**Phase**: Transition Phase (Exercises 2.1 - 2.5)  
**Status**: Ready for Implementation

---

## Executive Summary

This document maps the incubation phase code to production code and outlines the refactoring strategy for moving from a prototype to a production-grade system.

**Key Goals**:
1. Reuse 100% of core logic (memory, core loop, skills)
2. Add production infrastructure (database, APIs, deployment)
3. Integrate with Claude API for intelligent responses
4. Connect real communication channels (email, WhatsApp)
5. Deploy to Kubernetes with proper scaling

**Timeline**: 5 weeks (1 week per exercise)

---

## PART 1: Incubation Code Inventory

### Current Code Base

```
customer-success-fte/
├── src/agent/
│   ├── memory.py                (641 lines - REUSE AS-IS)
│   └── core_loop.py             (1109 lines - REUSE AS-IS)
├── src/mcp_server.py            (1010 lines - REFACTOR)
├── specs/
│   ├── agent_skills.md          (1470 lines - REFERENCE)
│   └── MCP_SERVER_SUMMARY.md    (749 lines - REFERENCE)
├── context/
│   ├── product-docs.md          (REUSE AS-IS)
│   ├── escalation-rules.md      (REUSE AS-IS)
│   ├── brand-voice.md           (REUSE AS-IS)
│   └── company-profile.md       (REUSE AS-IS)
└── tests/
    └── test_results.log         (REFERENCE)
```

**Total Lines of Reusable Code**: 2,750 lines
**Total Lines of Reference Docs**: 2,219 lines

---

## PART 2: Code Reuse Matrix

### Tier 1: Direct Reuse (No Changes Required)

| Component | Location | Lines | Usage | Notes |
|-----------|----------|-------|-------|-------|
| CustomerMemory | memory.py | 50 | Data class - use as-is | 100% compatible |
| ConversationState | memory.py | 40 | Data class - use as-is | 100% compatible |
| CustomerMemoryManager | memory.py | 551 | Wrapper for in-memory operations | Will add DB backend later |
| SentimentDetector | core_loop.py | 65 | Sentiment detection - no changes needed | Proven keyword matching |
| IssueClassifier | core_loop.py | 85 | Issue classification - no changes needed | 7 types all tested |
| EscalationDecider | core_loop.py | 50 | Rule-based routing - no changes needed | 8 rules all validated |
| ProductDocSearcher | core_loop.py | 45 | KB search - no changes needed | Simple keyword matching |
| ResponseGenerator | core_loop.py | 140 | Template-based responses - can enhance | Will add Claude API option |
| HandoffGenerator | core_loop.py | 60 | Escalation handoff creation - no changes | Well-tested format |
| ContextLoader | core_loop.py | 110 | Load context files - no changes | Works perfectly |
| CustomerSuccessAgent | core_loop.py | 200 | Main orchestrator - REFACTOR | Add Claude integration |

**Tier 1 Total**: 1,796 lines (can use 100% as-is)

### Tier 2: Minor Refactoring

| Component | Location | Changes Needed | Impact | Priority |
|-----------|----------|---|---|---|
| MCPServer | mcp_server.py | Separate into individual tools | Split into 7 modules | High |
| Tool implementations | mcp_server.py | Add database calls | Replace in-memory with DB | High |
| Message handling | mcp_server.py | Add queue integration | Add Celery/Redis | High |
| Response sending | mcp_server.py | Add channel APIs | Integrate Twilio, Sendgrid | Medium |

**Tier 2 Total**: 1,010 lines (refactor and enhance)

### Tier 3: New Development

| Component | Location | Purpose | Complexity | Priority |
|-----------|----------|---------|-----------|---|
| Database layer | database/ | ORM + migrations | Medium | High |
| API server | api/ | FastAPI endpoints | Medium | High |
| Channel integrations | channels/ | Email, WhatsApp, Web | Medium | Medium |
| Message queue | workers/ | Celery workers | Medium | Medium |
| Authentication | api/ | Auth layer | Low | Medium |
| Monitoring | api/ | Metrics + alerting | Low | Low |
| Kubernetes | k8s/ | Deployment | Low | Low |

**Tier 3 Total**: 2,000+ new lines

---

## PART 3: Exercise-by-Exercise Mapping

### Exercise 2.1: Claude API Integration

**Goal**: Replace local logic with Claude API for better intelligence

#### What Gets Refactored

1. **ResponseGenerator** (current location: core_loop.py)
   ```python
   # Current: Uses template-based responses
   response = ResponseGenerator.generate(issue_type, sentiment, channel, name)
   
   # New: Use Claude for response generation
   response = await claude_response_generator(context, channel)
   ```
   **Changes**: ~30 lines
   **New File**: `src/agent/claude_integration.py` (100+ lines)

2. **SentimentDetector** (current location: core_loop.py)
   ```python
   # Current: Keyword-based detection
   sentiment, conf = SentimentDetector.detect(message)
   
   # New: Use Claude for backup detection
   sentiment, conf = await claude_sentiment_detector(message) or fallback
   ```
   **Changes**: ~10 lines
   **Note**: Keep local for speed, use Claude for accuracy

3. **CustomerSuccessAgent** (current location: core_loop.py)
   ```python
   # Current: Process with local logic only
   response = agent.process_message(message)
   
   # New: Process with Claude API
   response = await agent.process_message_with_claude(message)
   ```
   **Changes**: ~50 lines
   **New File**: `src/agent/claude_agent.py` (150+ lines)

#### New Files Created

- `src/agent/claude_integration.py` - Claude API wrapper
- `src/agent/claude_agent.py` - Claude-enhanced agent
- `production/api/chat_handler.py` - API chat endpoint
- `specs/claude-integration-guide.md` - Documentation

#### File Locations

```
MOVE/REFACTOR FROM:
├── src/agent/core_loop.py (lines 419-474: ResponseGenerator)
└── src/agent/core_loop.py (lines 150-215: SentimentDetector)

CREATE IN:
├── src/agent/claude_integration.py (NEW)
├── src/agent/claude_agent.py (NEW)
└── production/api/chat_handler.py (NEW)

REFERENCE:
└── specs/agent_skills.md (use skill descriptions)
```

#### Incubation Code Carried Forward

```python
# KEEP AS-IS (no changes needed)
from src.agent.memory import CustomerMemoryManager, ConversationState
from src.agent.core_loop import (
    SentimentDetector,  # Keep as fallback
    IssueClassifier,    # Keep as-is
    EscalationDecider,  # Keep as-is
    ProductDocSearcher, # Keep as-is
)
```

---

### Exercise 2.2: Continuous Message Loop

**Goal**: Build message processing pipeline with queue

#### What Gets Refactored

1. **mcp_server.py** → Split into individual tools
   ```python
   # Current: All 7 tools in one class
   mcp = MCPServer()
   
   # New: Separate microservices
   from production.api.tools import SearchKB, CreateTicket, etc.
   ```
   **Changes**: Modularize 7 tools into separate files

2. **Message handling** → Add queue
   ```python
   # Current: Synchronous message processing
   response = agent.process_message(message)
   
   # New: Async queue processing
   await message_queue.put(message)
   task = await worker.process_message(message)
   ```
   **Changes**: Add Celery/Redis integration

#### New Files Created

- `production/api/message_handler.py` - Main message router
- `production/workers/message_processor.py` - Queue worker
- `production/workers/escalation_worker.py` - Escalation handler
- `production/api/tools/knowledge_search.py` - Tool 1
- `production/api/tools/ticket_creator.py` - Tool 2
- `production/api/tools/customer_history.py` - Tool 3
- `production/api/tools/escalation_handler.py` - Tool 4
- `production/api/tools/response_sender.py` - Tool 5
- `production/api/tools/sentiment_analyzer.py` - Tool 6
- `production/api/tools/summary_generator.py` - Tool 7

#### Incubation Code Carried Forward

```python
# KEEP ALL FROM EXERCISE 2.1 PLUS:
from src.agent.memory import CustomerMemoryManager
from src.agent.core_loop import (
    SentimentDetector,
    IssueClassifier,
    EscalationDecider,
    ProductDocSearcher,
)
from src.mcp_server import MCPServer  # Extract and refactor
```

---

### Exercise 2.3: Database Persistence

**Goal**: Move from in-memory to PostgreSQL with proper schema

#### What Gets Refactored

1. **CustomerMemoryManager** → Add DB backend
   ```python
   # Current: In-memory storage only
   self.customers: Dict[str, CustomerMemory] = {}
   
   # New: Database-backed storage
   self.db = AsyncSessionLocal()
   customers = await db.query(Customer).all()
   ```
   **Changes**: Wrap with async DB calls

2. **Conversation storage** → Persist to DB
   ```python
   # Current: In-memory conversations
   self.conversations[conv_id] = conversation_state
   
   # New: DB persistent storage
   await db.add(ConversationDB(conversation_id, ...))
   await db.commit()
   ```
   **Changes**: Add ORM mapping

#### New Files Created

- `production/database/models.py` - SQLAlchemy models
- `production/database/schemas.py` - Pydantic schemas
- `production/database/queries.py` - Query helpers
- `production/database/migrations/001_initial_schema.sql` - Schema
- `src/agent/memory_db.py` - DB-backed memory manager
- `specs/database-schema.md` - Schema documentation

#### Database Schema (Preview)

```sql
-- From transition-checklist.md identified requirements

CREATE TABLE customers (
  id SERIAL PRIMARY KEY,
  customer_id VARCHAR(50) UNIQUE NOT NULL,
  name VARCHAR(255),
  company VARCHAR(255),
  segment VARCHAR(50),
  is_vip BOOLEAN DEFAULT false,
  created_at TIMESTAMP DEFAULT NOW(),
  updated_at TIMESTAMP DEFAULT NOW()
);

CREATE TABLE customer_emails (
  id SERIAL PRIMARY KEY,
  customer_id VARCHAR(50) REFERENCES customers(customer_id),
  email VARCHAR(255) UNIQUE,
  is_primary BOOLEAN DEFAULT false
);

CREATE TABLE customer_phones (
  id SERIAL PRIMARY KEY,
  customer_id VARCHAR(50) REFERENCES customers(customer_id),
  phone VARCHAR(20) UNIQUE
);

CREATE TABLE conversations (
  id SERIAL PRIMARY KEY,
  conversation_id VARCHAR(50) UNIQUE NOT NULL,
  customer_id VARCHAR(50) REFERENCES customers(customer_id),
  status VARCHAR(50) DEFAULT 'open',
  created_at TIMESTAMP DEFAULT NOW(),
  updated_at TIMESTAMP DEFAULT NOW()
);

CREATE TABLE messages (
  id SERIAL PRIMARY KEY,
  conversation_id VARCHAR(50) REFERENCES conversations(conversation_id),
  content TEXT,
  channel VARCHAR(50),
  sentiment VARCHAR(50),
  issue_type VARCHAR(50),
  from_customer BOOLEAN,
  timestamp TIMESTAMP DEFAULT NOW()
);

CREATE TABLE escalations (
  id SERIAL PRIMARY KEY,
  ticket_id VARCHAR(50),
  escalation_level VARCHAR(50),
  assigned_to VARCHAR(255),
  sla_expires_at TIMESTAMP,
  created_at TIMESTAMP DEFAULT NOW()
);
```

#### Incubation Code Carried Forward

```python
# KEEP LOGIC, ADD DB LAYER
from src.agent.memory import CustomerMemory, ConversationState
from production.database.models import Customer, Conversation, Message

# New wrapper
class DatabaseMemoryManager(CustomerMemoryManager):
    def __init__(self, db_session):
        self.db = db_session
        # Implement async DB operations
```

---

### Exercise 2.4: Channel Integrations

**Goal**: Connect real email and WhatsApp APIs

#### What Gets Refactored

1. **send_response** → Real channel APIs
   ```python
   # Current: Mock response sending
   await mcp.send_response(ticket_id, message, channel)
   
   # New: Real email/WhatsApp sending
   if channel == "email":
       await email_service.send(to=customer.email, body=message)
   elif channel == "whatsapp":
       await whatsapp_service.send(to=customer.phone, body=message)
   ```
   **Changes**: Add real API calls

2. **Message receiving** → Webhooks
   ```python
   # Current: No input handling
   
   # New: Webhook handlers
   @app.post("/webhooks/email/incoming")
   async def handle_email_webhook(event: EmailEvent):
       await message_queue.put(Message.from_email(event))
   
   @app.post("/webhooks/whatsapp/incoming")
   async def handle_whatsapp_webhook(event: WhatsAppEvent):
       await message_queue.put(Message.from_whatsapp(event))
   ```
   **Changes**: Add webhook endpoints

#### New Files Created

- `production/channels/email_service.py` - Email integration
- `production/channels/whatsapp_service.py` - WhatsApp integration
- `production/channels/web_service.py` - Web form handler
- `production/api/webhooks.py` - Webhook endpoints
- `specs/channel-integration-guide.md` - Documentation

#### Channel Integration Details

**Email (Sendgrid)**:
```python
from production.channels.email_service import EmailService

email = EmailService(sendgrid_api_key)
await email.send(
    to=customer.email,
    subject="Re: Your support request",
    body=formatted_response
)

# Webhook to receive:
@app.post("/webhooks/sendgrid/incoming")
async def handle_email_inbound(event: InboundEmailEvent):
    # Parse and route to message processor
```

**WhatsApp (Twilio)**:
```python
from production.channels.whatsapp_service import WhatsAppService

whatsapp = WhatsAppService(twilio_account_sid, twilio_auth_token)
await whatsapp.send(
    to=f"+{customer.phone}",
    message=formatted_response
)

# Webhook to receive:
@app.post("/webhooks/twilio/incoming")
async def handle_whatsapp_message(event: WhatsAppInboundEvent):
    # Parse and route to message processor
```

---

### Exercise 2.5: Production Deployment

**Goal**: Deploy to Kubernetes with proper scaling and monitoring

#### What Gets Created

1. **Docker containerization**
   ```dockerfile
   # Dockerfile already created in production/
   # Uses requirements.txt from Exercise 2.1+
   ```

2. **Kubernetes manifests**
   ```yaml
   # production/k8s/deployment.yaml
   # production/k8s/service.yaml
   # production/k8s/ingress.yaml
   # production/k8s/postgres.yaml
   # production/k8s/redis.yaml
   ```

3. **Configuration & Secrets**
   ```yaml
   # production/k8s/configmap.yaml
   # production/k8s/secrets.yaml
   ```

4. **Monitoring & Observability**
   ```python
   # production/api/metrics.py - Prometheus metrics
   # production/api/logging.py - Structured logging
   # production/api/health.py - Health check endpoints
   ```

#### Deployment Architecture

```
┌──────────────────────────────────────────────────┐
│            Kubernetes Cluster                    │
├──────────────────────────────────────────────────┤
│                                                  │
│  ┌─────────────┐    ┌─────────────┐            │
│  │ Agent API   │    │ Message     │            │
│  │ (FastAPI)   │───→│ Queue       │            │
│  │ (3 replicas)│    │ (Redis)     │            │
│  └─────────────┘    └─────────────┘            │
│        ↓                    ↓                    │
│  ┌─────────────┐    ┌─────────────┐            │
│  │ PostgreSQL  │    │ Celery      │            │
│  │ Database    │    │ Workers (5) │            │
│  └─────────────┘    └─────────────┘            │
│                                                  │
│  ┌─────────────────────────────────────────┐  │
│  │ Monitoring (Prometheus + Grafana)       │  │
│  │ Logging (ELK or CloudWatch)             │  │
│  │ Alerting (PagerDuty)                    │  │
│  └─────────────────────────────────────────┘  │
│                                                  │
└──────────────────────────────────────────────────┘
         ↓                            ↓
   Sendgrid API               Twilio WhatsApp API
   (Email)                    (WhatsApp Messages)
```

#### New Files Created

- `production/k8s/deployment.yaml` - API deployment
- `production/k8s/service.yaml` - API service
- `production/k8s/worker-deployment.yaml` - Worker deployment
- `production/k8s/postgres.yaml` - Database deployment
- `production/k8s/redis.yaml` - Redis deployment
- `production/k8s/configmap.yaml` - Configuration
- `production/k8s/secrets.yaml` - Secrets (encrypted)
- `production/api/metrics.py` - Prometheus metrics
- `production/api/logging.py` - Structured logging
- `production/api/health.py` - Health checks
- `.github/workflows/deploy.yaml` - CI/CD pipeline
- `specs/deployment-guide.md` - Deployment documentation

---

## PART 4: Refactoring Priority

### Phase 1: Critical (Must Do)

| Task | Exercise | Time | Impact | Dependencies |
|------|----------|------|--------|---|
| Claude API integration | 2.1 | 1 week | High | None |
| Message queue setup | 2.2 | 1 week | High | 2.1 |
| Database persistence | 2.3 | 1 week | High | 2.2 |
| Channel APIs | 2.4 | 1 week | High | 2.3 |
| Kubernetes deployment | 2.5 | 1 week | High | 2.4 |

**Total Time**: 5 weeks (1 per exercise)

### Phase 2: Important (Should Do)

| Task | When | Impact |
|------|------|--------|
| Authentication layer | After 2.5 | Medium |
| Rate limiting | After 2.5 | Medium |
| Audit logging | After 2.5 | Medium |
| Metrics dashboard | After 2.5 | Low |

### Phase 3: Nice to Have (Could Do)

| Task | When | Impact |
|------|------|--------|
| Performance optimization | Later | Low |
| Advanced analytics | Later | Low |
| Custom skills | Later | Low |
| Multi-tenant support | Later | Low |

---

## PART 5: Code Migration Checklist

### Pre-Migration (Before Exercise 2.1)

- [x] Incubation code is clean and well-documented
- [x] All tests passing
- [x] All MCP tools functional
- [x] All skills specified
- [ ] Create new production/ directory (DONE)
- [ ] Set up folder structure (DONE)
- [ ] Create requirements.txt (DONE)
- [ ] Create Docker files (DONE)

### Per Exercise Migration

#### Exercise 2.1: Claude API Integration
- [ ] Copy incubation code to production/
- [ ] Create Claude wrapper classes
- [ ] Update agent to use Claude
- [ ] Write integration tests
- [ ] Document Claude integration

#### Exercise 2.2: Message Loop
- [ ] Split mcp_server.py into 7 tools
- [ ] Set up message queue (Redis)
- [ ] Create queue workers (Celery)
- [ ] Build message router
- [ ] Test end-to-end message flow

#### Exercise 2.3: Database
- [ ] Create database models
- [ ] Write Alembic migrations
- [ ] Implement database queries
- [ ] Migrate in-memory code to DB
- [ ] Test with real database

#### Exercise 2.4: Channels
- [ ] Implement Sendgrid integration
- [ ] Implement Twilio integration
- [ ] Create webhook handlers
- [ ] Test email/WhatsApp sending
- [ ] Test incoming message handling

#### Exercise 2.5: Deployment
- [ ] Build Docker image
- [ ] Create K8s manifests
- [ ] Set up monitoring
- [ ] Configure logging
- [ ] Deploy to staging, then production

---

## PART 6: Code Reuse Summary

### What Stays 100% As-Is

```
Lines of code that require ZERO changes:
- memory.py (641 lines)
  ├─ CustomerMemory dataclass: 50 lines
  ├─ ConversationState dataclass: 40 lines
  └─ Memory lookup methods: 551 lines (wrapper only, logic unchanged)

- core_loop.py sentiment/classification (250 lines)
  ├─ SentimentDetector: 65 lines
  ├─ IssueClassifier: 85 lines
  └─ EscalationDecider: 50 lines + ProductDocSearcher: 45 lines

TOTAL: 891 lines (100% reusable as-is)
```

### What Gets Refactored

```
Lines requiring REFACTORING (not rewrite):
- mcp_server.py (1010 lines)
  └─ Split into 7 separate tool modules (same logic, new structure)

- core_loop.py (100+ lines)
  └─ ResponseGenerator, HandoffGenerator (enhance with Claude, keep logic)

TOTAL: 1010+ lines (refactor, don't rewrite)
```

### What Gets Added

```
NEW lines for production:
- Database layer: 200+ lines
- API server: 300+ lines
- Channel integrations: 200+ lines
- Workers: 200+ lines
- Configuration: 100+ lines
- Monitoring: 150+ lines
- Kubernetes: 200+ lines
- Tests: 300+ lines

TOTAL: 1650+ new lines
```

**Grand Total for Production**:
- Reused: 891 lines
- Refactored: 1010 lines
- New: 1650+ lines
- **Total Production Code**: 3,551+ lines

---

## PART 7: Dependencies & Order

### Critical Path

```
Incubation Complete
       ↓
Exercise 2.1: Claude API
       ↓
Exercise 2.2: Message Queue
       ↓
Exercise 2.3: Database
       ↓
Exercise 2.4: Channels
       ↓
Exercise 2.5: Deployment
       ↓
Production Ready
```

**No parallel work possible** - each exercise builds on previous

---

## PART 8: Risk Mitigation

### High Risk Areas

| Area | Risk | Mitigation |
|------|------|-----------|
| Database migration | Data loss | Careful migration scripts, backup before each exercise |
| Channel APIs | Integration failure | Mock APIs for testing, staged rollout |
| Performance | Latency increase with DB | Database indexing, caching layer (Redis) |
| Scaling | Concurrent message handling | Queue workers, proper async patterns |

### Testing Strategy

```
Per exercise:
1. Unit tests for new code
2. Integration tests with incubation code
3. End-to-end scenario testing
4. Performance baseline testing
5. Staging deployment before production

Continuous:
1. CI/CD pipeline on every commit
2. Automated test suite
3. Monitoring & alerting
4. Rollback procedures
```

---

## PART 9: Success Criteria

### Per Exercise

| Exercise | Success Criteria |
|----------|---|
| 2.1 | Claude API responds to customer messages intelligently |
| 2.2 | Message queue processes 100+ messages/minute |
| 2.3 | Database stores and retrieves customer data correctly |
| 2.4 | Real email/WhatsApp messages sent and received |
| 2.5 | System deployed to Kubernetes, scales to 3+ replicas |

### Overall

- ✅ All incubation code working in production
- ✅ All 7 MCP tools functional with database
- ✅ Customer interactions through all channels
- ✅ Intelligent responses using Claude API
- ✅ Automated escalation to humans
- ✅ Monitoring and alerting in place
- ✅ Zero-downtime deployment capability
- ✅ Scales to 100k+ customers

---

## PART 10: Timeline

```
Week 1: Exercise 2.1 - Claude API Integration
Week 2: Exercise 2.2 - Message Loop & Queue
Week 3: Exercise 2.3 - Database Persistence
Week 4: Exercise 2.4 - Channel Integrations
Week 5: Exercise 2.5 - Production Deployment

Month 2+: Optimization, scaling, advanced features
```

---

## Sign-Off

**Incubation Phase**: ✅ COMPLETE  
**Transition Plan**: ✅ READY  
**Production Development**: Ready to begin with Exercise 2.1

**Prepared By**: Agent Factory Director  
**Date**: 2026-04-16  
**Status**: Awaiting confirmation to proceed
