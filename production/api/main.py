"""
FastAPI Application - TechCorp Customer Success FTE

Main API service with:
- Channel webhooks (Gmail, WhatsApp, web form)
- Health checks and metrics
- Background task processing
- Request/response logging

Routes:
- POST /webhooks/gmail - Gmail Pub/Sub webhook
- POST /webhooks/whatsapp - Twilio WhatsApp webhook
- POST /support/submit - Web form submission
- GET /health - Health check
- GET /metrics/channels - Channel metrics
"""

import os
import sys
import logging
from typing import Optional, Dict, Any
from datetime import datetime
import json
import asyncpg
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Header, Request
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

# Add production to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from channels import (
    get_gmail_handler,
    get_whatsapp_handler,
    create_web_form_router,
    SupportFormRequest
)
from kafka_client import get_producer, KafkaConfig
from database import initialize_schema
from database.queries import (
    get_or_create_customer,
    get_or_create_conversation,
    save_message,
    health_check,
    get_channel_metrics
)

logger = logging.getLogger(__name__)


# ============================================================================
# CONFIGURATION & STATE
# ============================================================================

# Global state
app_state = {
    "db_pool": None,
    "producer": None,
    "processor": None,
    "is_ready": False
}


# ============================================================================
# MODELS
# ============================================================================

class HealthCheckResponse(BaseModel):
    """Health check response"""
    status: str
    timestamp: str
    database: str
    kafka: str
    components: Dict[str, str]


class MetricsResponse(BaseModel):
    """Metrics response"""
    period_hours: int
    channels: Dict[str, Any]


# ============================================================================
# LIFESPAN (Startup/Shutdown)
# ============================================================================

