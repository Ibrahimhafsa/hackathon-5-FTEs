# TechCorp Customer Success 24/7 AI Employee

[![Version](https://img.shields.io/badge/version-2.5.0-blue.svg)](https://github.com/techcorp/customer-success-fte)
[![Status](https://img.shields.io/badge/status-production--ready-brightgreen.svg)](./docs/status.md)

**An enterprise-grade, multi-channel AI customer support agent that operates 24/7.**

The TechCorp Customer Success FTE (Full-Time Employee) is a production-ready AI system that handles customer inquiries across multiple channels (Email, WhatsApp, Web Forms) using Claude AI. It features intelligent message processing, automated escalations, and comprehensive observability.

---

## 📋 Quick Navigation

- [Features](#features) | [Architecture](#architecture) | [Quick Start](#quick-start)
- [Setup](#environment-setup) | [Running](#running-the-system) | [Testing](#testing)
- [API Docs](#api-documentation) | [Monitoring](#monitoring--debugging) | [Troubleshooting](#troubleshooting)

---

## ✨ Features

### 🤖 AI-Powered Customer Support
- **Claude AI Integration:** Anthropic's Claude model for intelligent responses
- **Multi-Channel Support:** Email (Gmail), WhatsApp (Twilio), Web Forms
- **Smart Processing:** Sentiment analysis, issue categorization, escalation handling
- **24/7 Operation:** Continuous message processing without downtime

### 📊 High-Performance Architecture
- **Async FastAPI:** Non-blocking I/O for high throughput
- **Kafka Message Queue:** Decoupled message processing
- **PostgreSQL Database:** Persistent conversation history
- **Redis Cache:** Session management and optimizations

### ☁️ Kubernetes-Native
- **Multi-Replica Deployments:** 3 API + 3 Worker instances (baseline)
- **Horizontal Auto-Scaling:** Auto-scales 3-10 API, 3-15 Worker pods
- **Health Checks:** Startup, readiness, and liveness probes
- **Zero-Downtime Updates:** Rolling update strategy
- **TLS/HTTPS:** Automatic certificate management with Let's Encrypt

### 📡 Enterprise Operations
- **Prometheus Metrics:** Comprehensive monitoring
- **Structured Logging:** JSON logs with full context
- **RBAC Ready:** Role-based access control templates
- **Secret Management:** Secure credential handling

---

## 🏗️ Architecture

```
Incoming Messages (Gmail, WhatsApp, Web)
           │
           ▼
    API Deployment (3x)  ──► Kafka: customer-messages
           │                     │
           ├─► PostgreSQL ◄──────┤
           │                     │
           ▼                     ▼
    Worker Deployment (3x)
           │
    ┌──────┴──────┬─────────────┐
    ▼             ▼             ▼
Agent Response  Database   Escalations
(Email/WhatsApp) (Save)    (Human Review)
```

---

## 🚀 Quick Start

### Prerequisites

- **Docker & Docker Compose** (v20.10+)
- **Python 3.11+** (for local development)
- **Kubernetes 1.24+** (for production)
- **kubectl** (for Kubernetes operations)

### Local Development (Docker Compose)

```bash
# 1. Clone and setup
git clone https://github.com/techcorp/customer-success-fte.git
cd customer-success-fte
cp .env.example .env

# 2. Edit environment variables (at minimum add OPENAI_API_KEY)
nano .env

# 3. Start all services
docker-compose up -d

# 4. Verify health
curl http://localhost:8000/health

# 5. Test the system
curl -X POST http://localhost:8000/support/submit \
  -H "Content-Type: application/json" \
  -d '{
    "contact": {"name": "Test User", "email": "test@example.com"},
    "subject": "Test Message",
    "description": "Is the system working?",
    "issue_type": "technical",
    "priority": "medium"
  }'

# 6. View logs
docker-compose logs -f api
docker-compose logs -f worker
```

### Kubernetes Deployment (Production)

```bash
# 1. Edit secrets with real credentials
nano production/k8s/secrets.yaml
# Replace all REPLACE_* placeholders

# 2. Deploy to cluster
kubectl apply -f production/k8s/namespace.yaml
kubectl apply -f production/k8s/configmap.yaml
kubectl apply -f production/k8s/secrets.yaml
kubectl apply -f production/k8s/deployment-api.yaml
kubectl apply -f production/k8s/deployment-worker.yaml
kubectl apply -f production/k8s/service.yaml
kubectl apply -f production/k8s/ingress.yaml
kubectl apply -f production/k8s/hpa.yaml

# 3. Verify deployment
kubectl get pods -n techcorp-fte
kubectl get svc -n techcorp-fte
kubectl logs -f deployment/customer-success-api -n techcorp-fte
```

---

## 🔧 Environment Setup

### 1. Create .env File

```bash
cp .env.example .env
```

### 2. Configure Required Credentials

**Minimum Required for Testing:**
```bash
# OpenAI/Claude API
OPENAI_API_KEY=sk-your-key-here

# Security (generate with: python -c "import secrets; print(secrets.token_urlsafe(32))")
SECRET_KEY=<generated-random-key>

# Database (defaults work with docker-compose)
DATABASE_URL=postgresql://techcorp:changeme@localhost:5432/customer_success_fte
```

**For Gmail Integration:**
```bash
# Create service account in Google Cloud Console
# Download JSON file and set:
GMAIL_SERVICE_ACCOUNT_JSON={...json content...}
GMAIL_PROJECT_ID=your-project-id
```

**For WhatsApp Integration:**
```bash
# Get credentials from https://www.twilio.com/console
TWILIO_ACCOUNT_SID=ACxxxxxxxxxxxxxxxx
TWILIO_AUTH_TOKEN=your-token-here
TWILIO_WHATSAPP_NUMBER=+1234567890
```

**For Email Sending:**
```bash
# Get API key from https://sendgrid.com
SENDGRID_API_KEY=SG.your-api-key-here
SENDGRID_FROM_EMAIL=support@techcorp.com
```

### 3. Verify Configuration

```bash
python -c "from dotenv import load_dotenv; load_dotenv(); print('✓ Config loaded')"
```

---

## ▶️ Running the System

### Option 1: Docker Compose (Recommended for Development)

```bash
# Start all services in background
docker-compose up -d

# View logs
docker-compose logs -f

# View specific service
docker-compose logs -f api
docker-compose logs -f worker

# Stop all services
docker-compose down

# Remove volumes (deletes database)
docker-compose down -v
```

**Services Started:**
- PostgreSQL (5432) - Database
- Redis (6379) - Cache
- Zookeeper (2181) + Kafka (9092) - Message queue
- API Server (8000, 9090) - Main API + metrics
- Message Worker (background) - Message processor

### Option 2: Kubernetes Deployment (Production)

**Prerequisites:**
```bash
kubectl version --client
helm version  # if using Helm
```

**Setup Secrets:**
```bash
# IMPORTANT: Edit with real credentials
nano production/k8s/secrets.yaml

# Replace all REPLACE_* placeholders with actual values
```

**Deploy:**
```bash
# Create namespace and configs
kubectl apply -f production/k8s/namespace.yaml
kubectl apply -f production/k8s/configmap.yaml
kubectl apply -f production/k8s/secrets.yaml

# Deploy applications
kubectl apply -f production/k8s/deployment-api.yaml
kubectl apply -f production/k8s/deployment-worker.yaml

# Create networking
kubectl apply -f production/k8s/service.yaml
kubectl apply -f production/k8s/ingress.yaml

# Setup auto-scaling
kubectl apply -f production/k8s/hpa.yaml

# Verify
kubectl get pods -n techcorp-fte
kubectl get svc -n techcorp-fte
```

**Monitor Deployment:**
```bash
# Watch pods starting up
kubectl get pods -n techcorp-fte --watch

# View logs
kubectl logs -f deployment/customer-success-api -n techcorp-fte
kubectl logs -f deployment/customer-success-worker -n techcorp-fte

# Check auto-scaling
kubectl get hpa -n techcorp-fte
```

---

## 📚 API Documentation

### Health & Status Endpoints

```bash
# Health check
GET /health
# Response: {"status": "healthy", "database": "connected", "kafka": "connected"}

# Service status with metrics
GET /status
# Response: {"status": "ready", "processor": {...}, "kafka_enabled": true}

# Prometheus metrics
GET /metrics

# Channel metrics
GET /metrics/channels?hours=24
```

### Support Form Submission

```bash
POST /support/submit
Content-Type: application/json

{
  "contact": {
    "name": "Customer Name",
    "email": "customer@example.com"
  },
  "subject": "Issue Summary",
  "description": "Detailed problem description",
  "issue_type": "billing|technical|general|account|other",
  "priority": "low|medium|high|critical"
}

# Response:
{
  "status": "success",
  "ticket_id": "TKT-20260416103000",
  "estimated_response_time": "Within 4 hours",
  "next_steps": "Check your email for confirmation"
}
```

### Webhook Endpoints

```bash
# Gmail Pub/Sub webhook
POST /webhooks/gmail

# Twilio WhatsApp webhook
POST /webhooks/whatsapp
```

---

## 🧪 Testing

### 1. Health Check

```bash
curl -i http://localhost:8000/health
```

**Expected Response:**
```json
{
  "status": "healthy",
  "database": "connected",
  "kafka": "connected",
  "components": {"processor": "ready", "api": "running"}
}
```

### 2. Test Message Processing

```bash
# Send test message
curl -X POST http://localhost:8000/support/submit \
  -H "Content-Type: application/json" \
  -d '{
    "contact": {"name": "Test", "email": "test@example.com"},
    "subject": "Test",
    "description": "Is it working?",
    "issue_type": "technical",
    "priority": "medium"
  }'

# Check worker processing
docker-compose logs worker | grep "Processing message"
```

### 3. Manual Channel Testing

```bash
# Email: Send message to configured Gmail inbox
# WhatsApp: Send message to bot WhatsApp number
# Web Form: Submit form and check response
```

### 4. Load Testing (Kubernetes)

```bash
# Watch auto-scaling
kubectl get hpa -n techcorp-fte --watch

# Generate sustained load
for i in {1..100}; do
  curl -X POST http://localhost:8000/support/submit \
    -H "Content-Type: application/json" \
    -d "{\"contact\": {\"name\": \"Test $i\", \"email\": \"test$i@example.com\"}, \"subject\": \"Load test\", \"description\": \"Message $i\", \"issue_type\": \"general\", \"priority\": \"low\"}" &
done

# Watch pods scale up
kubectl get pods -n techcorp-fte --watch
```

### 5. Unit Tests

```bash
# Install test dependencies
pip install -r production/requirements.txt

# Run all tests
pytest production/tests/ -v --cov=production

# Generate coverage report
pytest production/tests/ --cov=production --cov-report=html
# Open htmlcov/index.html in browser
```

---

## 📊 Monitoring & Debugging

### View Logs

**Docker Compose:**
```bash
docker-compose logs -f api          # API logs
docker-compose logs -f worker       # Worker logs
docker-compose logs -f postgres     # Database logs
docker-compose logs --tail=100 api  # Last 100 lines
```

**Kubernetes:**
```bash
kubectl logs -f deployment/customer-success-api -n techcorp-fte
kubectl logs -f deployment/customer-success-worker -n techcorp-fte
kubectl logs <pod-name> --previous -n techcorp-fte  # Previous crash
```

### Database Inspection

```bash
# Connect to PostgreSQL
docker-compose exec postgres psql -U techcorp -d customer_success_fte

# Useful queries:
SELECT count(*) FROM conversations;
SELECT count(*) FROM messages;
SELECT * FROM messages ORDER BY created_at DESC LIMIT 10;
SELECT * FROM customers WHERE email LIKE '%@example.com%';
```

### Kafka Inspection

```bash
# List topics
docker-compose exec kafka kafka-topics --bootstrap-server localhost:9092 --list

# View messages in topic
docker-compose exec kafka kafka-console-consumer --bootstrap-server localhost:9092 \
  --topic customer-messages --from-beginning

# Check consumer group lag
docker-compose exec kafka kafka-consumer-groups --bootstrap-server localhost:9092 \
  --group customer-success-fte --describe
```

### Performance Monitoring

```bash
# Container resource usage
docker stats

# Kubernetes pod metrics
kubectl top pods -n techcorp-fte

# Kubernetes node metrics
kubectl top nodes

# Detailed pod info
kubectl describe pod <pod-name> -n techcorp-fte
```

---

## 🔧 Troubleshooting

### API Won't Start

```bash
# Check logs for errors
docker-compose logs api

# Verify database connection
docker-compose exec api python -c "import asyncpg; print('✓ asyncpg OK')"

# Verify Kafka connection
docker-compose exec api python -c "from kafka_client import KafkaConfig; print('✓ Kafka OK')"

# Check if port is in use
lsof -i :8000
```

### Worker Not Processing Messages

```bash
# Check logs
docker-compose logs worker

# Verify Kafka topics exist
docker-compose exec kafka kafka-topics --bootstrap-server localhost:9092 --list

# Check consumer group lag
docker-compose exec kafka kafka-consumer-groups --bootstrap-server localhost:9092 \
  --group customer-success-fte --describe

# Restart worker
docker-compose restart worker
```

### High Memory Usage

```bash
# View container stats
docker stats

# Check Redis memory
docker-compose exec redis redis-cli info memory

# Clear Redis cache
docker-compose exec redis redis-cli FLUSHALL

# Check database connections
docker-compose exec postgres psql -U techcorp \
  -c "SELECT count(*) FROM pg_stat_activity;"
```

### Slow Response Times

```bash
# Check API logs for slow requests
docker-compose logs api | grep "Duration:"

# Check database query performance
docker-compose exec postgres psql -U techcorp \
  -c "SELECT * FROM pg_stat_statements ORDER BY mean_time DESC LIMIT 10;"

# Check Kafka consumer lag
docker-compose logs worker | grep "lag"
```

### Kubernetes Pod Issues

```bash
# Check pod status and events
kubectl describe pod <pod-name> -n techcorp-fte

# View all recent events
kubectl get events -n techcorp-fte --sort-by='.lastTimestamp'

# Check resource limits
kubectl top pods -n techcorp-fte
```

---

## 📦 Project Structure

```
customer-success-fte/
├── .env.example                    # Environment variables template
├── README.md                       # This file
├── Dockerfile                      # Production container
├── docker-compose.yml              # Full local stack
│
├── production/
│   ├── requirements.txt            # Python dependencies
│   ├── api/
│   │   └── main.py                 # FastAPI application
│   ├── workers/
│   │   └── message_processor.py    # Kafka consumer + agent
│   ├── agent/
│   │   ├── customer_success_agent.py
│   │   ├── tools.py
│   │   └── prompts.py
│   ├── channels/
│   │   ├── gmail_handler.py
│   │   ├── whatsapp_handler.py
│   │   └── web_form_handler.py
│   ├── database/
│   │   ├── schema.sql
│   │   └── queries.py
│   ├── kafka_client.py
│   ├── tests/
│   └── k8s/                        # Kubernetes manifests
│       ├── namespace.yaml
│       ├── configmap.yaml
│       ├── secrets.yaml
│       ├── deployment-api.yaml
│       ├── deployment-worker.yaml
│       ├── service.yaml
│       ├── ingress.yaml
│       └── hpa.yaml
│
├── customer-success-fte/           # Specific implementation
│   └── ...
│
└── specs/                          # Documentation
    ├── database-schema-summary.md
    ├── channel-integrations-summary.md
    ├── openai-agents-implementation-summary.md
    ├── exercise-2.4-summary.md
    └── kubernetes-deployment-summary.md
```

---

## 🔐 Security

- **Never commit `.env` with real credentials** - use `.env.example` template
- **Rotate API keys regularly** - OpenAI, Twilio, SendGrid, Gmail
- **Use strong database passwords** - minimum 16 characters
- **Enable TLS/HTTPS in production** - automatic with cert-manager
- **Scrub sensitive data from logs** - check logs before sharing

---

## 📞 Support & Documentation

- **Kubernetes Deployment:** See [kubernetes-deployment-summary.md](specs/kubernetes-deployment-summary.md)
- **Database Schema:** See [database-schema-summary.md](specs/database-schema-summary.md)
- **Channel Integrations:** See [channel-integrations-summary.md](specs/channel-integrations-summary.md)
- **Agent Implementation:** See [openai-agents-implementation-summary.md](specs/openai-agents-implementation-summary.md)

---

## 📊 Important Commands Cheat Sheet

### Docker Compose

```bash
docker-compose up -d                  # Start services
docker-compose down                   # Stop services
docker-compose logs -f api            # View API logs
docker-compose ps                     # List services
docker-compose exec api bash          # Shell into API
docker-compose restart worker         # Restart worker
```

### Kubernetes

```bash
kubectl apply -f production/k8s/      # Deploy all
kubectl get pods -n techcorp-fte      # List pods
kubectl logs -f pod/<pod-name> -n techcorp-fte  # View logs
kubectl describe pod/<pod-name> -n techcorp-fte  # Pod info
kubectl get hpa -n techcorp-fte       # View auto-scaling
kubectl port-forward svc/customer-success-api 8000:80 -n techcorp-fte  # Port forward
```

### Database

```bash
docker-compose exec postgres psql -U techcorp -d customer_success_fte
SELECT count(*) FROM conversations;
SELECT count(*) FROM messages;
```

### Testing

```bash
curl http://localhost:8000/health     # Health check
curl http://localhost:8000/status     # Status
curl http://localhost:8000/metrics    # Prometheus metrics
pytest production/tests/ -v           # Run tests
```

---

## 📜 License

Proprietary - TechCorp Engineering. All rights reserved.

---

## 🎯 Project Status

**Version:** 2.5.0  
**Status:** ✅ Production Ready  
**Last Updated:** 2026-04-16

### All Exercises Complete
- ✅ Exercise 2.1: Database Schema & Migrations
- ✅ Exercise 2.2: Channel Integrations
- ✅ Exercise 2.3: OpenAI Agent Implementation
- ✅ Exercise 2.4: Message Queue & Events
- ✅ Exercise 2.5: Kubernetes Deployment

**The 24/7 AI Employee is ready for production deployment!**