"""
Email Delivery Service

Consumes agent responses from Kafka and sends emails to customers.

Flow:
1. Listen to 'agent-responses' topic
2. Extract customer email, subject, and response text
3. Send email via SMTP
4. Log success or failure
5. Continue processing next message

Environment Variables:
- SMTP_HOST: SMTP server hostname
- SMTP_PORT: SMTP server port (default: 587)
- SMTP_USER: SMTP authentication username
- SMTP_PASSWORD: SMTP authentication password
- SMTP_FROM_EMAIL: Sender email address
- KAFKA_BROKERS: Kafka brokers (default: kafka:9092)
"""

import os
import sys
import asyncio
import logging
import smtplib
import json
from typing import Optional, Dict, Any
from datetime import datetime
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from kafka_client import get_consumer, KafkaConfig

logger = logging.getLogger(__name__)


# ============================================================================
# SMTP CONFIGURATION
# ============================================================================

class SMTPConfig:
    """SMTP configuration from environment variables"""

    SMTP_HOST = os.getenv("SMTP_HOST", "smtp.gmail.com")
    SMTP_PORT = int(os.getenv("SMTP_PORT", "587"))
    SMTP_USER = os.getenv("SMTP_USER", "")
    SMTP_PASSWORD = os.getenv("SMTP_PASSWORD", "")
    SMTP_FROM_EMAIL = os.getenv("SMTP_FROM_EMAIL", "noreply@techcorp.com")
    SMTP_USE_TLS = os.getenv("SMTP_USE_TLS", "true").lower() == "true"

    # Consumer Configuration
    KAFKA_CONSUMER_GROUP = os.getenv("KAFKA_CONSUMER_GROUP_EMAIL", "email-delivery")

    @classmethod
    def validate(cls) -> bool:
        """Validate SMTP configuration"""
        if not cls.SMTP_HOST:
            logger.error("SMTP_HOST not configured")
            return False

        if not cls.SMTP_USER or not cls.SMTP_PASSWORD:
            logger.warning("⚠ SMTP credentials not fully configured - email delivery will fail")
            return True  # Continue with warning

        logger.info(f"SMTP Host: {cls.SMTP_HOST}:{cls.SMTP_PORT}")
        logger.info(f"SMTP User: {cls.SMTP_USER}")
        return True


# ============================================================================
# EMAIL SENDER
# ============================================================================

class EmailSender:
    """Handles SMTP email sending"""

    def __init__(self):
        """Initialize email sender"""
        self.smtp_host = SMTPConfig.SMTP_HOST
        self.smtp_port = SMTPConfig.SMTP_PORT
        self.smtp_user = SMTPConfig.SMTP_USER
        self.smtp_password = SMTPConfig.SMTP_PASSWORD
        self.from_email = SMTPConfig.SMTP_FROM_EMAIL
        self.use_tls = SMTPConfig.SMTP_USE_TLS

    def send_email(self, to_email: str, subject: str, message: str) -> bool:
        """
        Send email via SMTP.

        Args:
            to_email: Recipient email address
            subject: Email subject
            message: Email body (HTML or plain text)

        Returns:
            True if successful, False otherwise
        """
        try:
            logger.info(f"📧 Email sending... | To: {to_email} | Subject: {subject}")

            # Validate email address
            if not to_email or "@" not in to_email:
                logger.error(f"❌ Invalid email address: {to_email}")
                return False

            # Create message
            msg = MIMEMultipart("alternative")
            msg["Subject"] = subject
            msg["From"] = self.from_email
            msg["To"] = to_email

            # Add HTML and plain text versions
            part1 = MIMEText(self._strip_html(message), "plain")
            part2 = MIMEText(message, "html")
            msg.attach(part1)
            msg.attach(part2)

            # Connect to SMTP server
            try:
                if self.use_tls:
                    server = smtplib.SMTP(self.smtp_host, self.smtp_port, timeout=10)
                    server.starttls()
                else:
                    server = smtplib.SMTP_SSL(self.smtp_host, self.smtp_port, timeout=10)

                # Authenticate
                if self.smtp_user and self.smtp_password:
                    server.login(self.smtp_user, self.smtp_password)

                # Send email
                server.send_message(msg)
                server.quit()

                logger.info(f"✅ Email sent successfully | To: {to_email}")
                return True

            except smtplib.SMTPAuthenticationError as e:
                logger.error(f"❌ SMTP authentication failed: {e}")
                return False
            except smtplib.SMTPException as e:
                logger.error(f"❌ SMTP error: {e}")
                return False
            except Exception as e:
                logger.error(f"❌ Failed to send email: {e}")
                return False

        except Exception as e:
            logger.error(f"❌ Email sending failed: {e}", exc_info=True)
            return False

    @staticmethod
    def _strip_html(html: str) -> str:
        """Convert HTML to plain text"""
        import re
        clean = re.compile("<.*?>")
        text = re.sub(clean, "", html)
        text = text.replace("&nbsp;", " ")
        text = text.replace("<br>", "\n")
        text = text.replace("<br/>", "\n")
        text = text.replace("<br />", "\n")
        return text


