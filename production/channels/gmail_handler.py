"""
Gmail Channel Handler with Kafka Integration

Handles incoming Gmail messages through Google Cloud Pub/Sub webhooks and publishes
to the unified Kafka 'customer-messages' topic for processing by the agent system.

Architecture:
1. Gmail Pub/Sub webhook listener for incoming emails
2. Parse and normalize Gmail messages
3. Publish to Kafka 'customer-messages' topic
4. Send replies via Gmail API
5. Maintain conversation threading

Flow:
  Gmail (Pub/Sub webhook) → GmailHandler.process_webhook()
    → normalize_to_kafka_format()
    → kafka_publisher.publish() to "customer-messages"
    → UnifiedMessageProcessor consumes and runs agent

Configuration (Environment Variables):
  - GMAIL_SERVICE_ACCOUNT_JSON: Path to Google service account JSON
  - GMAIL_API_KEY: Gmail API key
  - GMAIL_CLIENT_ID: OAuth client ID
  - GMAIL_CLIENT_SECRET: OAuth client secret
  - GMAIL_WEBHOOK_SECRET: Webhook signature verification secret
  - SUPPORT_EMAIL: Support email address (default: support@techcorp.com)
  - KAFKA_BROKERS: Kafka brokers (default: localhost:9092)
  - KAFKA_ENABLED: Enable Kafka publishing (default: false)

Production Features:
- Google Cloud Pub/Sub webhook processing
- Base64 decoding of Gmail messages
- Conversation threading via Message-ID and In-Reply-To headers
- Credential refresh handling
- Kafka message normalization and publishing
- Comprehensive logging at each step
"""

import json
import os
import base64
import uuid
from typing import Optional, Dict, Any, List
from datetime import datetime
import logging
from abc import ABC, abstractmethod

# For production, you would use:
# from google.oauth2.service_account import Credentials
# from google.auth.transport.requests import Request
# from google.api_core.retry import Retry
# from googleapiclient.discovery import build

logger = logging.getLogger(__name__)


class GmailWebhookMessage:
    """Represents a Gmail message received via Pub/Sub webhook"""

    def __init__(self, message_id: str, from_address: str, to_address: str,
                 subject: str, body: str, thread_id: str, in_reply_to: Optional[str] = None):
        self.message_id = message_id
        self.from_address = from_address
        self.to_address = to_address
        self.subject = subject
        self.body = body
        self.thread_id = thread_id
        self.in_reply_to = in_reply_to
        self.received_at = datetime.utcnow()
        self.channel = "email"

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for storage or API response"""
        return {
            "message_id": self.message_id,
            "from": self.from_address,
            "to": self.to_address,
            "subject": self.subject,
            "body": self.body,
            "thread_id": self.thread_id,
            "in_reply_to": self.in_reply_to,
            "received_at": self.received_at.isoformat(),
            "channel": self.channel
        }


class GmailCredentialManager(ABC):
    """
    Abstract base class for Gmail credential management.

    In production, this would handle:
    - Service account authentication
    - Token refresh
    - Rate limit tracking
    """

    @abstractmethod
    def get_credentials(self):
        """Get valid Gmail API credentials"""
        pass

    @abstractmethod
    def refresh_if_needed(self):
        """Refresh credentials if they're expired"""
        pass


class GmailCredentialManagerStub(GmailCredentialManager):
    """Stub implementation for development/testing"""

    def __init__(self, service_account_json: Optional[str] = None):
        """
        Initialize credential manager.

        Args:
            service_account_json: Path to service account JSON (from env var)
        """
        self.service_account_path = service_account_json or os.getenv('GMAIL_SERVICE_ACCOUNT_JSON')
        self.credentials = None
        self.credentials_expired_at = None

    def get_credentials(self):
        """In production, return actual Google credentials"""
        # Stub: Return None - in production, return google.oauth2 credentials
        return self.credentials

    def refresh_if_needed(self):
        """In production, refresh Google OAuth token"""
        # Stub implementation
        pass


# ============================================================================
# KAFKA MESSAGE PUBLISHER
# ============================================================================

