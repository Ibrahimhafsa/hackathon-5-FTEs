"""
WhatsApp Delivery Service

Consumes agent responses from Kafka and sends replies via Twilio WhatsApp API.

Flow:
1. Listen to 'agent-responses' topic
2. Filter for channel == 'whatsapp'
3. Extract customer phone number and message
4. Send WhatsApp reply via Twilio
5. Log success or failure
6. Continue processing next message

Environment Variables:
- TWILIO_ACCOUNT_SID: Twilio account SID
- TWILIO_AUTH_TOKEN: Twilio auth token
- TWILIO_WHATSAPP_NUMBER: WhatsApp number (sender, e.g., +1234567890)
- KAFKA_BROKERS: Kafka brokers (default: kafka:9092)
"""

import os
import sys
import asyncio
import logging
import json
from typing import Optional, Dict, Any
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from kafka_client import get_consumer, KafkaConfig

logger = logging.getLogger(__name__)


# ============================================================================
# TWILIO CONFIGURATION
# ============================================================================

class TwilioConfig:
    """Twilio configuration from environment variables"""

    TWILIO_ACCOUNT_SID = os.getenv("TWILIO_ACCOUNT_SID", "")
    TWILIO_AUTH_TOKEN = os.getenv("TWILIO_AUTH_TOKEN", "")
    TWILIO_WHATSAPP_NUMBER = os.getenv("TWILIO_WHATSAPP_NUMBER", "+1234567890")

    # Consumer Configuration
    KAFKA_CONSUMER_GROUP = os.getenv("KAFKA_CONSUMER_GROUP_WHATSAPP", "whatsapp-delivery")

    @classmethod
    def validate(cls) -> bool:
        """Validate Twilio configuration"""
        if not cls.TWILIO_ACCOUNT_SID or not cls.TWILIO_AUTH_TOKEN:
            logger.warning("⚠ Twilio credentials not fully configured - WhatsApp delivery will fail")
            logger.warning(f"  TWILIO_ACCOUNT_SID: {'✓' if cls.TWILIO_ACCOUNT_SID else '✗'}")
            logger.warning(f"  TWILIO_AUTH_TOKEN: {'✓' if cls.TWILIO_AUTH_TOKEN else '✗'}")
            return True  # Continue with warning

        logger.info(f"Twilio WhatsApp Number: {cls.TWILIO_WHATSAPP_NUMBER}")
        return True


# ============================================================================
# TWILIO WHATSAPP SENDER
# ============================================================================

class TwilioWhatsAppSender:
    """Handles Twilio WhatsApp message sending"""

    def __init__(self):
        """Initialize WhatsApp sender"""
        self.account_sid = TwilioConfig.TWILIO_ACCOUNT_SID
        self.auth_token = TwilioConfig.TWILIO_AUTH_TOKEN
        self.whatsapp_from = TwilioConfig.TWILIO_WHATSAPP_NUMBER
        self.twilio_client = None

        # Try to import Twilio client
        try:
            from twilio.rest import Client
            if self.account_sid and self.auth_token:
                self.twilio_client = Client(self.account_sid, self.auth_token)
                logger.info("✓ Twilio client initialized")
            else:
                logger.warning("⚠ Twilio credentials missing - using stub mode")
        except ImportError:
            logger.warning("⚠ Twilio SDK not installed - using stub mode")
        except Exception as e:
            logger.warning(f"⚠ Failed to initialize Twilio client: {e}")

    def send_whatsapp_message(self, to_number: str, body: str) -> bool:
        """
        Send WhatsApp message via Twilio.

        Args:
            to_number: Recipient phone number (e.g., +1234567890)
            body: Message text

        Returns:
            True if successful, False otherwise
        """
        try:
            logger.info(f"📱 WhatsApp sending... | To: {to_number} | Message length: {len(body)}")

            # Validate phone number
            if not to_number or not to_number.startswith("+"):
                logger.error(f"❌ Invalid phone number format: {to_number}")
                return False

            # Truncate message if too long (WhatsApp doesn't have hard limit, but 4096 chars is safe)
            if len(body) > 4096:
                logger.warning(f"⚠ Message truncated from {len(body)} to 4096 characters")
                body = body[:4096]

            # Send via Twilio if client available
            if self.twilio_client:
                try:
                    # Format phone numbers for Twilio WhatsApp
                    from_whatsapp = f"whatsapp:{self.whatsapp_from}"
                    to_whatsapp = f"whatsapp:{to_number}"

                    # Send message
                    message = self.twilio_client.messages.create(
                        from_=from_whatsapp,
                        body=body,
                        to=to_whatsapp
                    )

                    logger.info(f"✅ WhatsApp message sent successfully | To: {to_number} | SID: {message.sid}")
                    return True

                except Exception as e:
                    logger.error(f"❌ Twilio API error: {e}")
                    return False
            else:
                logger.warning(f"⚠ Twilio client not available - message not sent to {to_number}")
                logger.warning(f"  [STUB] Would send: {body[:100]}...")
                return False

        except Exception as e:
            logger.error(f"❌ Failed to send WhatsApp message: {e}", exc_info=True)
            return False


