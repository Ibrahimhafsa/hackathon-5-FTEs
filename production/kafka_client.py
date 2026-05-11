"""
Kafka Client Configuration

Handles:
- Producer for publishing messages to Kafka
- Consumer for processing messages from Kafka
- Topic management
- Error handling and retries

Topics:
- customer-messages: Incoming messages from all channels
- agent-responses: Outgoing responses to customers
- escalations: Escalated tickets for human agents
- metrics: Performance metrics and analytics
"""

import os
import json
import logging
import asyncio
from typing import Optional, Dict, Any, Callable, Coroutine
from datetime import datetime

from aiokafka import AIOKafkaProducer, AIOKafkaConsumer
from aiokafka.errors import KafkaError

logger = logging.getLogger(__name__)


# ============================================================================
# KAFKA CONFIGURATION
# ============================================================================

class KafkaConfig:
    """Kafka configuration from environment variables"""

    # Broker Configuration
    BROKERS = os.getenv("KAFKA_BROKERS", "kafka:9092").split(",")
    GROUP_ID = os.getenv("KAFKA_GROUP_ID", "customer-success-agent")
    AUTO_OFFSET_RESET = os.getenv("KAFKA_AUTO_OFFSET_RESET", "earliest")

    # Topics
    TOPIC_INCOMING_MESSAGES = os.getenv("KAFKA_TOPIC_INCOMING", "customer-messages")
    TOPIC_AGENT_RESPONSES = os.getenv("KAFKA_TOPIC_RESPONSES", "agent-responses")
    TOPIC_ESCALATIONS = os.getenv("KAFKA_TOPIC_ESCALATIONS", "escalations")
    TOPIC_METRICS = os.getenv("KAFKA_TOPIC_METRICS", "metrics")

    # Producer Configuration
    PRODUCER_ACKS = os.getenv("KAFKA_PRODUCER_ACKS", "all")
    PRODUCER_RETRIES = int(os.getenv("KAFKA_PRODUCER_RETRIES", "3"))
    PRODUCER_BATCH_SIZE = int(os.getenv("KAFKA_PRODUCER_BATCH_SIZE", "16384"))
    PRODUCER_LINGER_MS = int(os.getenv("KAFKA_PRODUCER_LINGER_MS", "10"))
    PRODUCER_COMPRESSION = os.getenv("KAFKA_PRODUCER_COMPRESSION", "snappy")

    # Consumer Configuration
    CONSUMER_MAX_POLL_RECORDS = int(os.getenv("KAFKA_CONSUMER_MAX_POLL_RECORDS", "100"))
    CONSUMER_SESSION_TIMEOUT_MS = int(os.getenv("KAFKA_CONSUMER_SESSION_TIMEOUT", "30000"))
    CONSUMER_HEARTBEAT_INTERVAL_MS = int(os.getenv("KAFKA_CONSUMER_HEARTBEAT_INTERVAL", "10000"))

    # Timeouts
    REQUEST_TIMEOUT_MS = int(os.getenv("KAFKA_REQUEST_TIMEOUT", "40000"))
    CONNECTIONS_MAX_IDLE_MS = int(os.getenv("KAFKA_CONNECTIONS_MAX_IDLE", "540000"))

    # Startup Retry Configuration
    STARTUP_RETRIES = int(os.getenv("KAFKA_STARTUP_RETRIES", "10"))
    STARTUP_RETRY_DELAY_MS = int(os.getenv("KAFKA_RETRY_DELAY_MS", "1000"))

    @classmethod
    def validate(cls) -> bool:
        """Validate configuration"""
        if not cls.BROKERS or not cls.BROKERS[0]:
            logger.error("KAFKA_BROKERS not configured")
            return False
        logger.info(f"Kafka brokers: {cls.BROKERS}")
        return True


# ============================================================================
# KAFKA PRODUCER
# ============================================================================