class KafkaMessagePublisher:
    """
    Publishes Gmail messages to Kafka 'customer-messages' topic for async processing.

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


class GmailHandler:
    """
    Main Gmail channel handler with Kafka integration.

    Responsibilities:
    1. Process incoming messages from Gmail webhook
    2. Normalize messages to standard format
    3. Publish to Kafka 'customer-messages' topic
    4. Send replies via Gmail API
    5. Manage conversation threads
    6. Handle errors and retries
    """

    def __init__(self, credentials_manager: Optional[GmailCredentialManager] = None,
                 kafka_publisher: Optional[KafkaMessagePublisher] = None):
        """
        Initialize Gmail handler.

        Args:
            credentials_manager: Manager for Gmail API credentials
            kafka_publisher: Kafka message publisher
        """
        self.credentials_manager = credentials_manager or GmailCredentialManagerStub()
        self.kafka_publisher = kafka_publisher or KafkaMessagePublisher()
        self.api_key = os.getenv('GMAIL_API_KEY')
        self.client_id = os.getenv('GMAIL_CLIENT_ID')
        self.client_secret = os.getenv('GMAIL_CLIENT_SECRET')
        self.webhook_secret = os.getenv('GMAIL_WEBHOOK_SECRET', 'dev-webhook-secret')
        self.support_email = os.getenv('SUPPORT_EMAIL', 'support@techcorp.com')

        # In production, initialize Gmail API client:
        # self.gmail_service = build('gmail', 'v1', credentials=self.credentials_manager.get_credentials())
        self.gmail_service = None

        logger.info("Gmail Handler initialized with Kafka integration")

    def validate_webhook_signature(self, request_body: str, signature: str) -> bool:
        """
        Validate incoming webhook signature.

        In production, this would verify HMAC-SHA256 signature from Google Cloud Pub/Sub.

        Args:
            request_body: Raw request body
            signature: X-Goog-Cloud-Pub-Sub-Signature header value

        Returns:
            True if signature is valid
        """
        # Stub: Always return True for development
        # In production: Use google.auth.jwt.decode with webhook_secret
        return True

    def parse_pubsub_message(self, pubsub_message: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """
        Parse Gmail Pub/Sub message.

        Google Cloud Pub/Sub sends messages with this format:
        {
            "message": {
                "attributes": {
                    "emailAddress": "customer@example.com"
                },
                "data": "base64-encoded-history-id",
                "messageId": "message-id"
            }
        }

        Args:
            pubsub_message: Raw Pub/Sub message

        Returns:
            Decoded message info or None if invalid
        """
        try:
            message = pubsub_message.get('message', {})
            attributes = message.get('attributes', {})
            data = message.get('data', '')

            email_address = attributes.get('emailAddress')
            if not email_address:
                logger.warning("No emailAddress in Pub/Sub message attributes")
                return None

            # Decode base64-encoded history ID
            try:
                history_id = base64.b64decode(data).decode('utf-8')
            except Exception as e:
                logger.error(f"Failed to decode Pub/Sub data: {e}")
                history_id = None

            return {
                'email_address': email_address,
                'history_id': history_id,
                'message_id': message.get('messageId')
            }
        except Exception as e:
            logger.error(f"Error parsing Pub/Sub message: {e}")
            return None

    def fetch_message_from_history(self, email_address: str, history_id: str) -> Optional[GmailWebhookMessage]:
        """
        Fetch actual message details using history ID.

        In production, this would:
        1. Call gmail_service.users().history().list()
        2. Parse the history record to get message ID
        3. Call gmail_service.users().messages().get()
        4. Extract headers, body, thread ID

        Args:
            email_address: Gmail address
            history_id: History ID from Pub/Sub

        Returns:
            GmailWebhookMessage if found, None otherwise
        """
        # Stub implementation - in production, would call Gmail API
        logger.info(f"Would fetch message history for {email_address} with history_id {history_id}")

        # For development: return a simulated message
        return GmailWebhookMessage(
            message_id=f"msg_{history_id}",
            from_address=email_address,
            to_address="support@techcorp.com",
            subject="Test message from webhook",
            body="This is a test message from the webhook",
            thread_id=f"thread_{history_id}",
            in_reply_to=None
        )

    def send_reply(self, to_address: str, subject: str, body: str,
                   thread_id: Optional[str] = None, in_reply_to: Optional[str] = None) -> bool:
        """
        Send email reply via Gmail API.

        In production, this would:
        1. Construct MIME message with proper headers
        2. Call gmail_service.users().messages().send()
        3. Handle rate limits and retries
        4. Return message ID on success

        Args:
            to_address: Recipient email address
            subject: Email subject
            body: Email body (plain text)
            thread_id: Thread ID to keep conversation grouped
            in_reply_to: Message ID to reply to (for threading)

        Returns:
            True if send succeeds, False otherwise
        """
        try:
            logger.info(f"Sending email reply to {to_address}")

            # In production:
            # message = create_mime_message(to_address, subject, body, in_reply_to)
            # result = self.gmail_service.users().messages().send(
            #     userId='me',
            #     body={'raw': base64.urlsafe_b64encode(message.as_bytes()).decode()}
            # ).execute(num_retries=3)
            # return result.get('id') is not None

            # Stub: Just log and return True
            logger.info(f"[STUB] Would send email to {to_address} with subject: {subject}")
            return True

        except Exception as e:
            logger.error(f"Failed to send email: {e}")
            return False

    def normalize_to_kafka_format(self, gmail_message: GmailWebhookMessage,
                                 email_address: str) -> Dict[str, Any]:
        """
        Normalize Gmail message to format expected by message_processor.py.

        Converts from Gmail-specific format to unified customer message format
        that matches whatsapp and web_form channels.

        Args:
            gmail_message: GmailWebhookMessage object
            email_address: Customer email address

        Returns:
            Normalized message dict for Kafka 'customer-messages' topic
        """
        return {
            'message_id': str(uuid.uuid4()),
            'timestamp': datetime.utcnow().isoformat(),
            'channel': 'email',
            'customer_identifier': email_address,
            'identifier_type': 'email',
            'customer_name': email_address.split('@')[0].replace('.', ' ').title(),
            'conversation_id': gmail_message.thread_id,
            'content': f"{gmail_message.subject}\n\n{gmail_message.body}",
            'subject': gmail_message.subject,
            'thread_id': gmail_message.thread_id,
            'message_id_gmail': gmail_message.message_id,
            'in_reply_to': gmail_message.in_reply_to
        }

    def process_webhook(self, request_json: Dict[str, Any]) -> Dict[str, Any]:
        """
        Main webhook handler for incoming Gmail Pub/Sub messages.

        This is the entry point called by FastAPI when Gmail sends a notification.

        Flow:
        1. Validate webhook signature
        2. Parse Pub/Sub message
        3. Fetch actual message from Gmail
        4. Normalize to standard format
        5. Publish to Kafka 'customer-messages' topic
        6. Return response

        Args:
            request_json: JSON body of webhook request

        Returns:
            Response dict with status
        """
        try:
            logger.info("📨 [GMAIL WEBHOOK] Received incoming email webhook")

            # Validate signature (in production)
            signature = request_json.get('signature', '')
            if not self.validate_webhook_signature(json.dumps(request_json), signature):
                logger.warning("❌ Invalid Gmail webhook signature")
                return {'status': 'invalid_signature'}

            # Parse Pub/Sub message
            logger.debug("  Parsing Pub/Sub message...")
            parsed = self.parse_pubsub_message(request_json)
            if not parsed:
                logger.error("  ❌ Failed to parse Pub/Sub message")
                return {'status': 'parse_failed'}

            email_address = parsed['email_address']
            logger.debug(f"  ✓ Email address: {email_address}")

            # Fetch actual message from Gmail
            logger.debug(f"  Fetching message from Gmail...")
            message = self.fetch_message_from_history(
                email_address,
                parsed['history_id']
            )
            if not message:
                logger.error("  ❌ Failed to fetch message from Gmail")
                return {'status': 'fetch_failed'}

            logger.debug(f"  ✓ Fetched message: {message.subject}")

            # Normalize to Kafka format
            logger.debug("  Normalizing to Kafka format...")
            kafka_message = self.normalize_to_kafka_format(message, email_address)

            # Publish to Kafka
            logger.debug(f"  Publishing to Kafka 'customer-messages' topic...")
            kafka_success = self.kafka_publisher.publish(kafka_message)

            if kafka_success:
                logger.info(f"✅ [GMAIL WEBHOOK] Email published to Kafka | From: {email_address} | Subject: {message.subject}")
                return {
                    'status': 'success',
                    'message_id': kafka_message['message_id'],
                    'email_address': email_address
                }
            else:
                logger.warning(f"⚠️  Kafka publish failed for email from {email_address}")
                return {
                    'status': 'kafka_publish_failed',
                    'email_address': email_address
                }

        except Exception as e:
            logger.error(f"❌ Gmail webhook processing error: {e}", exc_info=True)
            return {'status': 'error', 'error': str(e)}


# Singleton instance
_gmail_handler = None


def get_gmail_handler(kafka_publisher: Optional[KafkaMessagePublisher] = None) -> GmailHandler:
    """
    Get or create Gmail handler singleton.

    Args:
        kafka_publisher: Optional Kafka publisher (creates new if None)

    Returns:
        GmailHandler instance
    """
    global _gmail_handler
    if _gmail_handler is None:
        _gmail_handler = GmailHandler(kafka_publisher=kafka_publisher)
    return _gmail_handler