# ============================================================================
# WHATSAPP DELIVERY SERVICE
# ============================================================================

class WhatsAppDeliveryService:
    """
    Service that consumes agent responses and sends WhatsApp replies.

    Subscribes to 'agent-responses' topic and sends WhatsApp messages to customers.
    """

    def __init__(self):
        """Initialize WhatsApp delivery service"""
        self.consumer = get_consumer(
            topics=[KafkaConfig.TOPIC_AGENT_RESPONSES],
            group_id=TwilioConfig.KAFKA_CONSUMER_GROUP
        )
        self.whatsapp_sender = TwilioWhatsAppSender()
        self.is_running = False

        self.messages_sent = 0
        self.messages_failed = 0
        self.messages_skipped = 0  # Non-WhatsApp messages

        logger.info("WhatsAppDeliveryService initialized")

    async def initialize(self) -> bool:
        """
        Initialize service.

        Returns:
            True if successful
        """
        try:
            logger.info("Initializing WhatsApp delivery service...")

            # Validate Twilio config
            if not TwilioConfig.validate():
                logger.error("Invalid Twilio configuration")
                return False

            # Start Kafka consumer
            logger.info("Starting Kafka consumer for 'agent-responses' topic...")
            if not await self.consumer.start():
                logger.error("Failed to start Kafka consumer")
                return False

            logger.info("✓ WhatsApp delivery service initialized")
            return True

        except Exception as e:
            logger.error(f"Failed to initialize WhatsApp delivery service: {e}", exc_info=True)
            return False

    async def shutdown(self):
        """Shutdown service gracefully"""
        logger.info("Shutting down WhatsApp delivery service...")

        if self.consumer:
            await self.consumer.stop()

        logger.info("WhatsApp delivery service shutdown complete")

    async def process_response(self, response: Dict[str, Any]) -> bool:
        """
        Process agent response and send WhatsApp message.

        Args:
            response: Response message from Kafka

        Returns:
            True if processed (sent or skipped), False if error
        """
        try:
            message_id = response.get("message_id", "unknown")
            channel = response.get("channel", "email")

            # Only process WhatsApp messages
            if channel != "whatsapp":
                logger.debug(f"Skipping non-WhatsApp message ({channel}) | ID: {message_id}")
                self.messages_skipped += 1
                return True  # Not an error, just skip

            logger.info(f"📥 [KAFKA CONSUME] Received WhatsApp response from 'agent-responses' topic: {message_id}")

            # Extract required fields
            customer_phone = response.get("customer_identifier")
            message_text = response.get("message")
            ticket_id = response.get("ticket_id", "unknown")

            # Validate phone number
            if not customer_phone:
                logger.warning(f"⚠ Response {message_id} has no phone number - skipping")
                self.messages_failed += 1
                return False

            if not message_text:
                logger.warning(f"⚠ Response {message_id} has no message content - skipping")
                self.messages_failed += 1
                return False

            logger.debug(f"  Phone: {customer_phone}")
            logger.debug(f"  Ticket: {ticket_id}")
            logger.debug(f"  Message length: {len(message_text)} characters")

            # Send WhatsApp message
            success = self.whatsapp_sender.send_whatsapp_message(
                to_number=customer_phone,
                body=message_text
            )

            if success:
                self.messages_sent += 1
                logger.info(f"✅ [COMPLETE] WhatsApp sent successfully | ID: {message_id} | To: {customer_phone} | Ticket: {ticket_id}")
                return True
            else:
                self.messages_failed += 1
                logger.error(f"❌ [FAILED] WhatsApp delivery failed | ID: {message_id} | To: {customer_phone}")
                return False

        except Exception as e:
            logger.error(f"❌ [ERROR] Failed to process response: {e}", exc_info=True)
            self.messages_failed += 1
            return False

    async def run_consumer_loop(self, max_messages: int = None):
        """
        Main consumer loop - continuously process responses from Kafka.

        Args:
            max_messages: Maximum messages to process (None for infinite)
        """
        if not self.consumer.is_running:
            logger.warning("Kafka consumer not started")
            return

        logger.info("Starting WhatsApp delivery consumer loop...")
        self.is_running = True

        try:
            while self.is_running and (max_messages is None or self.messages_sent + self.messages_failed < max_messages):
                try:
                    # Consume batch of messages
                    messages_processed_batch = await self.consumer.consume_messages(
                        message_handler=self.process_response,
                        timeout_ms=1000
                    )

                    if messages_processed_batch == 0:
                        logger.debug(
                            f"Consumer loop active - "
                            f"sent: {self.messages_sent}, "
                            f"failed: {self.messages_failed}, "
                            f"skipped: {self.messages_skipped}"
                        )
                    else:
                        logger.info(
                            f"Processed {messages_processed_batch} responses "
                            f"(sent: {self.messages_sent}, failed: {self.messages_failed}, skipped: {self.messages_skipped})"
                        )

                except Exception as e:
                    logger.error(f"Error in consumer loop: {e}", exc_info=True)
                    await asyncio.sleep(5)

        except KeyboardInterrupt:
            logger.info("Consumer loop interrupted")
        finally:
            self.is_running = False
            logger.info("Consumer loop stopped")

    def stop(self):
        """Signal to stop consumer loop"""
        logger.info("Stopping WhatsApp delivery service...")
        self.is_running = False

    def get_stats(self) -> Dict[str, Any]:
        """Get service statistics"""
        total = self.messages_sent + self.messages_failed
        return {
            "is_running": self.is_running,
            "messages_sent": self.messages_sent,
            "messages_failed": self.messages_failed,
            "messages_skipped": self.messages_skipped,
            "success_rate": (
                self.messages_sent / total if total > 0 else 0
            ),
            "total_delivered": self.messages_sent,
            "total_processed": total
        }


# ============================================================================
# MAIN ENTRY POINT
# ============================================================================

async def main():
    """Main entry point for running WhatsApp delivery service"""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
    )

    # Validate Kafka config
    if not KafkaConfig.validate():
        logger.error("Invalid Kafka configuration")
        sys.exit(1)

    # Create service
    service = WhatsAppDeliveryService()

    # Initialize
    if not await service.initialize():
        logger.error("Failed to initialize WhatsApp delivery service")
        sys.exit(1)

    # Handle shutdown gracefully
    import signal

    def signal_handler(sig, frame):
        logger.info("Received signal, shutting down...")
        service.stop()

    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)

    try:
        # Run Kafka consumer loop
        await service.run_consumer_loop()

    finally:
        await service.shutdown()
        logger.info("WhatsApp delivery service shut down")


if __name__ == "__main__":
    asyncio.run(main())
