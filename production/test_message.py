import asyncio
import json
from kafka import KafkaProducer
from datetime import datetime

def send_test():
    producer = KafkaProducer(
        bootstrap_servers=['localhost:9092'],
        value_serializer=lambda v: json.dumps(v).encode('utf-8')
    )
    
    message = {
        "message_id": "agent-fix-test-2026-04-30",
        "customer_identifier": "verify@example.com",
        "identifier_type": "email",
        "customer_name": "Verification User",
        "channel": "email",
        "content": "Hello, can you help me with account recovery?",
        "received_at": datetime.utcnow().isoformat()
    }
    
    future = producer.send('customer-messages', value=message, key=b'verify@example.com')
    record_metadata = future.get(timeout=10)
    
    print(f"✅ Message sent: {message['message_id']}")
    print(f"   Topic: {record_metadata.topic}, Partition: {record_metadata.partition}, Offset: {record_metadata.offset}")
    producer.close()

send_test()
