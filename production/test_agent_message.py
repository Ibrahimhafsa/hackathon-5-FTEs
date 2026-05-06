import asyncio
import json
from kafka_client import AsyncProducer
import os

async def send_test_message():
    producer = AsyncProducer()
    await producer.start()
    
    message = {
        "message_id": "agent-fix-verification-001",
        "customer_identifier": "test@example.com",
        "identifier_type": "email",
        "customer_name": "Test User",
        "channel": "email",
        "content": "I need help troubleshooting my account access issue",
        "received_at": "2026-04-30T17:50:00Z"
    }
    
    result = await producer.send_message(
        topic="customer-messages",
        message=message,
        key="test@example.com"
    )
    
    print(f"✅ Test message sent: {message['message_id']}")
    print(f"   Partition: {result[0]}, Offset: {result[1]}")
    
    await producer.stop()

if __name__ == "__main__":
    asyncio.run(send_test_message())
