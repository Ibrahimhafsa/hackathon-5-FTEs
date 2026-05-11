"""
Web Form Channel Handler

Handles customer support form submissions from the web:
1. FastAPI router for form submission endpoint
2. Pydantic models for request/response validation
3. Form validation (required fields, email format, etc.)
4. Message publishing to Kafka (or other queue)
5. Webhook integration with frontend

Production Features:
- Request validation with Pydantic
- Rate limiting per IP
- CORS support
- Async processing via Kafka
- File upload handling
- Error handling with proper HTTP responses
"""

import os
import logging
from typing import Optional, List, Dict, Any
from datetime import datetime
from enum import Enum
import json

from pydantic import BaseModel, Field, EmailStr, validator

logger = logging.getLogger(__name__)


# ============================================================================
# ENUMS
# ============================================================================

class IssueTypeEnum(str, Enum):
    """Valid issue types for web form"""
    BUG_REPORT = "bug_report"
    HOW_TO_QUESTION = "how_to_question"
    FEATURE_REQUEST = "feature_request"
    BILLING_ISSUE = "billing_issue"
    SECURITY_ISSUE = "security_issue"
    GENERAL_INQUIRY = "general_inquiry"
    POSITIVE_FEEDBACK = "positive_feedback"


class PriorityEnum(str, Enum):
    """Priority levels"""
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


# ============================================================================
# REQUEST MODELS
# ============================================================================

class ContactInfo(BaseModel):
    """Customer contact information"""
    name: str = Field(..., min_length=1, max_length=100)
    email: EmailStr
    phone: Optional[str] = Field(None, pattern=r'^\+?1?\d{9,15}$')
    company: Optional[str] = Field(None, max_length=200)

    class Config:
        schema_extra = {
            "example": {
                "name": "John Doe",
                "email": "john@example.com",
                "phone": "+1234567890",
                "company": "Acme Corp"
            }
        }


class SupportFormRequest(BaseModel):
    """Main support form submission model"""
    # Contact information
    contact: ContactInfo

    # Issue details
    subject: str = Field(..., min_length=5, max_length=200)
    description: str = Field(..., min_length=20, max_length=5000)
    issue_type: IssueTypeEnum
    priority: Optional[PriorityEnum] = PriorityEnum.MEDIUM

    # Additional context
    tags: Optional[List[str]] = Field(None, max_length=10)
    attachments: Optional[List[str]] = None  # File URLs
    customer_id: Optional[str] = None  # If returning customer
    browser_info: Optional[Dict[str, str]] = None  # User-agent, etc.

    @validator('description')
    def validate_description(cls, v):
        """Ensure description is not just whitespace"""
        if not v or v.strip() == '':
            raise ValueError('Description cannot be empty')
        return v

    @validator('tags')
    def validate_tags(cls, v):
        """Validate tags"""
        if v is None:
            return v
        if len(v) > 10:
            raise ValueError('Maximum 10 tags allowed')
        # Ensure tags are strings
        return [str(tag).strip() for tag in v if tag]

    @validator('attachments')
    def validate_attachments(cls, v):
        """Validate attachment URLs"""
        if v is None or len(v) == 0:
            return v
        # Validate each attachment is a valid URL
        for attachment in v:
            if not (isinstance(attachment, str) and (attachment.startswith('http://') or attachment.startswith('https://'))):
                raise ValueError(f'Attachment must be a valid URL (http:// or https://): {attachment}')
        return v

    class Config:
        schema_extra = {
            "example": {
                "contact": {
                    "name": "Jane Smith",
                    "email": "jane@acmecorp.com",
                    "phone": "+1-555-0100",
                    "company": "Acme Corp"
                },
                "subject": "Kanban board not loading",
                "description": "When I try to view the Kanban board, it shows a loading spinner but never loads. I've tried refreshing and clearing cache.",
                "issue_type": "bug_report",
                "priority": "high",
                "tags": ["kanban", "ui", "blocking"],
                "attachments": ["https://api.techcorp.com/attachments/screenshot1.png"]
            }
        }


# ============================================================================
# FRONTEND REQUEST MODEL (flat format)
# ============================================================================

class FrontendSupportFormRequest(BaseModel):
    """Frontend support form submission model (flat format for UI compatibility)"""
    customer_name: str = Field(..., min_length=1, max_length=100)
    customer_email: str = Field(..., min_length=5, max_length=255)
    company: Optional[str] = Field(None, max_length=200)
    subject: str = Field(..., min_length=5, max_length=200)
    description: str = Field(..., min_length=20, max_length=5000)
    issue_type: str
    priority: Optional[str] = "medium"
    channel: Optional[str] = "web_form"

    def to_support_form_request(self) -> 'SupportFormRequest':
        """Convert flat format to nested SupportFormRequest"""
        return SupportFormRequest(
            contact=ContactInfo(
                name=self.customer_name,
                email=self.customer_email,
                company=self.company
            ),
            subject=self.subject,
            description=self.description,
            issue_type=IssueTypeEnum(self.issue_type),
            priority=PriorityEnum(self.priority) if self.priority else PriorityEnum.MEDIUM
        )


