# 📧 Email Delivery Service Guide

## Overview

The Email Delivery Service is a new microservice that automatically sends customer support responses via email. It consumes AI-generated responses from Kafka and delivers them to customers.

---

## 🏗️ Architecture

### Data Flow

```
Agent Response → Kafka (agent-responses topic)
                ↓
           Email Delivery Service
                ↓
             SMTP Server
                ↓
           Customer Email
```

### Components

1. **Email Delivery Service** (`production/services/email_delivery.py`)
   - Consumes from `agent-responses` Kafka topic
   - Sends emails via SMTP
   - Logs success/failure

2. **SMTP Configuration** (Environment Variables)
   - `SMTP_HOST`: SMTP server hostname
   - `SMTP_PORT`: SMTP server port (typically 587 for TLS)
   - `SMTP_USER`: Authentication username
   - `SMTP_PASSWORD`: Authentication password
   - `SMTP_FROM_EMAIL`: Sender email address
   - `SMTP_USE_TLS`: Enable TLS encryption

3. **Docker Service** (`email-delivery`)
   - Runs in Docker container
   - Depends on Kafka and API services
   - Auto-restarts on failure

---

## 🔧 Configuration

### 1. Set SMTP Credentials

Edit `production/.env`:

```bash
# Gmail Example
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USER=your-email@gmail.com
SMTP_PASSWORD=your-app-specific-password
SMTP_FROM_EMAIL=support@techcorp.com
SMTP_USE_TLS=true
```

### 2. SMTP Provider Examples

#### Gmail (Recommended for Testing)
```env
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USER=your-email@gmail.com
SMTP_PASSWORD=your-app-specific-password  # Generate at myaccount.google.com/apppasswords
SMTP_USE_TLS=true
```

#### AWS SES
```env
SMTP_HOST=email-smtp.us-east-1.amazonaws.com
SMTP_PORT=587
SMTP_USER=your-ses-username
SMTP_PASSWORD=your-ses-password
SMTP_USE_TLS=true
```

#### Office 365
```env
SMTP_HOST=smtp.office365.com
SMTP_PORT=587
SMTP_USER=your-email@company.com
SMTP_PASSWORD=your-password
SMTP_USE_TLS=true
```

#### Local Sendmail (Development)
```env
SMTP_HOST=localhost
SMTP_PORT=25
SMTP_USER=
SMTP_PASSWORD=
SMTP_USE_TLS=false
```

---

## 🚀 Running the Service

### Option 1: Docker Compose (Recommended)

Start all services including email delivery:

```bash
cd production
docker-compose up -d
```

The `email-delivery` service will start automatically and begin consuming responses.

### Option 2: Standalone (Local Testing)

```bash
# Set environment variables
export SMTP_HOST=smtp.gmail.com
export SMTP_PORT=587
export SMTP_USER=your-email@gmail.com
export SMTP_PASSWORD=your-app-specific-password
export SMTP_FROM_EMAIL=support@techcorp.com
export KAFKA_BROKERS=localhost:9092

# Run the service
cd production
python -m services.email_delivery
```

---

## 📤 Testing Email Delivery

### Test 1: Check Service Status

```bash
# View logs
docker logs techcorp-email-delivery -f

# Should show:
# EmailDeliveryService initialized
# Starting Kafka consumer for 'agent-responses' topic...
# Starting email delivery consumer loop...
```

### Test 2: Send a Test Message

Create a Python script to publish a test response:

```python
import json
import asyncio
from production.kafka_client import get_producer, KafkaConfig

async def test_email():
    producer = get_producer()
    await producer.start()
    
    response = {
        "message_id": "msg-001",
        "ticket_id": "TKT-20260502000001",
        "customer_id": "cust-001",
        "conversation_id": "conv-001",
        "channel": "email",
        "customer_name": "John Doe",
        "customer_email": "john@example.com",  # Email to send to
        "customer_identifier": "john@example.com",
        "subject": "Re: Your Support Request",
        "message": "<html><body><p>Hello John,</p><p>Thank you for contacting us. We've resolved your issue.</p></body></html>",
        "sentiment_detected": "positive",
        "issue_type": "technical_support",
        "sent_at": "2026-05-02T10:30:00Z"
    }
    
    await producer.send_agent_response(
        customer_id="cust-001",
        response_data=response
    )
    
    await producer.stop()
    print("✓ Test message published to Kafka")

asyncio.run(test_email())
```

Run it:
```bash
cd production
python test_email.py
```

Check logs:
```bash
docker logs techcorp-email-delivery -f
```

Expected output:
```
INFO - 📥 [KAFKA CONSUME] Received response from 'agent-responses' topic: msg-001
INFO - 📧 Email sending... | To: john@example.com | Subject: Re: Your Support Request
INFO - ✅ Email sent successfully | To: john@example.com
INFO - ✅ [COMPLETE] Email sent successfully | ID: msg-001 | To: john@example.com
```

---

## 📊 Response Message Format

The email service expects Kafka messages with this structure:

