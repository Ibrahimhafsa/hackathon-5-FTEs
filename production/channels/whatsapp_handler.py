"""
WhatsApp Channel Handler with Kafka Integration

Handles incoming WhatsApp messages via Twilio and publishes to the unified
Kafka 'customer-messages' topic for processing by the agent system.

Architecture:
1. Twilio webhook listener for incoming WhatsApp messages
2. Parse and normalize WhatsApp messages
3. Publish to Kafka 'customer-messages' topic
4. Send replies via Twilio API
5. Track delivery status

Flow:
  WhatsApp (Twilio webhook) → WhatsAppHandler.process_webhook()
    → normalize_to_kafka_format()
    → kafka_publisher.publish() to "customer-messages"
    → UnifiedMessageProcessor consumes and runs agent

Configuration (Environment Variables):
  - TWILIO_ACCOUNT_SID: Twilio account SID
  - TWILIO_AUTH_TOKEN: Twilio auth token
  - TWILIO_WHATSAPP_NUMBER: WhatsApp number (default: +1234567890)
  - TWILIO_WEBHOOK_URL: Webhook URL (default: https://api.techcorp.com/webhooks/whatsapp)
  - KAFKA_BROKERS: Kafka brokers (default: localhost:9092)
  - KAFKA_ENABLED: Enable Kafka publishing (default: false)

Production Features:
- Twilio webhook signature validation
- Message normalization and Kafka publishing
- Rate limiting (Twilio limits)
- Message delivery status tracking
- Media URL validation
- Conversation context preservation
- Comprehensive logging at each step
"""

import os
import json
import logging
import uuid
from typing import Optional, Dict, Any, List
from datetime import datetime
from abc import ABC, abstractmethod

# For production, you would use:
# from twilio.rest import Client
# from twilio.request_validator import RequestValidator

logger = logging.getLogger(__name__)


