"""
Unified Message Processor

Main worker that:
- Consumes customer messages from Kafka
- Runs the CustomerSuccessAgent
- Publishes responses back to Kafka
- Handles errors and retries
- Tracks metrics

Runs as background worker/service.
"""

import os
import sys
import asyncio
import logging
from typing import Optional, Dict, Any
from datetime import datetime
import asyncpg

# Add production to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from agent import create_agent, CustomerMessage
from kafka_client import get_producer, get_consumer, KafkaConfig
from database.queries import (
    get_or_create_customer,
    get_or_create_conversation,
    save_message,
    record_metric
)

logger = logging.getLogger(__name__)


# ============================================================================
# MESSAGE PROCESSOR
# ============================================================================

class UnifiedMessageProcessor:
    """
    Main message processor that orchestrates the complete pipeline:

    1. Consume message from Kafka (customer-messages topic)
    2. Get/create customer in database
    3. Get/create conversation in database
    4. Run CustomerSuccessAgent
    5. Save response to database
    6. Publish response to Kafka (agent-responses topic)
    7. If escalated, publish to escalations topic
    8. Record metrics
    """

    def __init__(
        self,
        database_dsn: str = None,
        openai_api_key: str = None,
        kafka_enabled: bool = True
    ):
        """
        Initialize message processor.

        Args:
            database_dsn: PostgreSQL connection string
            openai_api_key: OpenAI API key
            kafka_enabled: Whether to use Kafka (False for testing)
        """
        self.database_dsn = database_dsn or os.getenv(
            "DATABASE_URL",
            "postgresql://techcorp:changeme@localhost/customer_success_fte"
        )
        self.openai_api_key = openai_api_key or os.getenv("OPENAI_API_KEY")
        self.kafka_enabled = kafka_enabled

        self.agent = None
        self.db_pool: Optional[asyncpg.Pool] = None
        self.producer = get_producer()
        self.consumer = get_consumer()

        self.is_running = False
        self.messages_processed = 0
        self.messages_failed = 0

        logger.info("UnifiedMessageProcessor initialized")

    async def initialize(self) -> bool:
        """
        Initialize all components.

        Returns:
            True if successful
        """
        try:
            logger.info("Initializing message processor...")

            # Initialize database pool
            logger.info("Connecting to database...")
            try:
                self.db_pool = await asyncpg.create_pool(
                    self.database_dsn,
                    min_size=5,
                    max_size=20,
                    timeout=10
                )
            except Exception as e:
                logger.error(f"Failed to connect to database: {e}")
                return False

            # Initialize agent (graceful fallback if API key missing)
            logger.info("Initializing agent...")
            try:
                if not self.openai_api_key:
                    logger.warning("⚠ OPENAI_API_KEY not set - agent will not process messages")
                    logger.warning("  Set OPENAI_API_KEY environment variable to enable agent")
                    self.agent = None
                else:
                    self.agent = await create_agent(
                        database_dsn=self.database_dsn,
                        openai_api_key=self.openai_api_key
                    )
                    logger.info("✓ Agent initialized successfully")

            except ValueError as e:
                logger.warning(f"⚠ Agent initialization skipped: {e}")
                self.agent = None
            except Exception as e:
                logger.error(f"Failed to initialize agent: {e}")
                return False

            # Initialize Kafka if enabled
            if self.kafka_enabled:
                logger.info("Initializing Kafka producer...")
                if not await self.producer.start():
                    logger.error("Failed to start Kafka producer")
                    return False

                logger.info("Initializing Kafka consumer...")
                if not await self.consumer.start():
                    logger.error("Failed to start Kafka consumer")
                    return False

            logger.info("✓ Message processor initialized successfully")
            if not self.agent:
                logger.warning("⚠ WARNING: Agent is disabled - messages will not be processed")
            return True

        except Exception as e:
            logger.error(f"Failed to initialize message processor: {e}", exc_info=True)
            return False

    async def shutdown(self):
        """Shutdown all components gracefully"""
        logger.info("Shutting down message processor...")

        if self.producer and self.kafka_enabled:
            await self.producer.stop()

        if self.consumer and self.kafka_enabled:
            await self.consumer.stop()

        if self.agent:
            await self.agent.close()

        if self.db_pool:
            await self.db_pool.close()

        logger.info("Message processor shutdown complete")

    async def process_message(self, message: Dict[str, Any]) -> bool:
        """
        Process single customer message from Kafka topic 'customer-messages'.

        Complete flow:
        1. Consume from topic: customer-messages
        2. Extract/validate customer info
        3. Get/create customer in database
        4. Get/create conversation in database
        5. Save incoming message to database
        6. Run agent.process_message()
        7. Save agent response to database
        8. Publish to topic: agent-responses
        9. If escalated, publish to topic: escalations
        10. Record metrics

        Args:
            message: Kafka message dict from 'customer-messages' topic

        Returns:
            True if successful
        """
        try:
            message_id = message.get("message_id", "unknown")
            logger.info(f"📥 [KAFKA CONSUME] Received message from 'customer-messages' topic: {message_id}")

            # Step 1: Extract and validate customer info from message
            customer_identifier = message.get("customer_identifier")
            identifier_type = message.get("identifier_type")
            customer_name = message.get("customer_name", "Customer")
            channel = message.get("channel", "email")

            if not customer_identifier or not identifier_type:
                logger.error(f"❌ Message {message_id} missing customer identifier - cannot process")
                self.messages_failed += 1
                return False

            logger.debug(f"  Customer: {customer_identifier} ({identifier_type}) | Channel: {channel}")

            # Step 2: Get or create customer in database
            logger.debug(f"  Looking up/creating customer in database...")
            customer_id = await get_or_create_customer(
                pool=self.db_pool,
                identifier=customer_identifier,
                identifier_type=identifier_type,
                customer_name=customer_name
            )
            logger.debug(f"  ✓ Customer ID: {customer_id}")

            # Step 3: Get or create conversation
            conversation_id = message.get("conversation_id")

            conversation_id = await get_or_create_conversation(
                pool=self.db_pool,
                customer_id=customer_id,
                conversation_id=conversation_id,
                channel=channel
            )
            logger.debug(f"  ✓ Conversation ID: {conversation_id}")

            # Step 4: Save incoming message to database
            logger.debug(f"  Saving incoming message to database...")
            incoming_message_id = await save_message(
                pool=self.db_pool,
                conversation_id=conversation_id,
                customer_id=customer_id,
                content=message.get("content", ""),
                channel=channel,
                from_customer=True,
                sentiment="neutral",
                is_response=False
            )
            logger.debug(f"  ✓ Saved incoming message ID: {incoming_message_id}")

            # Step 5: Run agent (or fallback if not initialized)
            logger.info(f"⚙️  [AGENT PROCESS] Starting agent processing for message {message_id}")
            if not self.agent:
                logger.warning(f"⚠️  Agent not initialized - creating fallback escalation response")
                agent_response = self._create_fallback_response(
                    message=message,
                    conversation_id=conversation_id,
                    customer_id=customer_id,
                    channel=channel
                )
            else:
                logger.debug(f"  Calling agent.process_message() with CustomerMessage...")
                agent_response = await self.agent.process_message(
                    CustomerMessage(
                        content=message.get("content", ""),
                        channel=channel,
                        customer_identifier=customer_identifier,
                        identifier_type=identifier_type,
                        customer_name=customer_name,
                        conversation_id=conversation_id
                    )
                )
                logger.debug(f"  ✓ Agent processing complete")

            logger.info(f"✓ [AGENT RESPONSE] Status: {agent_response.status} | Ticket: {agent_response.ticket_id} | Escalate: {agent_response.should_escalate}")

            # Step 6: Save agent response to database
            logger.debug(f"  Saving agent response to database...")
            response_message_id = await save_message(
                pool=self.db_pool,
                conversation_id=conversation_id,
                customer_id=customer_id,
                content=agent_response.message,
                channel=channel,
                from_customer=False,
                sentiment=agent_response.sentiment_detected,
                issue_type=agent_response.issue_type,
                is_response=True
            )
            logger.debug(f"  ✓ Saved response message ID: {response_message_id}")

            # Step 7: Publish response to Kafka topic 'agent-responses'
            if self.kafka_enabled:
                logger.debug(f"  Publishing response to Kafka 'agent-responses' topic...")
                response_payload = {
                    "message_id": response_message_id,
                    "ticket_id": agent_response.ticket_id,
                    "customer_id": customer_id,
                    "customer_identifier": customer_identifier,
                    "customer_name": customer_name,
                    "conversation_id": conversation_id,
                    "channel": channel,
                    "message": agent_response.message,
                    "sentiment_detected": agent_response.sentiment_detected,
                    "issue_type": agent_response.issue_type,
                    "tools_used": agent_response.tools_used,
                    "sent_at": datetime.utcnow().isoformat()
                }

                await self.producer.send_agent_response(
                    customer_id=customer_id,
                    response_data=response_payload
                )
                logger.info(f"📤 [KAFKA PUBLISH] Published to 'agent-responses' topic | Ticket: {agent_response.ticket_id}")

                # Step 8: If escalated, also publish to escalations topic
                if agent_response.should_escalate:
                    logger.debug(f"  Message is escalated - publishing to 'escalations' topic...")
                    escalation_payload = {
                        "ticket_id": agent_response.ticket_id,
                        "customer_id": customer_id,
                        "conversation_id": conversation_id,
                        "escalation_level": "high",
                        "reason": agent_response.escalation_reason or "Customer issue requires human intervention",
                        "sla_minutes": 60
                    }

                    await self.producer.send_escalation(
                        customer_id=customer_id,
                        escalation_data=escalation_payload
                    )
                    logger.info(f"📤 [KAFKA PUBLISH] Published to 'escalations' topic | Reason: {agent_response.escalation_reason}")

            # Step 9: Record metrics
            logger.debug(f"  Recording metrics...")
            await record_metric(
                pool=self.db_pool,
                agent_id="system-agent",
                metric_type="message_processed",
                metric_value=1
            )

            if agent_response.status == "success":
                await record_metric(
                    pool=self.db_pool,
                    agent_id="system-agent",
                    metric_type="message_responded",
                    metric_value=1
                )

            self.messages_processed += 1
            logger.info(f"✅ [COMPLETE] Message {message_id} → Ticket {agent_response.ticket_id} | Processed: {self.messages_processed}, Failed: {self.messages_failed}")
            return True

        except Exception as e:
            logger.error(f"❌ [ERROR] Failed to process message: {e}", exc_info=True)
            self.messages_failed += 1
            return False


    async def run_consumer_loop(self, max_messages: int = None):
        """
        Main consumer loop - continuously process messages from Kafka.

        Args:
            max_messages: Maximum messages to process (None for infinite)
        """
        if not self.kafka_enabled:
            logger.warning("Kafka disabled, cannot run consumer loop")
            return

        if not self.consumer.is_running:
            logger.warning("Kafka consumer not started - cannot process messages")
            return

        logger.info("Starting consumer loop...")
        self.is_running = True

        try:
            while self.is_running and (max_messages is None or self.messages_processed < max_messages):
                try:
                    # Consume batch of messages
                    messages_processed_batch = await self.consumer.consume_messages(
                        message_handler=self.process_message,
                        timeout_ms=1000
                    )

                    if messages_processed_batch == 0:
                        # No messages available, just log status
                        logger.debug(
                            f"Consumer loop active - "
                            f"total: {self.messages_processed}, "
                            f"failed: {self.messages_failed}"
                        )
                    else:
                        logger.info(
                            f"Processed {messages_processed_batch} messages "
                            f"(total: {self.messages_processed}, failed: {self.messages_failed})"
                        )

                    # Check for partition lag
                    lag = await self.consumer.get_partition_lag()
                    if lag:
                        logger.debug(f"Partition lag: {lag}")

                except Exception as e:
                    logger.error(f"Error in consumer loop: {e}", exc_info=True)
                    await asyncio.sleep(5)  # Back off on error

        except KeyboardInterrupt:
            logger.info("Consumer loop interrupted")
        finally:
            self.is_running = False
            logger.info("Consumer loop stopped")

    def stop(self):
        """Signal to stop consumer loop"""
        logger.info("Stopping message processor...")
        self.is_running = False

    async def process_single_message(self, message: Dict[str, Any]) -> Dict[str, Any]:
        """
        Process single message (for API/sync use).

        Args:
            message: Message dict

        Returns:
            Result dict
        """
        try:
            success = await self.process_message(message)
            return {
                "success": success,
                "message": "Processed successfully" if success else "Processing failed"
            }
        except Exception as e:
            logger.error(f"Error: {e}")
            return {
                "success": False,
                "message": str(e)
            }

    def _create_fallback_response(
        self,
        message: Dict[str, Any],
        conversation_id: str,
        customer_id: str,
        channel: str
    ) -> object:
        """Create fallback response when agent is not available"""
        from agent import AgentResponse

        return AgentResponse(
            status="escalated",
            message="Our system is temporarily unable to process your request automatically. Our support team has been notified and will respond shortly.",
            ticket_id=f"TKT-{datetime.utcnow().strftime('%Y%m%d%H%M%S')}",
            conversation_id=conversation_id,
            should_escalate=True,
            sentiment_detected="neutral",
            issue_type="general_inquiry",
            channel=channel,
            tools_used=[],
            escalation_reason="Agent unavailable - automatic escalation to human"
        )

    def get_stats(self) -> Dict[str, Any]:
        """Get processor statistics"""
        return {
            "is_running": self.is_running,
            "messages_processed": self.messages_processed,
            "messages_failed": self.messages_failed,
            "success_rate": (
                self.messages_processed / (self.messages_processed + self.messages_failed)
                if (self.messages_processed + self.messages_failed) > 0
                else 0
            )
        }


# ============================================================================
# MAIN ENTRY POINT
# ============================================================================

async def main():
    """Main entry point for running message processor as service"""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
    )

    # Validate Kafka config
    if not KafkaConfig.validate():
        logger.error("Invalid Kafka configuration")
        sys.exit(1)

    # Create processor
    processor = UnifiedMessageProcessor(
        kafka_enabled=True
    )

    # Initialize
    if not await processor.initialize():
        logger.error("Failed to initialize processor")
        sys.exit(1)

    # Handle shutdown gracefully
    import signal

    def signal_handler(sig, frame):
        logger.info("Received signal, shutting down...")
        processor.stop()

    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)

    try:
        # Run Kafka consumer loop (Kafka is required, no fallback)
        await processor.run_consumer_loop()

    finally:
        await processor.shutdown()
        logger.info("Processor shut down")


if __name__ == "__main__":
    asyncio.run(main())