class KafkaProducerClient:
    """Async Kafka producer for publishing messages"""

    def __init__(self):
        """Initialize producer (not started yet)"""
        self.producer: Optional[AIOKafkaProducer] = None
        self.is_running = False

    async def start(self) -> bool:
        """Start producer connection with retry logic"""
        retries = 0
        max_retries = KafkaConfig.STARTUP_RETRIES
        delay_ms = KafkaConfig.STARTUP_RETRY_DELAY_MS

        while retries < max_retries:
            try:
                logger.info(f"Starting Kafka producer (attempt {retries + 1}/{max_retries})...")

                self.producer = AIOKafkaProducer(
                    bootstrap_servers=KafkaConfig.BROKERS,
                    acks=KafkaConfig.PRODUCER_ACKS,
                    linger_ms=KafkaConfig.PRODUCER_LINGER_MS,
                    request_timeout_ms=KafkaConfig.REQUEST_TIMEOUT_MS,
                    connections_max_idle_ms=KafkaConfig.CONNECTIONS_MAX_IDLE_MS
                )

                await self.producer.start()
                self.is_running = True
                logger.info(f"✓ Kafka producer started successfully")
                logger.info(f"📤 KAFKA PRODUCER STARTED - Ready to publish messages to {KafkaConfig.BROKERS}")
                return True

            except Exception as e:
                retries += 1
                if retries >= max_retries:
                    logger.error(f"❌ Failed to connect to Kafka after {max_retries} attempts: {e}")
                    logger.warning(f"Kafka unavailable - running in degraded mode (metrics/escalations disabled)")
                    self.is_running = False
                    return True  # Continue system startup without Kafka

                wait_time = (delay_ms * (2 ** (retries - 1))) / 1000  # Exponential backoff
                logger.warning(f"⚠ Kafka connection failed (attempt {retries}/{max_retries}): {e}")
                logger.info(f"  Retrying in {wait_time:.1f} seconds...")
                await asyncio.sleep(wait_time)

    async def stop(self):
        """Stop producer connection"""
        if self.producer:
            await self.producer.stop()
            self.is_running = False
            logger.info("Kafka producer stopped")

    async def send_message(
        self,
        topic: str,
        message: Dict[str, Any],
        key: Optional[str] = None
    ) -> Optional[str]:
        """
        Send message to Kafka topic.

        Args:
            topic: Topic name
            message: Message dict (will be JSON serialized)
            key: Message key (for partitioning)

        Returns:
            Message offset if successful, None otherwise
        """
        if not self.is_running:
            logger.error("Producer not running")
            return None

        try:
            # Serialize message to JSON
            message_bytes = json.dumps(message).encode("utf-8")
            key_bytes = key.encode("utf-8") if key else None

            # Send and wait for confirmation from broker
            record_metadata = await self.producer.send_and_wait(
                topic=topic,
                value=message_bytes,
                key=key_bytes
            )

            logger.info(f"📤 MESSAGE SENT TO KAFKA - Topic: {topic} | Offset: {record_metadata.offset} | Partition: {record_metadata.partition}")
            logger.debug(f"Message sent to {topic} at offset {record_metadata.offset}")
            return record_metadata.offset

        except KafkaError as e:
            logger.error(f"Kafka error sending to {topic}: {e}")
            return None
        except Exception as e:
            logger.error(f"Error sending message to {topic}: {e}")
            return None

    async def send_agent_response(
        self,
        customer_id: str,
        response_data: Dict[str, Any]
    ) -> Optional[str]:
        """Send agent response to dedicated topic"""
        response_data["sent_at"] = datetime.utcnow().isoformat()
        return await self.send_message(
            topic=KafkaConfig.TOPIC_AGENT_RESPONSES,
            message=response_data,
            key=customer_id
        )

    async def send_escalation(
        self,
        customer_id: str,
        escalation_data: Dict[str, Any]
    ) -> Optional[str]:
        """Send escalation to dedicated topic"""
        escalation_data["escalated_at"] = datetime.utcnow().isoformat()
        return await self.send_message(
            topic=KafkaConfig.TOPIC_ESCALATIONS,
            message=escalation_data,
            key=customer_id
        )

    async def send_metric(
        self,
        metric_data: Dict[str, Any]
    ) -> Optional[str]:
        """Send metric to metrics topic"""
        metric_data["timestamp"] = datetime.utcnow().isoformat()
        return await self.send_message(
            topic=KafkaConfig.TOPIC_METRICS,
            message=metric_data,
            key=metric_data.get("agent_id", "unknown")
        )


# ============================================================================
# KAFKA CONSUMER
# ============================================================================