# ============================================================================
# EMAIL DELIVERY SERVICE
# ============================================================================

class EmailDeliveryService:
    """
    Service that consumes agent responses and sends emails.

    Subscribes to 'agent-responses' topic and sends emails to customers.
    """

    def __init__(self):
        """Initialize email delivery service"""
        self.consumer = get_consumer(topics=[KafkaConfig.TOPIC_AGENT_RESPONSES])
        self.email_sender = EmailSender()
        self.is_running = False

        self.emails_sent = 0
        self.emails_failed = 0

        logger.info("EmailDeliveryService initialized")

    async def initialize(self) -> bool:
        """
        Initialize service.

        Returns:
            True if successful
        """
        try:
            logger.info("Initializing email delivery service...")

            # Validate SMTP config
            if not SMTPConfig.validate():
                logger.error("Invalid SMTP configuration")
                return False

            # Start Kafka consumer
            logger.info("Starting Kafka consumer for 'agent-responses' topic...")
            if not await self.consumer.start():
                logger.error("Failed to start Kafka consumer")
                return False

            logger.info("✓ Email delivery service initialized")
            return True

        except Exception as e:
            logger.error(f"Failed to initialize email delivery service: {e}", exc_info=True)
            return False

    async def shutdown(self):
        """Shutdown service gracefully"""
        logger.info("Shutting down email delivery service...")

        if self.consumer:
            await self.consumer.stop()

        logger.info("Email delivery service shutdown complete")

    async def process_response(self, response: Dict[str, Any]) -> bool:
        """
        Process agent response and send email.

        Args:
            response: Response message from Kafka

        Returns:
            True if successful
        """
        try:
            message_id = response.get("message_id", "unknown")
            logger.info(f"📥 [KAFKA CONSUME] Received response from 'agent-responses' topic: {message_id}")

            # Extract required fields
            customer_email = response.get("customer_email")
            subject = response.get("subject")
            message = response.get("message")

            # If customer_email is missing, try to find it from customer_identifier
            if not customer_email:
                customer_identifier = response.get("customer_identifier")
                # Check if it's an email address
                if customer_identifier and "@" in customer_identifier:
                    customer_email = customer_identifier
                else:
                    logger.warning(f"⚠ Response {message_id} has no valid email address - skipping")
                    self.emails_failed += 1
                    return False

            if not subject:
                subject = "Customer Support Response"

            if not message:
                logger.warning(f"⚠ Response {message_id} has no message content - skipping")
                self.emails_failed += 1
                return False

            logger.debug(f"  Customer Email: {customer_email}")
            logger.debug(f"  Subject: {subject}")
            logger.debug(f"  Message length: {len(message)} characters")

            # Create formatted email body
            email_body = self._format_email_body(
                response=response,
                message=message
            )

            # Send email
            success = self.email_sender.send_email(
                to_email=customer_email,
                subject=subject,
                message=email_body
            )

            if success:
                self.emails_sent += 1
                logger.info(f"✅ [COMPLETE] Email sent successfully | ID: {message_id} | To: {customer_email}")
                return True
            else:
                self.emails_failed += 1
                logger.error(f"❌ [FAILED] Email delivery failed | ID: {message_id} | To: {customer_email}")
                return False

        except Exception as e:
            logger.error(f"❌ [ERROR] Failed to process response: {e}", exc_info=True)
            self.emails_failed += 1
            return False

    def _format_email_body(self, response: Dict[str, Any], message: str) -> str:
        """
        Format email body with HTML template.

        Args:
            response: Response dict from Kafka
            message: Response message text

        Returns:
            HTML-formatted email body
        """
        customer_name = response.get("customer_name", "Valued Customer")
        ticket_id = response.get("ticket_id", "N/A")
        timestamp = response.get("sent_at", datetime.utcnow().isoformat())

        html_body = f"""
        <html>
            <body style="font-family: Arial, sans-serif; line-height: 1.6; color: #333;">
                <div style="max-width: 600px; margin: 0 auto; padding: 20px;">
                    <h2 style="color: #2c3e50;">Hi {customer_name},</h2>

                    <p>Thank you for contacting TechCorp Customer Success. Here's our response to your inquiry:</p>

                    <div style="background-color: #f5f5f5; padding: 15px; border-left: 4px solid #3498db; margin: 20px 0;">
                        {message}
                    </div>

                    <div style="margin-top: 30px; border-top: 1px solid #ddd; padding-top: 15px; font-size: 12px; color: #7f8c8d;">
                        <p><strong>Ticket ID:</strong> {ticket_id}</p>
                        <p><strong>Response Time:</strong> {timestamp}</p>
                        <p>If you have any follow-up questions, please reply to this email or visit our support portal.</p>
                    </div>

                    <div style="margin-top: 20px; padding-top: 15px; border-top: 1px solid #ddd; font-size: 12px; color: #95a5a6;">
                        <p>Best regards,<br><strong>TechCorp Customer Success Team</strong></p>
                        <p>© 2026 TechCorp. All rights reserved.</p>
                    </div>
                </div>
            </body>
        </html>
        """
        return html_body

    async def run_consumer_loop(self, max_messages: int = None):
        """
        Main consumer loop - continuously process responses from Kafka.

        Args:
            max_messages: Maximum messages to process (None for infinite)
        """
        if not self.consumer.is_running:
            logger.warning("Kafka consumer not started")
            return

        logger.info("Starting email delivery consumer loop...")
        self.is_running = True

        try:
            while self.is_running and (max_messages is None or self.emails_sent + self.emails_failed < max_messages):
                try:
                    # Consume batch of messages
                    messages_processed_batch = await self.consumer.consume_messages(
                        message_handler=self.process_response,
                        timeout_ms=1000
                    )

                    if messages_processed_batch == 0:
                        logger.debug(
                            f"Consumer loop active - "
                            f"sent: {self.emails_sent}, "
                            f"failed: {self.emails_failed}"
                        )
                    else:
                        logger.info(
                            f"Processed {messages_processed_batch} responses "
                            f"(sent: {self.emails_sent}, failed: {self.emails_failed})"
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
        logger.info("Stopping email delivery service...")
        self.is_running = False

    def get_stats(self) -> Dict[str, Any]:
        """Get service statistics"""
        total = self.emails_sent + self.emails_failed
        return {
            "is_running": self.is_running,
            "emails_sent": self.emails_sent,
            "emails_failed": self.emails_failed,
            "success_rate": (
                self.emails_sent / total if total > 0 else 0
            ),
            "total_processed": total
        }


# ============================================================================
# MAIN ENTRY POINT
# ============================================================================

async def main():
    """Main entry point for running email delivery service"""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
    )

    # Validate Kafka config
    if not KafkaConfig.validate():
        logger.error("Invalid Kafka configuration")
        sys.exit(1)

    # Create service
    service = EmailDeliveryService()

    # Initialize
    if not await service.initialize():
        logger.error("Failed to initialize email delivery service")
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
        logger.info("Email delivery service shut down")


if __name__ == "__main__":
    asyncio.run(main())