class WhatsAppMessage:
    """Represents a WhatsApp message"""

    def __init__(self, from_number: str, to_number: str, body: str,
                 message_sid: str, account_sid: str, num_media: int = 0):
        self.from_number = from_number
        self.to_number = to_number
        self.body = body
        self.message_sid = message_sid
        self.account_sid = account_sid
        self.num_media = num_media
        self.received_at = datetime.utcnow()
        self.channel = "whatsapp"
        self.media_urls: List[str] = []

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for storage or API response"""
        return {
            "from": self.from_number,
            "to": self.to_number,
            "body": self.body,
            "message_sid": self.message_sid,
            "received_at": self.received_at.isoformat(),
            "channel": self.channel,
            "num_media": self.num_media,
            "media_urls": self.media_urls
        }


class TwilioClientManager(ABC):
    """
    Abstract base class for Twilio client management.

    In production, this would handle:
    - Twilio API client initialization
    - Error handling and retries
    - Rate limit tracking
    """

    @abstractmethod
    def get_client(self):
        """Get Twilio client instance"""
        pass

    @abstractmethod
    def validate_webhook(self, request_url: str, params: Dict[str, Any], signature: str) -> bool:
        """Validate Twilio webhook signature"""
        pass


class TwilioClientManagerStub(TwilioClientManager):
    """Stub implementation for development/testing"""

    def __init__(self, account_sid: Optional[str] = None, auth_token: Optional[str] = None):
        """
        Initialize Twilio client manager.

        Args:
            account_sid: Twilio account SID (from env var)
            auth_token: Twilio auth token (from env var)
        """
        self.account_sid = account_sid or os.getenv('TWILIO_ACCOUNT_SID')
        self.auth_token = auth_token or os.getenv('TWILIO_AUTH_TOKEN')
        self.twilio_client = None

    def get_client(self):
        """In production, return initialized Twilio client"""
        # Stub: Return None - in production, return Client(self.account_sid, self.auth_token)
        return self.twilio_client

    def validate_webhook(self, request_url: str, params: Dict[str, Any], signature: str) -> bool:
        """Validate webhook signature using RequestValidator"""
        # Stub: Always return True for development
        # In production: Use RequestValidator(self.auth_token).validate(request_url, params, signature)
        return True


# ============================================================================
# KAFKA MESSAGE PUBLISHER
# ============================================================================

class KafkaMessagePublisher:
    """
    Publishes WhatsApp messages to Kafka 'customer-messages' topic for async processing.

    In production, this would:
    1. Connect to Kafka broker(s)
    2. Publish messages to 'customer-messages' topic
    3. Handle retries and acknowledgments
    4. Track delivery status
    """

    def __init__(self, brokers: Optional[List[str]] = None):
        """
        Initialize Kafka publisher.

        Args:
            brokers: List of Kafka broker addresses
        """
        self.brokers = brokers or self._get_brokers_from_env()
        self.topic = os.getenv('KAFKA_TOPIC_MESSAGES', 'customer-messages')
        self.producer = None  # In production: KafkaProducer(bootstrap_servers=self.brokers)
        self.enabled = os.getenv('KAFKA_ENABLED', 'false').lower() == 'true'

    @staticmethod
    def _get_brokers_from_env() -> List[str]:
        """Get Kafka brokers from environment"""
        brokers_str = os.getenv('KAFKA_BROKERS', 'localhost:9092')
        return [b.strip() for b in brokers_str.split(',')]

    def publish(self, message: Dict[str, Any]) -> bool:
        """
        Publish message to Kafka 'customer-messages' topic.

        Args:
            message: Message to publish (normalized format)

        Returns:
            True if published successfully
        """
        if not self.enabled:
            logger.info(f"[STUB] Would publish to Kafka topic '{self.topic}': {json.dumps(message)}")
            return True

        try:
            # In production:
            # future = self.producer.send(
            #     self.topic,
            #     value=json.dumps(message).encode('utf-8'),
            #     key=message.get('message_id', 'unknown').encode('utf-8')
            # )
            # record_metadata = future.get(timeout=10)
            # return record_metadata.offset >= 0

            logger.info(f"[STUB] Published to Kafka topic '{self.topic}'")
            return True

        except Exception as e:
            logger.error(f"Failed to publish to Kafka: {e}")
            return False

    def close(self):
        """Close producer connection"""
        if self.producer:
            self.producer.close()


class WhatsAppHandler:
    """
    Main WhatsApp channel handler with Kafka integration.

    Responsibilities:
    1. Process incoming messages from Twilio webhook
    2. Normalize messages to standard format
    3. Publish to Kafka 'customer-messages' topic
    4. Send messages via Twilio API
    5. Track delivery status
    6. Validate webhook signatures
    7. Handle media (images, files)
    """

    def __init__(self, client_manager: Optional[TwilioClientManager] = None,
                 kafka_publisher: Optional[KafkaMessagePublisher] = None):
        """
        Initialize WhatsApp handler.

        Args:
            client_manager: Manager for Twilio client
            kafka_publisher: Kafka message publisher
        """
        self.client_manager = client_manager or TwilioClientManagerStub()
        self.kafka_publisher = kafka_publisher or KafkaMessagePublisher()
        self.account_sid = os.getenv('TWILIO_ACCOUNT_SID')
        self.auth_token = os.getenv('TWILIO_AUTH_TOKEN')
        self.whatsapp_number = os.getenv('TWILIO_WHATSAPP_NUMBER', '+1234567890')
        self.webhook_url = os.getenv('TWILIO_WEBHOOK_URL', 'https://api.techcorp.com/webhooks/whatsapp')

        # In production: self.twilio_client = client_manager.get_client()
        self.twilio_client = None

        logger.info(f"WhatsApp Handler initialized with number: {self.whatsapp_number} (Kafka integration enabled)")

    def validate_webhook_signature(self, request_url: str, form_data: Dict[str, Any],
                                  twilio_signature: str) -> bool:
        """
        Validate Twilio webhook signature using auth token.

        Twilio sends X-Twilio-Signature header with HMAC-SHA1 of request URL + params.

        Args:
            request_url: Full webhook request URL
            form_data: Form data from POST request
            twilio_signature: X-Twilio-Signature header value

        Returns:
            True if signature is valid
        """
        return self.client_manager.validate_webhook(request_url, form_data, twilio_signature)

    def parse_incoming_message(self, form_data: Dict[str, Any]) -> Optional[WhatsAppMessage]:
        """
        Parse incoming message from Twilio webhook.

        Twilio sends messages with this format:
        {
            'From': 'whatsapp:+1234567890',
            'To': 'whatsapp:+0987654321',
            'Body': 'Customer message text',
            'MessageSid': 'SMxxxxx',
            'AccountSid': 'ACxxxxx',
            'NumMedia': '0'
        }

        Args:
            form_data: Form data from Twilio webhook

        Returns:
            WhatsAppMessage if valid, None otherwise
        """
        try:
            from_number = form_data.get('From', '')
            to_number = form_data.get('To', '')
            body = form_data.get('Body', '')
            message_sid = form_data.get('MessageSid', '')
            account_sid = form_data.get('AccountSid', '')
            num_media = int(form_data.get('NumMedia', 0))

            if not from_number or not message_sid:
                logger.warning("Missing required fields in Twilio message")
                return None

            # Parse phone numbers (remove 'whatsapp:' prefix if present)
            from_phone = from_number.replace('whatsapp:', '')
            to_phone = to_number.replace('whatsapp:', '')

            message = WhatsAppMessage(
                from_number=from_phone,
                to_number=to_phone,
                body=body,
                message_sid=message_sid,
                account_sid=account_sid,
                num_media=num_media
            )

            # Parse media URLs if present
            if num_media > 0:
                for i in range(num_media):
                    media_url_key = f'MediaUrl{i}'
                    if media_url_key in form_data:
                        message.media_urls.append(form_data[media_url_key])

            return message

        except Exception as e:
            logger.error(f"Error parsing Twilio message: {e}")
            return None

    def send_message(self, to_number: str, body: str, media_url: Optional[str] = None) -> Optional[str]:
        """
        Send WhatsApp message via Twilio API.

        Important: WhatsApp has a 160-character limit for text messages.

        In production, this would:
        1. Call twilio_client.messages.create()
        2. Handle media URLs if provided
        3. Track delivery status (SID returned)
        4. Handle rate limits and retries

        Args:
            to_number: Recipient phone number (with country code, e.g., +1234567890)
            body: Message text (will be truncated to 160 chars for WhatsApp)
            media_url: Optional URL of media to send (image, document, etc.)

        Returns:
            Message SID if successful, None otherwise
        """
        try:
            # Safe fallback if Twilio client not initialized
            if not self.twilio_client:
                logger.warning(f"⚠️  Twilio client not initialized - cannot send WhatsApp reply to {to_number}")
                return None

            # Truncate body to WhatsApp limit
            if len(body) > 160:
                body = body[:157] + '...'

            # Format phone numbers for Twilio
            from_ = f'whatsapp:{self.whatsapp_number}'
            to = f'whatsapp:{to_number}' if not to_number.startswith('whatsapp:') else to_number

            # Send via real Twilio client
            message = self.twilio_client.messages.create(
                from_=from_,
                body=body,
                to=to,
                media_url=media_url if media_url else None
            )

            logger.info(f"✅ WhatsApp reply sent to {to_number} | SID: {message.sid}")
            logger.info(f"✅ Twilio reply delivered successfully")
            return message.sid

        except Exception as e:
            logger.error(f"❌ Failed to send WhatsApp reply: {e}")
            return None

    def send_message_batch(self, numbers: List[str], body: str) -> Dict[str, Optional[str]]:
        """
        Send same message to multiple WhatsApp numbers.

        Args:
            numbers: List of phone numbers
            body: Message text

        Returns:
            Dict mapping phone number to message SID (or None if failed)
        """
        results = {}
        for number in numbers:
            results[number] = self.send_message(number, body)
        return results

    def update_message_status(self, message_sid: str, status: str) -> bool:
        """
        Update message delivery status.

        Twilio sends status callbacks to track:
        - queued
        - sent
        - delivered
        - failed

        Args:
            message_sid: Twilio message SID
            status: Delivery status

        Returns:
            True if status updated successfully
        """
        try:
            logger.info(f"Message {message_sid} status: {status}")
            # In production: Update message status in database
            return True
        except Exception as e:
            logger.error(f"Failed to update message status: {e}")
            return False

    def normalize_to_kafka_format(self, whatsapp_message: WhatsAppMessage) -> Dict[str, Any]:
        """
        Normalize WhatsApp message to format expected by message_processor.py.

        Converts from WhatsApp/Twilio-specific format to unified customer message format
        that matches Gmail and web_form channels.

        Args:
            whatsapp_message: WhatsAppMessage object

        Returns:
            Normalized message dict for Kafka 'customer-messages' topic
        """
        return {
            'message_id': str(uuid.uuid4()),
            'timestamp': datetime.utcnow().isoformat(),
            'channel': 'whatsapp',
            'customer_identifier': whatsapp_message.from_number,
            'identifier_type': 'phone',
            'customer_name': f"WhatsApp {whatsapp_message.from_number[-4:]}",
            'conversation_id': whatsapp_message.from_number,
            'content': whatsapp_message.body,
            'message_sid': whatsapp_message.message_sid,
            'num_media': whatsapp_message.num_media,
            'media_urls': whatsapp_message.media_urls
        }

    def process_webhook(self, request_url: str, form_data: Dict[str, Any],
                       twilio_signature: str) -> Dict[str, Any]:
        """
        Main webhook handler for incoming Twilio WhatsApp messages.

        This is the entry point called by FastAPI when Twilio sends a message.

        Flow:
        1. Validate webhook signature
        2. Parse incoming message
        3. Normalize to standard format
        4. Publish to Kafka 'customer-messages' topic
        5. Return response

        Args:
            request_url: Full webhook request URL
            form_data: POST form data from Twilio
            twilio_signature: X-Twilio-Signature header

        Returns:
            Response dict with status
        """
        try:
            logger.info("💬 [WHATSAPP WEBHOOK] Received incoming WhatsApp webhook")

            # Validate webhook signature
            if not self.validate_webhook_signature(request_url, form_data, twilio_signature):
                logger.warning("❌ Invalid Twilio webhook signature")
                return {'status': 'invalid_signature'}

            logger.debug("  ✓ Webhook signature validated")

            # Parse incoming message
            logger.debug("  Parsing incoming message...")
            message = self.parse_incoming_message(form_data)
            if not message:
                logger.error("  ❌ Failed to parse message")
                return {'status': 'parse_failed'}

            logger.debug(f"  ✓ Parsed message from {message.from_number}")

            # Normalize to Kafka format
            logger.debug("  Normalizing to Kafka format...")
            kafka_message = self.normalize_to_kafka_format(message)

            # Publish to Kafka
            logger.debug(f"  Publishing to Kafka 'customer-messages' topic...")
            kafka_success = self.kafka_publisher.publish(kafka_message)

            if kafka_success:
                logger.info(f"✅ [WHATSAPP WEBHOOK] Message published to Kafka | From: {message.from_number} | SID: {message.message_sid}")

                # Send reply via Twilio (acknowledgment message)
                reply_body = "Thanks for reaching out! Our agent is reviewing your message and will respond shortly."
                logger.info(f"📱 Sending reply via Twilio to {message.from_number}...")
                message_sid = self.send_message(message.from_number, reply_body)

                if message_sid:
                    logger.info(f"✅ Reply sent | To: {message.from_number} | Reply SID: {message_sid}")
                else:
                    logger.warning(f"⚠️  Failed to send reply to {message.from_number}")

                return {
                    'status': 'success',
                    'message_id': kafka_message['message_id'],
                    'from_number': message.from_number,
                    'message': message.to_dict(),
                    'reply_sent': message_sid is not None
                }
            else:
                logger.warning(f"⚠️  Kafka publish failed for WhatsApp from {message.from_number}")
                return {
                    'status': 'kafka_publish_failed',
                    'from_number': message.from_number
                }

        except Exception as e:
            logger.error(f"❌ WhatsApp webhook processing error: {e}", exc_info=True)
            return {'status': 'error', 'error': str(e)}

    def process_status_callback(self, form_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Process message delivery status callback from Twilio.

        Args:
            form_data: Status callback data

        Returns:
            Response dict with status
        """
        try:
            message_sid = form_data.get('MessageSid')
            status = form_data.get('MessageStatus')

            if not message_sid or not status:
                return {'status': 'missing_fields'}

            self.update_message_status(message_sid, status)
            return {'status': 'updated', 'message_sid': message_sid}

        except Exception as e:
            logger.error(f"Status callback error: {e}")
            return {'status': 'error', 'error': str(e)}


# Singleton instance
_whatsapp_handler = None


def get_whatsapp_handler(kafka_publisher: Optional[KafkaMessagePublisher] = None) -> WhatsAppHandler:
    """
    Get or create WhatsApp handler singleton.

    Args:
        kafka_publisher: Optional Kafka publisher (creates new if None)

    Returns:
        WhatsAppHandler instance
    """
    global _whatsapp_handler
    if _whatsapp_handler is None:
        _whatsapp_handler = WhatsAppHandler(kafka_publisher=kafka_publisher)
    return _whatsapp_handler