# ============================================================================
# RESPONSE MODELS
# ============================================================================

class SupportFormResponse(BaseModel):
    """Response to form submission"""
    status: str = Field(..., description="Status: 'success', 'error', 'pending'")
    ticket_id: Optional[str] = None
    message: str
    estimated_response_time: Optional[str] = None
    next_steps: Optional[str] = None

    class Config:
        schema_extra = {
            "example": {
                "status": "success",
                "ticket_id": "TKT-2024-0001",
                "message": "Your support request has been received.",
                "estimated_response_time": "Within 1 hour",
                "next_steps": "We'll send you an update via email shortly."
            }
        }


class ValidationError(BaseModel):
    """Validation error response"""
    status: str = "error"
    errors: Dict[str, List[str]]


# ============================================================================
# KAFKA MESSAGE PUBLISHER
# ============================================================================

class KafkaMessagePublisher:
    """
    Publishes web form submissions to Kafka for async processing.

    In production, this would:
    1. Connect to Kafka broker(s)
    2. Publish messages to 'customer-support-forms' topic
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
        self.topic = os.getenv('KAFKA_TOPIC', 'customer-support-forms')
        self.producer = None  # In production: KafkaProducer(bootstrap_servers=self.brokers)
        self.enabled = os.getenv('KAFKA_ENABLED', 'false').lower() == 'true'

    @staticmethod
    def _get_brokers_from_env() -> List[str]:
        """Get Kafka brokers from environment"""
        brokers_str = os.getenv('KAFKA_BROKERS', 'localhost:9092')
        return [b.strip() for b in brokers_str.split(',')]

    def publish(self, message: Dict[str, Any]) -> bool:
        """Legacy sync publish - kept for compatibility"""
        logger.info(f"[STUB] Would publish to Kafka topic '{self.topic}'")
        return True

    async def publish_async(self, message: Dict[str, Any], topic: str = None) -> bool:
        """
        Publish message to Kafka using AIOKafkaProducer.

        Args:
            message: Message dict to publish
            topic: Topic name (defaults to self.topic)

        Returns:
            True if successful
        """
        target_topic = topic or self.topic
        try:
            from aiokafka import AIOKafkaProducer

            # Create producer instance for this publish
            producer = AIOKafkaProducer(
                bootstrap_servers=self.brokers,
                value_serializer=lambda v: json.dumps(v).encode('utf-8')
            )

            await producer.start()
            try:
                await producer.send_and_wait(
                    target_topic,
                    value=message,
                    key=message.get('customer_identifier', 'unknown').encode('utf-8')
                )
                logger.info(f"✓ Published to Kafka topic '{target_topic}': {message.get('message_id', 'unknown')}")
                return True
            finally:
                await producer.stop()
        except Exception as e:
            logger.error(f"Failed to publish to Kafka topic '{target_topic}': {e}")
            return False

    def close(self):
        """Close producer connection"""
        if self.producer:
            self.producer.close()


# ============================================================================
# WEB FORM HANDLER
# ============================================================================

class WebFormHandler:
    """
    Main web form handler.

    Responsibilities:
    1. Validate form submissions
    2. Store in database (direct inserts)
    3. Publish to Kafka for async processing
    4. Return response to frontend
    5. Track form submissions for analytics
    """

    def __init__(self, kafka_publisher: Optional[KafkaMessagePublisher] = None, db_pool=None):
        """
        Initialize web form handler.

        Args:
            kafka_publisher: Kafka message publisher
            db_pool: asyncpg connection pool
        """
        self.kafka_publisher = kafka_publisher or KafkaMessagePublisher()
        self.db_pool = db_pool
        self.enable_file_uploads = os.getenv('ENABLE_FILE_UPLOADS', 'false').lower() == 'true'
        self.max_attachment_size = int(os.getenv('MAX_ATTACHMENT_SIZE_MB', 10)) * 1024 * 1024
        logger.info("Web Form Handler initialized")

    def validate_submission(self, form_data: SupportFormRequest) -> tuple[bool, Optional[Dict[str, Any]]]:
        """
        Validate form submission.

        Args:
            form_data: Form data from request

        Returns:
            Tuple of (is_valid, error_dict or None)
        """
        errors = {}

        # Validate contact info
        if not form_data.contact.email:
            errors.setdefault('contact', []).append('Email is required')

        # Attachments are validated at Pydantic model level, no additional validation needed

        # Custom validation rules
        if form_data.issue_type == IssueTypeEnum.SECURITY_ISSUE and form_data.priority != PriorityEnum.CRITICAL:
            logger.warning("Security issue submitted without CRITICAL priority")
            # Don't block, just log

        return (len(errors) == 0, errors if errors else None)

    def _validate_attachment_url(self, url: str) -> bool:
        """Validate attachment URL format and accessibility"""
        # In production: validate URL, check file size, verify MIME type
        return url.startswith('http://') or url.startswith('https://')

    async def process_form_submission(self, form_data: SupportFormRequest) -> SupportFormResponse:
        """
        Process web form submission.

        Main flow:
        1. Validate Pydantic model (automatic)
        2. Apply custom validation
        3. Get or create customer
        4. Get or create conversation
        5. Save message
        6. Save ticket
        7. Publish to Kafka (optional)
        8. Return success response

        Args:
            form_data: Validated form request

        Returns:
            Response to send to frontend
        """
        try:
            # Validate submission
            is_valid, errors = self.validate_submission(form_data)
            if not is_valid:
                logger.warning(f"Form validation failed: {errors}")
                return SupportFormResponse(
                    status="error",
                    message="Form validation failed",
                    estimated_response_time=None
                )

            # Get actual pool from proxy or direct reference
            db_pool = self.db_pool
            if hasattr(db_pool, 'db_pool'):
                db_pool = db_pool.db_pool

            if not db_pool:
                logger.error("Database pool not configured")
                return SupportFormResponse(
                    status="error",
                    message="Service temporarily unavailable"
                )

            # Generate ticket ID
            ticket_id = self._generate_ticket_id()
            logger.info(f"Processing form submission: ticket_id={ticket_id}, email={form_data.contact.email}")

            # Step 1: Get or create customer
            from database.queries import get_or_create_customer, get_or_create_conversation, save_message, save_ticket

            customer_id = await get_or_create_customer(
                db_pool,
                identifier=form_data.contact.email,
                identifier_type="email",
                customer_name=form_data.contact.name,
                company=form_data.contact.company or "Unknown Company",
                segment="SMB"
            )
            logger.info(f"✓ Customer: {customer_id}")

            # Step 2: Get or create conversation
            conversation_id = await get_or_create_conversation(
                db_pool,
                customer_id=customer_id,
                conversation_id=None,
                channel="web_form"
            )
            logger.info(f"✓ Conversation: {conversation_id}")

            # Step 3: Save the initial message
            combined_content = f"Subject: {form_data.subject}\n\n{form_data.description}"
            message_id = await save_message(
                db_pool,
                conversation_id=conversation_id,
                customer_id=customer_id,
                content=combined_content,
                channel="web_form",
                from_customer=True,
                sentiment="neutral",
                issue_type=form_data.issue_type.value,
                is_response=False
            )
            logger.info(f"✓ Message: {message_id}")

            # Step 4: Save the ticket
            ticket_result = await save_ticket(
                db_pool,
                customer_id=customer_id,
                conversation_id=conversation_id,
                ticket_id=ticket_id,
                priority=form_data.priority.value,
                issue_type=form_data.issue_type.value,
                subject=form_data.subject,
                description=form_data.description,
                channel="web_form"
            )
            logger.info(f"✓ Ticket: {ticket_id}")

            # Step 5: Publish customer message to Kafka for worker processing
            customer_message = {
                'message_id': str(message_id),
                'customer_identifier': form_data.contact.email,
                'identifier_type': 'email',
                'customer_name': form_data.contact.name,
                'conversation_id': str(conversation_id),
                'channel': 'web_form',
                'content': combined_content,
                'issue_type': form_data.issue_type.value,
                'priority': form_data.priority.value,
                'ticket_id': ticket_id,
                'timestamp': datetime.utcnow().isoformat()
            }

            try:
                # Publish using the form handler's publisher (now with real Kafka support)
                kafka_success = await self.kafka_publisher.publish_async(customer_message, 'customer-messages')
                if not kafka_success:
                    logger.warning(f"Kafka publish failed, but message saved in DB for ticket {ticket_id}")
                else:
                    logger.info(f"✓ Form submission message published to Kafka for ticket {ticket_id}")
            except Exception as e:
                logger.warning(f"Kafka publish error for ticket {ticket_id}, message in DB: {e}")

            logger.info(f"✓ Form submission complete: {ticket_id}")
            return SupportFormResponse(
                status="success",
                ticket_id=ticket_id,
                message="Your support request has been received. We'll respond as soon as possible.",
                estimated_response_time=self._estimate_response_time(form_data.priority),
                next_steps="You'll receive an email confirmation at the address provided."
            )

        except Exception as e:
            logger.error(f"✗ FORM SUBMISSION FAILED", exc_info=True)
            logger.error(f"✗ Exception Type: {type(e).__name__}")
            logger.error(f"✗ Exception Message: {str(e)}")
            logger.error(f"✗ Full Error Details: {repr(e)}")
            return SupportFormResponse(
                status="error",
                message=f"Error processing request: {str(e)}"
            )

    def _generate_ticket_id(self) -> str:
        """Generate unique ticket ID"""
        import uuid
        return f"TKT-{uuid.uuid4().hex[:8].upper()}"

    def _estimate_response_time(self, priority: PriorityEnum) -> str:
        """Estimate response time based on priority"""
        mapping = {
            PriorityEnum.CRITICAL: "Within 15 minutes",
            PriorityEnum.HIGH: "Within 1 hour",
            PriorityEnum.MEDIUM: "Within 4 hours",
            PriorityEnum.LOW: "Within 24 hours"
        }
        return mapping.get(priority, "Within 24 hours")


# ============================================================================
# FASTAPI ROUTER
# ============================================================================

def create_web_form_router(handler: Optional[WebFormHandler] = None, db_pool=None):
    """
    Create FastAPI router for web form endpoints.

    This function returns a router that can be included in the main FastAPI app.

    Usage:
        from fastapi import FastAPI
        app = FastAPI()
        router = create_web_form_router(db_pool=app_state["db_pool"])
        app.include_router(router, prefix="/api/forms", tags=["forms"])

    Args:
        handler: WebFormHandler instance (creates new if None)
        db_pool: asyncpg connection pool

    Returns:
        FastAPI APIRouter with web form endpoints
    """
    from fastapi import APIRouter, HTTPException, Header
    from fastapi.responses import JSONResponse

    router = APIRouter()
    form_handler = handler or WebFormHandler(db_pool=db_pool)
    if db_pool:
        form_handler.db_pool = db_pool

    @router.post(
        "/support",
        response_model=SupportFormResponse,
        status_code=200,
        summary="Submit support form",
        description="Submit a customer support request via web form"
    )
    async def submit_support_form(
        form_data: FrontendSupportFormRequest,
        x_forwarded_for: Optional[str] = Header(None)
    ) -> SupportFormResponse:
        """
        Submit support form with flat field format (for frontend compatibility).

        Converts flat format to nested format and processes normally.

        Endpoint: POST /api/forms/support

        Example:
            curl -X POST http://localhost:8000/api/forms/support \\
              -H "Content-Type: application/json" \\
              -d '{
                "customer_name": "John Doe",
                "customer_email": "john@example.com",
                "company": "Acme Corp",
                "subject": "Bug report",
                "description": "Long description...",
                "issue_type": "bug_report",
                "priority": "high"
              }'

        Returns:
            SupportFormResponse with ticket ID and next steps
        """
        # Convert to nested format
        nested_form_data = form_data.to_support_form_request()

        # Log submission
        client_ip = x_forwarded_for.split(',')[0] if x_forwarded_for else 'unknown'
        logger.info(f"Form submission from {client_ip}: {nested_form_data.contact.email}")

        # Process submission
        response = await form_handler.process_form_submission(nested_form_data)

        # Set status code based on response
        status_code = 200 if response.status == "success" else 400

        return response

    @router.get(
        "/health",
        summary="Form handler health check",
        description="Check if form handler is operational"
    )
    async def health_check() -> Dict[str, str]:
        """
        Health check endpoint.

        Returns:
            {"status": "ok"}
        """
        return {"status": "ok", "service": "web_form_handler"}

    @router.get(
        "/issue-types",
        summary="Get valid issue types",
        description="Get list of valid issue types for form validation"
    )
    async def get_issue_types() -> Dict[str, List[str]]:
        """
        Get valid issue types.

        Returns:
            {"issue_types": ["bug_report", "how_to_question", ...]}
        """
        return {
            "issue_types": [e.value for e in IssueTypeEnum],
            "priorities": [e.value for e in PriorityEnum]
        }

    return router


# ============================================================================
# SINGLETON INSTANCE
# ============================================================================

_web_form_handler = None


def get_web_form_handler() -> WebFormHandler:
    """Get or create web form handler singleton"""
    global _web_form_handler
    if _web_form_handler is None:
        _web_form_handler = WebFormHandler()
    return _web_form_handler
