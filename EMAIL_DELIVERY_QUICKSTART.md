# 📧 Email Delivery Service - Quick Start

## ⚡ 30-Second Setup

### 1. Configure SMTP
Edit `production/.env`:
```bash
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USER=your-email@gmail.com
SMTP_PASSWORD=your-app-password  # From myaccount.google.com/apppasswords
SMTP_FROM_EMAIL=support@techcorp.com
SMTP_USE_TLS=true
```

### 2. Start Services
```bash
cd production
docker-compose up -d
```

### 3. Check Status
```bash
docker logs techcorp-email-delivery -f
```

Expected output:
```
EmailDeliveryService initialized
✓ Email delivery service initialized
Starting email delivery consumer loop...
```

---

## 🧪 Test Email Delivery

### Create `production/test_email_delivery.py`:

```python
import json
import asyncio
from kafka_client import get_producer, KafkaConfig

async def send_test_email():
    producer = get_producer()
    await producer.start()
    
    # This is what the worker publishes to agent-responses topic
    response = {
        "message_id": "msg-test-001",
        "ticket_id": "TKT-20260502-TEST",
        "customer_id": "cust-test-001",
        "conversation_id": "conv-test-001",
        "channel": "email",
        "customer_name": "Test User",
        "customer_email": "your-test-email@gmail.com",  # ← Change to your email
        "subject": "Your Support Response",
        "message": """
        <html>
            <body>
                <h2>Hello Test User!</h2>
                <p>This is a test email from the Email Delivery Service.</p>
                <p><strong>Ticket ID:</strong> TKT-20260502-TEST</p>
                <p>Thank you for testing!</p>
            </body>
        </html>
        """,
        "sentiment_detected": "positive",
        "issue_type": "test",
        "sent_at": "2026-05-02T10:00:00Z"
    }
    
    await producer.send_agent_response(
        customer_id="cust-test-001",
        response_data=response
    )
    
    await producer.stop()
    print("✓ Test message sent to Kafka")

if __name__ == "__main__":
    asyncio.run(send_test_email())
```

### Run Test:
```bash
cd production
python test_email_delivery.py
```

### Check Logs:
```bash
docker logs techcorp-email-delivery | grep "Email sent"
```

Expected: ✅ Email sent successfully

---

## 📊 Kafka Message Format

The worker publishes responses to `agent-responses` topic with this structure:

```json
{
  "message_id": "msg-123",
  "ticket_id": "TKT-20260502-001",
  "customer_id": "cust-001",
  "conversation_id": "conv-001",
  "channel": "email",
  "customer_name": "John Doe",
  "customer_email": "john@example.com",
  "subject": "Your Support Response",
  "message": "<html><body>Response here</body></html>",
  "sentiment_detected": "positive",
  "issue_type": "technical_support",
  "sent_at": "2026-05-02T10:30:00Z"
}
```

**Required fields for email:**
- `customer_email` (or `customer_identifier` containing @)
- `message`
- `subject`

---

## 📋 SMTP Providers (Copy-Paste)

### Gmail
```env
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USER=your-email@gmail.com
SMTP_PASSWORD=your-app-specific-password
SMTP_USE_TLS=true
```

### AWS SES
```env
SMTP_HOST=email-smtp.us-east-1.amazonaws.com
SMTP_PORT=587
SMTP_USER=your-ses-username
SMTP_PASSWORD=your-ses-password
SMTP_USE_TLS=true
```

### Office 365
```env
SMTP_HOST=smtp.office365.com
SMTP_PORT=587
SMTP_USER=your-email@company.com
SMTP_PASSWORD=your-password
SMTP_USE_TLS=true
```

### Local (Development)
```env
SMTP_HOST=localhost
SMTP_PORT=25
SMTP_USER=
SMTP_PASSWORD=
SMTP_USE_TLS=false
```

---

## 🔍 Monitoring

### View Logs
```bash
# Real-time
docker logs techcorp-email-delivery -f

# Last 50 lines
docker logs techcorp-email-delivery --tail 50

# Search for errors
docker logs techcorp-email-delivery | grep "ERROR\|FAILED"
```

### Check Service Health
```bash
# Is container running?
docker ps | grep email-delivery

# Resource usage
docker stats techcorp-email-delivery
```

### Kafka Status
```bash
# Check consumer group
docker exec techcorp-kafka kafka-consumer-groups \
  --bootstrap-server localhost:9092 \
  --group email-delivery \
  --describe

# View messages in topic
docker exec techcorp-kafka kafka-console-consumer \
  --bootstrap-server localhost:9092 \
  --topic agent-responses \
  --from-beginning \
  --max-messages 5
```

---

## ❌ Troubleshooting

| Issue | Solution |
|-------|----------|
| SMTP auth failed | Check credentials, generate Gmail App Password |
| Email not sending | Verify `SMTP_HOST`, `SMTP_PORT`, firewall |
| Service not starting | Check logs: `docker logs techcorp-email-delivery` |
| No messages consumed | Verify Kafka is running: `docker ps` |
| Invalid email error | Ensure `customer_email` field in Kafka message |

---

## 🎯 Data Flow

```
Agent generates response
       ↓
Publishes to Kafka topic: agent-responses
       ↓
Email Delivery Service consumes from agent-responses
       ↓
Validates email address
       ↓
Formats email (HTML template)
       ↓
Connects to SMTP server
       ↓
Authenticates with SMTP credentials
       ↓
Sends email
       ↓
Logs success/failure
       ↓
Continues processing next message
```

---

## ✅ Verification

After setup, verify:

1. **Service is running**
   ```bash
   docker ps | grep email-delivery
   # Should show: techcorp-email-delivery ... Up
   ```

2. **Service is consuming from Kafka**
   ```bash
   docker logs techcorp-email-delivery | grep "consumer loop"
   # Should show: Starting email delivery consumer loop...
   ```

3. **SMTP is configured**
   ```bash
   docker exec techcorp-email-delivery env | grep SMTP
   # Should show SMTP_HOST, SMTP_PORT, etc.
   ```

4. **Test email delivery**
   ```bash
   python test_email_delivery.py
   docker logs techcorp-email-delivery | tail -20
   # Should show: ✅ Email sent successfully
   ```

---

## 🚀 What's Next?

- ✅ Email delivery is working
- ⏳ Next: Add WhatsApp delivery service (same pattern)
- ⏳ Future: Add SMS, webhooks, delivery tracking

---

## 📞 Files Created

```
production/
  └── services/
      ├── __init__.py
      ├── __main__.py
      └── email_delivery.py

production/docker-compose.yml (updated with email-delivery service)
production/.env (updated with SMTP variables)

.env.example (updated with SMTP configuration)

EMAIL_DELIVERY_GUIDE.md (full documentation)
EMAIL_DELIVERY_QUICKSTART.md (this file)
```

---

## 🎓 Full Documentation

See `EMAIL_DELIVERY_GUIDE.md` for:
- Architecture diagram
- Detailed configuration
- Multiple SMTP provider examples
- Testing procedures
- Error handling
- Monitoring strategies
- Security best practices