@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Manage application lifespan (startup and shutdown).
    """
    # === STARTUP ===
    logger.info("Starting FastAPI application...")

    try:
        # Initialize database pool with retry logic
        logger.info("Initializing database pool...")
        import asyncio
        max_retries = 30
        retry_delay = 1  # seconds

        for attempt in range(max_retries):
            try:
                app_state["db_pool"] = await asyncpg.create_pool(
                    os.getenv("DATABASE_URL", "postgresql://techcorp:changeme@localhost/customer_success_fte"),
                    min_size=5,
                    max_size=20
                )
                logger.info(f"✓ Database pool connected on attempt {attempt + 1}")
                break
            except asyncpg.exceptions.CannotConnectNowError:
                if attempt < max_retries - 1:
                    logger.warning(f"Database not ready, retrying ({attempt + 1}/{max_retries})...")
                    await asyncio.sleep(retry_delay)
                else:
                    logger.error("Failed to connect to database after 30 seconds")
                    raise
            except Exception as e:
                logger.error(f"Database connection error: {e}")
                raise

        # Initialize database schema
        logger.info("Initializing database schema...")
        try:
            schema_ok = await initialize_schema(app_state["db_pool"])
            if schema_ok:
                logger.info("✓ Database schema initialized successfully")
            else:
                logger.error("✗ Database schema initialization failed - core tables missing")
                raise RuntimeError("Failed to create core database tables")
        except Exception as e:
            logger.error(f"Schema initialization error: {e}", exc_info=True)
            raise

        # Kafka producer enabled
        logger.info("Initializing Kafka producer...")
        app_state["producer"] = get_producer()
        if not await app_state["producer"].start():
            logger.error("Failed to start Kafka producer")
            raise RuntimeError("Kafka producer startup failed")

        app_state["is_ready"] = True
        logger.info("✓ Application startup complete (Kafka enabled)")

    except Exception as e:
        logger.error(f"Startup failed: {e}", exc_info=True)
        raise

    yield

    # === SHUTDOWN ===
    logger.info("Shutting down application...")

    try:
        if app_state["processor"]:
            await app_state["processor"].shutdown()

        if app_state["producer"]:
            await app_state["producer"].stop()

        if app_state["db_pool"]:
            await app_state["db_pool"].close()

        logger.info("✓ Application shutdown complete")

    except Exception as e:
        logger.error(f"Shutdown error: {e}", exc_info=True)


# ============================================================================
# FASTAPI APPLICATION
# ============================================================================

app = FastAPI(
    title="TechCorp Customer Success FTE API",
    description="Production API for multi-channel customer support agent",
    version="2.4.0",
    lifespan=lifespan
)

# Add CORS middleware for frontend development
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ============================================================================
# MIDDLEWARE & ERROR HANDLING
# ============================================================================

@app.middleware("http")
async def add_request_logging(request: Request, call_next):
    """Log all requests and responses"""
    start_time = datetime.utcnow()
    path = request.url.path
    method = request.method

    try:
        response = await call_next(request)
        duration = (datetime.utcnow() - start_time).total_seconds()

        logger.info(
            f"{method} {path} - Status: {response.status_code} - Duration: {duration:.3f}s"
        )
        return response

    except Exception as e:
        duration = (datetime.utcnow() - start_time).total_seconds()
        logger.error(f"{method} {path} - Error: {e} - Duration: {duration:.3f}s")
        raise


@app.exception_handler(Exception)
async def general_exception_handler(request: Request, exc: Exception):
    """Handle uncaught exceptions"""
    logger.error(f"Unhandled exception: {exc}", exc_info=True)
    return JSONResponse(
        status_code=500,
        content={"detail": "Internal server error"}
    )


# ============================================================================
# HEALTH & MONITORING ENDPOINTS
# ============================================================================

@app.get("/health", response_model=HealthCheckResponse)
async def health_check_endpoint() -> HealthCheckResponse:
    """
    Health check endpoint.

    Checks:
    - API is running
    - Database is connected
    - Kafka is connected
    - All components initialized
    """
    try:
        # Check database
        db_ok = await health_check(app_state["db_pool"]) if app_state["db_pool"] else False

        # Check Kafka producer
        kafka_ok = app_state["producer"].is_running if app_state["producer"] else False

        # Check processor
        processor_ok = app_state["processor"] is not None if app_state["processor"] else False

        all_ok = db_ok and kafka_ok and processor_ok

        return HealthCheckResponse(
            status="healthy" if all_ok else "degraded",
            timestamp=datetime.utcnow().isoformat(),
            database="connected" if db_ok else "disconnected",
            kafka="connected" if kafka_ok else "disconnected",
            components={
                "processor": "ready" if processor_ok else "not ready",
                "api": "running"
            }
        )

    except Exception as e:
        logger.error(f"Health check failed: {e}")
        raise HTTPException(status_code=503, detail="Service unavailable")


@app.get("/metrics/channels", response_model=MetricsResponse)
async def get_metrics(hours: int = 24) -> MetricsResponse:
    """
    Get channel metrics for past N hours.

    Returns:
    - Message counts by channel
    - Sentiment distribution
    - Response rates
    """
    try:
        if not app_state["db_pool"]:
            raise HTTPException(status_code=503, detail="Database not available")

        metrics = await get_channel_metrics(app_state["db_pool"], hours=hours)

        return MetricsResponse(
            period_hours=hours,
            channels=metrics.get("channels", {})
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting metrics: {e}")
        raise HTTPException(status_code=500, detail="Failed to get metrics")


@app.get("/status")
async def get_status() -> Dict[str, Any]:
    """
    Get detailed service status.

    Returns component stats and processor stats.
    """
    try:
        processor_stats = app_state["processor"].get_stats() if app_state["processor"] else {}

        return {
            "status": "ready" if app_state["is_ready"] else "initializing",
            "timestamp": datetime.utcnow().isoformat(),
            "processor": processor_stats,
            "kafka_enabled": KafkaConfig.BROKERS[0] is not None
        }

    except Exception as e:
        logger.error(f"Error getting status: {e}")
        raise HTTPException(status_code=500, detail="Failed to get status")


# ============================================================================
# WEBHOOK ENDPOINTS
# ============================================================================

@app.post("/webhooks/gmail")
async def gmail_webhook(request: Request) -> Dict[str, str]:
    """
    Gmail Pub/Sub webhook for incoming emails.

    Flow:
    1. Receive webhook from Google Cloud Pub/Sub
    2. GmailHandler validates and normalizes message
    3. Publishes to Kafka 'customer-messages' topic
    4. UnifiedMessageProcessor consumes and runs agent

    Endpoint: POST /webhooks/gmail

    Returns:
        {"status": "success", "message_id": "..."}
    """
    try:
        body = await request.json()

        logger.info("📨 [WEBHOOK] Gmail Pub/Sub webhook received")

        # Process webhook (validates, normalizes, publishes to Kafka)
        gmail_handler = get_gmail_handler()
        result = gmail_handler.process_webhook(body)

        # Check result status
        status = result.get("status")

        if status == "success":
            message_id = result.get("message_id")
            email_address = result.get("email_address")
            logger.info(f"✅ [WEBHOOK] Gmail message published to Kafka | Message: {message_id} | From: {email_address}")
            return {
                "status": "success",
                "message_id": message_id
            }
        else:
            logger.warning(f"⚠️  [WEBHOOK] Gmail webhook processing failed: {status}")
            return {
                "status": status,
                "message_id": result.get("message_id", "unknown")
            }

    except Exception as e:
        logger.error(f"❌ [WEBHOOK] Error processing Gmail webhook: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Failed to process webhook")


@app.post("/webhooks/whatsapp")
async def whatsapp_webhook(
    request: Request,
    x_twilio_signature: Optional[str] = Header(None)
) -> Dict[str, str]:
    """
    Twilio WhatsApp webhook for incoming messages.

    Flow:
    1. Receive webhook from Twilio
    2. WhatsAppHandler validates signature & normalizes message
    3. Publishes to Kafka 'customer-messages' topic
    4. Sends acknowledgment reply to customer via Twilio
    5. UnifiedMessageProcessor consumes and runs agent

    Endpoint: POST /webhooks/whatsapp

    Returns:
        {"status": "ok"} - Twilio expects 200 OK (no processing delay)
    """
    try:
        # Get form data
        form_data = await request.form()
        form_dict = dict(form_data)

        # Get request URL for signature validation
        request_url = str(request.url)

        logger.info("📱 [WEBHOOK] Twilio WhatsApp webhook received")

        # Process webhook (validates signature, normalizes, publishes to Kafka, sends reply)
        whatsapp_handler = get_whatsapp_handler()
        result = whatsapp_handler.process_webhook(
            request_url=request_url,
            form_data=form_dict,
            twilio_signature=x_twilio_signature or ""
        )

        # Check result status
        status = result.get("status")

        if status == "success":
            from_number = result.get("from_number")
            message_id = result.get("message_id")
            reply_sent = result.get("reply_sent", False)

            logger.info(f"✅ [WEBHOOK] WhatsApp message published to Kafka | Message: {message_id} | From: {from_number}")
            if reply_sent:
                logger.info(f"📱 [WEBHOOK] Acknowledgment reply sent to {from_number}")
            else:
                logger.warning(f"⚠️  [WEBHOOK] Failed to send acknowledgment reply to {from_number}")

            return {"status": "ok"}
        else:
            logger.warning(f"⚠️  [WEBHOOK] WhatsApp webhook processing failed: {status}")
            # Twilio expects 200 OK to avoid retries
            return {"status": "ok"}

    except Exception as e:
        logger.error(f"❌ [WEBHOOK] Error processing WhatsApp webhook: {e}", exc_info=True)
        # Return 200 OK to Twilio to avoid retry
        return {"status": "ok"}


# ============================================================================
# WEB FORM ENDPOINT
# ============================================================================

@app.post("/support/submit")
async def submit_support_form(
    form_data: SupportFormRequest
) -> Dict[str, Any]:
    """
    Web form submission endpoint.

    Validates form and publishes to Kafka for async processing.
    """
    try:
        logger.info(f"Received support form from {form_data.contact.email}")

        # Publish to Kafka
        if app_state["producer"]:
            kafka_message = {
                "message_id": f"form-{datetime.utcnow().timestamp()}",
                "customer_identifier": form_data.contact.email,
                "identifier_type": "email",
                "customer_name": form_data.contact.name,
                "channel": "web_form",
                "content": f"{form_data.subject}\n\n{form_data.description}",
                "issue_type": form_data.issue_type.value,
                "priority": form_data.priority.value if form_data.priority else "medium",
                "received_at": datetime.utcnow().isoformat()
            }

            await app_state["producer"].send_message(
                topic=KafkaConfig.TOPIC_INCOMING_MESSAGES,
                message=kafka_message,
                key=form_data.contact.email
            )
            logger.info(f"📤 Message published to Kafka for {form_data.contact.email}")

        # Generate ticket ID
        ticket_id = f"TKT-{datetime.utcnow().strftime('%Y%m%d%H%M%S')}"

        return {
            "status": "success",
            "ticket_id": ticket_id,
            "message": "Your support request has been received.",
            "estimated_response_time": _get_sla_estimate(form_data.priority.value if form_data.priority else "medium"),
            "next_steps": "We'll send you an email confirmation shortly."
        }

    except Exception as e:
        logger.error(f"Error submitting support form: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Failed to submit form")


# ============================================================================
# INCLUDE WEB FORM ROUTER
# ============================================================================

class AppStateProxy:
    """Proxy to app_state that can be passed to router"""
    def __init__(self, state_dict):
        self._state = state_dict

    @property
    def db_pool(self):
        return self._state.get("db_pool")


web_form_router = create_web_form_router(db_pool=AppStateProxy(app_state))
app.include_router(web_form_router, prefix="/api/forms", tags=["forms"])


# ============================================================================
# HELPER FUNCTIONS
# ============================================================================

def _get_sla_estimate(priority: str) -> str:
    """Get SLA estimate based on priority"""
    sla_map = {
        "critical": "Within 15 minutes",
        "high": "Within 1 hour",
        "medium": "Within 4 hours",
        "low": "Within 24 hours"
    }
    return sla_map.get(priority, "Within 24 hours")


# ============================================================================
# STARTUP/SHUTDOWN LOGGING
# ============================================================================

@app.get("/")
async def root() -> Dict[str, str]:
    """Root endpoint"""
    return {
        "service": "TechCorp Customer Success FTE",
        "version": "2.4.0",
        "status": "running"
    }


# ============================================================================
# MAIN ENTRY POINT
# ============================================================================

if __name__ == "__main__":
    import uvicorn

    # Configure logging
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
    )

    # Run server
    uvicorn.run(
        "main:app",
        host=os.getenv("API_HOST", "0.0.0.0"),
        port=int(os.getenv("API_PORT", "8000")),
        reload=os.getenv("DEBUG", "false").lower() == "true",
        log_level="info"
    )