```json
{
  "message_id": "msg-123",
  "ticket_id": "TKT-20260502000001",
  "customer_id": "cust-001",
  "conversation_id": "conv-001",
  "channel": "email",
  "customer_name": "John Doe",
  "customer_email": "john@example.com",
  "customer_identifier": "john@example.com",
  "subject": "Your Support Response",
  "message": "<html>...</html>",
  "sentiment_detected": "positive",
  "issue_type": "technical_support",
  "sent_at": "2026-05-02T10:30:00Z"
}
```

### Required Fields
- `customer_email` OR `customer_identifier` (if it contains @)
- `message`: Email body (HTML or plain text)
- `subject`: Email subject line

### Optional Fields
- `customer_name`: Personalization
- `ticket_id`: Reference in email
- `sent_at`: Timestamp for email footer

---

## 🔍 Monitoring

### Check Service Health

```bash
# Check if container is running
docker ps | grep email-delivery

# View recent logs
docker logs techcorp-email-delivery --tail 50

# View specific time range
docker logs techcorp-email-delivery --since 10m

# Follow logs in real-time
docker logs techcorp-email-delivery -f
```

### Monitor Statistics

The service logs statistics every batch:
```
INFO - Processed 5 responses (sent: 15, failed: 2)
```

### Check Kafka Topic

```bash
# List topics
docker exec techcorp-kafka kafka-topics --bootstrap-server localhost:9092 --list

# Check topic offset
docker exec techcorp-kafka kafka-consumer-groups --bootstrap-server localhost:9092 --group email-delivery --describe
```

---

## ⚠️ Troubleshooting

### Issue: "SMTP authentication failed"

**Solution:**
- Verify `SMTP_USER` and `SMTP_PASSWORD` are correct
- For Gmail: Generate App Password at myaccount.google.com/apppasswords
- Check SMTP provider supports TLS on specified port

### Issue: "Invalid email address"

**Solution:**
- Ensure Kafka message includes valid `customer_email` field
- Email must contain `@` symbol
- Check message format matches expected schema

### Issue: "Email sending failed: Connection timed out"

**Solution:**
- Verify `SMTP_HOST` and `SMTP_PORT` are reachable
- Check firewall rules allow outbound SMTP
- Verify SMTP server is running and accepting connections

### Issue: Service not consuming messages

**Solution:**
- Check Kafka broker is running: `docker logs techcorp-kafka`
- Verify consumer group: `KAFKA_CONSUMER_GROUP_EMAIL=email-delivery`
- Check Kafka topic exists: `docker logs techcorp-kafka-init`
- Verify messages are being published to `agent-responses` topic

### Debug Mode

Enable verbose logging:

```bash
# In docker-compose.yml, set:
LOG_LEVEL: debug

# Or via environment:
export LOG_LEVEL=debug
```

---

## 🔄 Integration with Message Processor Worker

The email service works seamlessly with the existing message processor:

```
Customer Message (email/WhatsApp/form)
        ↓
   Worker (consumes from customer-messages topic)
        ↓
  Agent generates response
        ↓
 Response → agent-responses topic
        ↓
Email Delivery Service (consumes from agent-responses topic)
        ↓
   Sends email to customer
```

---

## 🚨 Error Handling

The service handles errors gracefully:

1. **Invalid Email**: Logged as failed, processing continues
2. **SMTP Connection Error**: Retries exponentially, logs failure
3. **Kafka Broker Offline**: Waits with backoff, auto-reconnects
4. **Message Format Error**: Skipped, continues processing

All errors are logged for monitoring and debugging.

---

## 📈 Future Enhancements

Currently supports email delivery. Planned additions:

- WhatsApp delivery service
- SMS delivery service
- Webhook delivery service
- Email scheduling/batching
- Email templates library
- Delivery status tracking
- Bounce handling
- Retry logic for failed deliveries

---

## 🔐 Security Notes

1. **Never commit `.env` with real credentials**
2. **Use App Passwords** for Gmail (not your main password)
3. **Use TLS encryption** (SMTP_USE_TLS=true)
4. **Rotate SMTP credentials** regularly
5. **Monitor SMTP account** for unauthorized access
6. **Log email addresses** only in debug mode for privacy

---

## 📝 Example: Full Flow

```bash
# 1. Start all services
cd production
docker-compose up -d

# 2. Wait for services to be healthy
docker-compose ps

# 3. Check email service is running
docker logs techcorp-email-delivery

# 4. Send test message to worker
python test_agent_message.py

# 5. Check if email was sent
docker logs techcorp-email-delivery | grep "Email sent"

# 6. Monitor stats
docker logs techcorp-email-delivery --tail 20
```

---

## ✅ Verification Checklist

- [ ] SMTP credentials configured in `.env`
- [ ] Email service starts without errors
- [ ] Service connects to Kafka broker
- [ ] Service subscribes to `agent-responses` topic
- [ ] Test message triggers email sending
- [ ] Email is delivered successfully
- [ ] Logs show email delivery confirmation
- [ ] Service continues processing after errors

---

## 📞 Support

For issues or questions:
1. Check logs: `docker logs techcorp-email-delivery`
2. Review this guide for your SMTP provider
3. Verify Kafka is running and topics exist
4. Check firewall/network connectivity to SMTP server
