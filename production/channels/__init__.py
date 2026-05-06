# Channel Integration Module
# Provides handlers for three customer communication channels:
# - Email (via Gmail API + Pub/Sub webhook)
# - WhatsApp (via Twilio)
# - Web Forms (FastAPI + Kafka)

from .gmail_handler import GmailHandler, get_gmail_handler
from .whatsapp_handler import WhatsAppHandler, get_whatsapp_handler
from .web_form_handler import (
    WebFormHandler,
    get_web_form_handler,
    create_web_form_router,
    SupportFormRequest,
    SupportFormResponse,
    IssueTypeEnum,
    PriorityEnum
)

__all__ = [
    # Gmail
    'GmailHandler',
    'get_gmail_handler',
    # WhatsApp
    'WhatsAppHandler',
    'get_whatsapp_handler',
    # Web Form
    'WebFormHandler',
    'get_web_form_handler',
    'create_web_form_router',
    'SupportFormRequest',
    'SupportFormResponse',
    'IssueTypeEnum',
    'PriorityEnum'
]