class KafkaConsumerClient:
    """Async Kafka consumer for processing messages"""

    def __init__(self, topics: list = None, group_id: str = None):
        """
        Initialize consumer (not started yet).

        Args:
            topics: List of topics to subscribe to
            group_id: Kafka consumer group ID (uses KafkaConfig.GROUP_ID if not provided)
        """
        self.topics = topics or [KafkaConfig.TOPIC_INCOMING_MESSAGES]
        self.group_id = group_id or KafkaConfig.GROUP_ID
        self.consumer: Optional[AIOKafkaConsumer] = None
        self.is_running = False

    async def start(self) -> bool:
        """Start consumer connection with retry logic"""
        retries = 0
        max_retries = KafkaConfig.STARTUP_RETRIES
        delay_ms = KafkaConfig.STARTUP_RETRY_DELAY_MS

        while retries < max_retries:
            try:
                logger.info(f"Starting Kafka consumer for topics {self.topics} (attempt {retries + 1}/{max_retries})...")

                self.consumer = AIOKafkaConsumer(
                    *self.topics,
                    bootstrap_servers=KafkaConfig.BROKERS,
                    group_id=self.group_id,
                    auto_offset_reset=KafkaConfig.AUTO_OFFSET_RESET,
                    max_poll_records=KafkaConfig.CONSUMER_MAX_POLL_RECORDS,
                    session_timeout_ms=KafkaConfig.CONSUMER_SESSION_TIMEOUT_MS,
                    heartbeat_interval_ms=KafkaConfig.CONSUMER_HEARTBEAT_INTERVAL_MS,
                    request_timeout_ms=KafkaConfig.REQUEST_TIMEOUT_MS,
                    connections_max_idle_ms=KafkaConfig.CONNECTIONS_MAX_IDLE_MS,
                    enable_auto_commit=False
                )

                await self.consumer.start()
                self.is_running = True
                logger.info(f"✓ Kafka consumer started for topics: {self.topics}")
                return True

            except Exception as e:
                retries += 1
                if retries >= max_retries:
                    logger.error(f"❌ Failed to connect Kafka consumer after {max_retries} attempts: {e}")
                    logger.warning(f"Kafka consumer unavailable - continuing without message processing")
                    self.is_running = False
                    return True  # Continue system startup without Kafka

                wait_time = (delay_ms * (2 ** (retries - 1))) / 1000  # Exponential backoff
                logger.warning(f"⚠ Kafka consumer connection failed (attempt {retries}/{max_retries}): {e}")
                logger.info(f"  Retrying in {wait_time:.1f} seconds...")
                await asyncio.sleep(wait_time)

    async def stop(self):
        """Stop consumer connection"""
        if self.consumer:
            await self.consumer.stop()
            self.is_running = False
            logger.info("Kafka consumer stopped")

    async def consume_messages(
        self,
        message_handler: Callable[[Dict[str, Any]], Coroutine],
        timeout_ms: int = 1000
    ) -> int:
        """
        Consume messages from Kafka and process them.

        Args:
            message_handler: Async function to handle each message
            timeout_ms: Poll timeout in milliseconds

        Returns:
            Number of messages processed
        """
        if not self.is_running:
            logger.error("Consumer not running")
            return 0

        try:
            messages = await self.consumer.getmany(timeout_ms=timeout_ms)
            processed = 0

            for topic_partition, records in messages.items():
                for record in records:
                    try:
                        # Parse message
                        message_data = json.loads(record.value.decode("utf-8"))
                        message_data["_kafka_offset"] = record.offset
                        message_data["_kafka_partition"] = record.partition
                        message_data["_kafka_timestamp"] = record.timestamp

                        # Handle message
                        await message_handler(message_data)

                        processed += 1

                    except Exception as e:
                        logger.error(f"Error processing message: {e}", exc_info=True)
                        # Continue processing other messages

                # Commit offset after processing batch
                await self.consumer.commit()

            return processed

        except Exception as e:
            logger.error(f"Error consuming messages: {e}")
            return 0

    async def get_partition_lag(self) -> Dict[str, int]:
        """Get consumer lag for each partition"""
        lag_info = {}

        try:
            for topic_partition in self.consumer.assignment():
                # Get current position
                current_offset = await self.consumer.position(topic_partition)

                # Get committed offset (last processed)
                committed_offset = await self.consumer.committed(topic_partition)

                if committed_offset is None:
                    committed_offset = 0

                lag = current_offset - committed_offset
                lag_info[str(topic_partition)] = lag

            return lag_info

        except Exception as e:
            logger.error(f"Error getting partition lag: {e}")
            return {}


# ============================================================================
# SINGLETON INSTANCES
# ============================================================================

_producer_instance: Optional[KafkaProducerClient] = None
_consumer_instance: Optional[KafkaConsumerClient] = None


def get_producer() -> KafkaProducerClient:
    """Get or create producer singleton"""
    global _producer_instance
    if _producer_instance is None:
        _producer_instance = KafkaProducerClient()
    return _producer_instance


def get_consumer(topics: list = None, group_id: str = None) -> KafkaConsumerClient:
    """Get or create consumer singleton"""
    global _consumer_instance
    if _consumer_instance is None:
        _consumer_instance = KafkaConsumerClient(topics=topics, group_id=group_id)
    return _consumer_instance


# ============================================================================
# KAFKA MESSAGE SCHEMAS
# ============================================================================

MESSAGE_SCHEMA_INCOMING = {
    "description": "Incoming customer message from any channel",
    "fields": {
        "message_id": "str",
        "customer_id": "str",
        "conversation_id": "str",
        "channel": "str (email|whatsapp|web_form)",
        "content": "str",
        "customer_identifier": "str",
        "identifier_type": "str (email|phone|username)",
        "customer_name": "str",
        "received_at": "ISO timestamp"
    }
}

MESSAGE_SCHEMA_RESPONSE = {
    "description": "Agent response to customer",
    "fields": {
        "message_id": "str",
        "ticket_id": "str",
        "customer_id": "str",
        "conversation_id": "str",
        "channel": "str",
        "message": "str",
        "sentiment_detected": "str",
        "issue_type": "str",
        "sent_at": "ISO timestamp"
    }
}

MESSAGE_SCHEMA_ESCALATION = {
    "description": "Escalation to human agent",
    "fields": {
        "ticket_id": "str",
        "customer_id": "str",
        "conversation_id": "str",
        "escalation_level": "str (low|medium|high|critical)",
        "reason": "str",
        "sla_minutes": "int",
        "escalated_at": "ISO timestamp"
    }
}
