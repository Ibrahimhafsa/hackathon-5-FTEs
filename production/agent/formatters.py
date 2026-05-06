"""
Channel-Specific Response Formatters

Handles formatting of agent responses for different channels:
- Email (Gmail)
- WhatsApp (Twilio)
- Web Form (in-app)

Each formatter ensures:
- Message length constraints
- Tone/style guidelines
- Required fields (ticket ID, etc.)
- Channel-specific features (emoji, formatting, etc.)
"""

import re
import textwrap
from typing import Optional, Dict, Any
from enum import Enum


class SentimentLevel(str, Enum):
    """Sentiment levels for tone matching"""
    ANGRY = "angry"
    FRUSTRATED = "frustrated"
    CONFUSED = "confused"
    HAPPY = "happy"
    NEUTRAL = "neutral"


class ChannelFormatter:
    """Base class for channel formatters"""

    REQUIRED_FIELDS = ["ticket_id", "message", "customer_name"]

    @staticmethod
    def validate_input(input_data: Dict[str, Any]) -> bool:
        """Validate that required fields are present"""
        for field in ChannelFormatter.REQUIRED_FIELDS:
            if field not in input_data or not input_data[field]:
                return False
        return True


class EmailFormatter(ChannelFormatter):
    """Format responses for email (Gmail)"""

    MAX_LENGTH = 5000  # Practical limit (Gmail supports much more)
    SIGNATURE = "Best regards,\nTechCorp Customer Success Team"

    @staticmethod
    def format(
        ticket_id: str,
        customer_name: str,
        message: str,
        sentiment: str = SentimentLevel.NEUTRAL,
        include_signature: bool = True,
        reference_article: Optional[Dict[str, str]] = None
    ) -> str:
        """
        Format response for email channel.

        Args:
            ticket_id: Support ticket ID
            customer_name: Customer's name
            message: Response message body
            sentiment: Customer sentiment (for tone matching)
            include_signature: Whether to include signature
            reference_article: Optional KB article to reference

        Returns:
            Formatted email response
        """
        # Build email structure
        lines = []

        # Greeting - personalized
        lines.append(f"Hi {customer_name},\n")

        # Opening sentiment-appropriate statement
        opening = EmailFormatter._get_opening(sentiment)
        lines.append(opening)
        lines.append("")

        # Main message - ensure it's properly formatted
        formatted_message = EmailFormatter._format_body(message)
        lines.append(formatted_message)
        lines.append("")

        # Knowledge base reference if provided
        if reference_article:
            lines.append(EmailFormatter._format_kb_reference(reference_article))
            lines.append("")

        # Ticket ID and next steps
        lines.append(f"Ticket ID: {ticket_id}")
        lines.append("")
        lines.append("Is there anything else I can help you with? Feel free to reply to this email.")
        lines.append("")

        # Signature
        if include_signature:
            lines.append(EmailFormatter.SIGNATURE)

        response = "\n".join(lines)

        # Validate length
        if len(response) > EmailFormatter.MAX_LENGTH:
            response = response[:EmailFormatter.MAX_LENGTH - 100] + "\n...\n[Message truncated]"

        return response

    @staticmethod
    def _get_opening(sentiment: str) -> str:
        """Get opening statement based on sentiment"""
        openings = {
            SentimentLevel.ANGRY: "I sincerely apologize for the frustration you're experiencing. Let me help you resolve this right away.",
            SentimentLevel.FRUSTRATED: "I completely understand how frustrating this must be. I'm here to help make it right.",
            SentimentLevel.CONFUSED: "Great question! I'm happy to help clarify this for you.",
            SentimentLevel.HAPPY: "Thank you so much for the positive feedback! We're thrilled to hear it.",
            SentimentLevel.NEUTRAL: "Thank you for reaching out. I'm here to help."
        }
        return openings.get(sentiment, openings[SentimentLevel.NEUTRAL])

    @staticmethod
    def _format_body(message: str) -> str:
        """Format message body with proper paragraph breaks"""
        # Split by double newlines (paragraphs)
        paragraphs = message.split("\n\n")

        # Format each paragraph
        formatted_paragraphs = []
        for para in paragraphs:
            # If it looks like a list, keep it as is
            if para.strip().startswith(("- ", "• ", "1. ", "* ")):
                formatted_paragraphs.append(para)
            else:
                # Otherwise, wrap to 80 characters for readability
                wrapped = textwrap.fill(para, width=80)
                formatted_paragraphs.append(wrapped)

        return "\n\n".join(formatted_paragraphs)

    @staticmethod
    def _format_kb_reference(article: Dict[str, str]) -> str:
        """Format knowledge base reference"""
        title = article.get("title", "Article")
        url = article.get("url", "")
        content_snippet = article.get("snippet", "")

        reference = f"For your reference, here's our help article:\n\n{title}"
        if url:
            reference += f"\n{url}"
        if content_snippet:
            reference += f"\n\n{content_snippet}"

        return reference


class WhatsAppFormatter(ChannelFormatter):
    """Format responses for WhatsApp (Twilio)"""

    MAX_LENGTH = 160  # Hard WhatsApp limit per message
    MESSAGE_SEPARATOR = "\n\n"  # Send as multiple messages

    EMOJI_MAP = {
        "check": "✅",
        "error": "❌",
        "phone": "📞",
        "chat": "💬",
        "tool": "🔧",
        "docs": "📚",
        "success": "🎉",
        "warning": "⚠️",
        "info": "ℹ️",
        "time": "⏱️",
        "ticket": "🎫",
        "hands": "👋"
    }

    @staticmethod
    def format(
        ticket_id: str,
        customer_name: str,
        message: str,
        sentiment: str = SentimentLevel.NEUTRAL,
        include_emoji: bool = True
    ) -> str:
        """
        Format response for WhatsApp channel.

        Since WhatsApp has 160 char limit per message, this returns
        a multi-message response (list of strings).

        Args:
            ticket_id: Support ticket ID
            customer_name: Customer's name
            message: Response message body
            sentiment: Customer sentiment
            include_emoji: Whether to include emoji

        Returns:
            Multi-message WhatsApp response (string with message breaks)
        """
        messages = []

        # Message 1: Greeting + ticket ID
        greeting_emoji = WhatsAppFormatter.EMOJI_MAP["hands"] if include_emoji else ""
        msg1 = f"Hi {customer_name}! {greeting_emoji}"
        messages.append(WhatsAppFormatter._truncate(msg1))

        # Message 2: Acknowledgment (sentiment-specific)
        ack = WhatsAppFormatter._get_acknowledgment(sentiment, include_emoji)
        messages.append(WhatsAppFormatter._truncate(ack))

        # Message 3+: Main content (split into chunks)
        chunks = WhatsAppFormatter._split_message(message, WhatsAppFormatter.MAX_LENGTH)
        for chunk in chunks:
            messages.append(WhatsAppFormatter._truncate(chunk))

        # Final message: Ticket ID + offer to help
        final = f"Ticket #{ticket_id} 🎫"
        if sentiment == SentimentLevel.HAPPY:
            final += " Thanks for the feedback! 💪"
        else:
            final += " Anything else? 💬"
        messages.append(WhatsAppFormatter._truncate(final))

        return "\n---\n".join(messages)

    @staticmethod
    def _get_acknowledgment(sentiment: str, include_emoji: bool) -> str:
        """Get sentiment-specific acknowledgment"""
        acks = {
            SentimentLevel.ANGRY: "I'm really sorry about this." if not include_emoji else "I'm really sorry about this. 😞",
            SentimentLevel.FRUSTRATED: "I understand how frustrating this is." if not include_emoji else "I understand how frustrating this is. 😟",
            SentimentLevel.CONFUSED: "Great question!" if not include_emoji else "Great question! 📚",
            SentimentLevel.HAPPY: "Thanks so much!" if not include_emoji else "Thanks so much! 🙏",
            SentimentLevel.NEUTRAL: "I can help with that." if not include_emoji else "I can help with that. ✅"
        }
        return acks.get(sentiment, acks[SentimentLevel.NEUTRAL])

    @staticmethod
    def _split_message(message: str, max_length: int) -> list:
        """
        Split message into chunks that fit WhatsApp 160 char limit.

        Smart splitting at sentence boundaries.
        """
        if len(message) <= max_length:
            return [message]

        chunks = []
        sentences = re.split(r'(?<=[.!?])\s+', message)
        current_chunk = ""

        for sentence in sentences:
            if len(current_chunk) + len(sentence) + 1 <= max_length:
                if current_chunk:
                    current_chunk += " " + sentence
                else:
                    current_chunk = sentence
            else:
                if current_chunk:
                    chunks.append(current_chunk)
                current_chunk = sentence

        if current_chunk:
            chunks.append(current_chunk)

        return chunks

    @staticmethod
    def _truncate(text: str, max_length: int = MAX_LENGTH) -> str:
        """Truncate text to WhatsApp limit with ellipsis"""
        if len(text) <= max_length:
            return text

        # Try to truncate at word boundary
        truncated = text[:max_length - 3]
        last_space = truncated.rfind(" ")
        if last_space > 0:
            truncated = truncated[:last_space]

        return truncated + "..."


class WebFormFormatter(ChannelFormatter):
    """Format responses for web form (in-app notification)"""

    MAX_LENGTH = 1000  # Practical limit for in-app display
    MAX_LINES = 15

    @staticmethod
    def format(
        ticket_id: str,
        customer_name: str,
        message: str,
        sentiment: str = SentimentLevel.NEUTRAL,
        next_steps: Optional[str] = None,
        include_action_buttons: bool = True
    ) -> Dict[str, Any]:
        """
        Format response for web form channel.

        Returns a structured dict for in-app notification.

        Args:
            ticket_id: Support ticket ID
            customer_name: Customer's name
            message: Response message body
            sentiment: Customer sentiment
            next_steps: Optional next steps text
            include_action_buttons: Whether to include action buttons

        Returns:
            Dict with title, body, action_buttons, etc.
        """
        # Determine title based on sentiment
        title = WebFormFormatter._get_title(sentiment)

        # Format body
        body = WebFormFormatter._format_body(message)

        # Validate length
        if len(body) > WebFormFormatter.MAX_LENGTH:
            body = body[:WebFormFormatter.MAX_LENGTH - 50] + "\n...\n[See ticket for full details]"

        # Build response dict
        response = {
            "type": "notification",
            "title": title,
            "body": body,
            "ticket_id": ticket_id,
            "customer_name": customer_name,
            "sentiment": sentiment,
            "timestamp": __import__('datetime').datetime.utcnow().isoformat(),
        }

        # Add next steps if provided
        if next_steps:
            response["next_steps"] = next_steps

        # Add action buttons
        if include_action_buttons:
            response["actions"] = WebFormFormatter._get_action_buttons(sentiment)

        return response

    @staticmethod
    def _get_title(sentiment: str) -> str:
        """Get title based on sentiment"""
        titles = {
            SentimentLevel.ANGRY: "We're Here to Help 🙏",
            SentimentLevel.FRUSTRATED: "We Understand Your Frustration",
            SentimentLevel.CONFUSED: "Solution Found 💡",
            SentimentLevel.HAPPY: "Thank You! 🎉",
            SentimentLevel.NEUTRAL: "Support Response"
        }
        return titles.get(sentiment, titles[SentimentLevel.NEUTRAL])

    @staticmethod
    def _format_body(message: str) -> str:
        """Format message body for in-app display"""
        # Split into lines
        lines = message.split("\n")

        # Limit to MAX_LINES
        if len(lines) > WebFormFormatter.MAX_LINES:
            lines = lines[:WebFormFormatter.MAX_LINES]
            lines.append("[Message truncated - see ticket for full details]")

        return "\n".join(lines)

    @staticmethod
    def _get_action_buttons(sentiment: str) -> list:
        """Get action buttons based on context"""
        buttons = [
            {
                "label": "View Ticket",
                "action": "open_ticket",
                "style": "primary"
            },
            {
                "label": "Close",
                "action": "close",
                "style": "secondary"
            }
        ]

        # Add sentiment-specific buttons
        if sentiment == SentimentLevel.ANGRY or sentiment == SentimentLevel.FRUSTRATED:
            buttons.insert(0, {
                "label": "Speak to Agent",
                "action": "escalate",
                "style": "urgent"
            })

        return buttons


# ============================================================================
# FORMATTER ROUTER
# ============================================================================

class FormatterRouter:
    """Routes formatting requests to appropriate channel formatter"""

    FORMATTERS = {
        "email": EmailFormatter,
        "whatsapp": WhatsAppFormatter,
        "web_form": WebFormFormatter,
    }

    @staticmethod
    def format_response(
        channel: str,
        ticket_id: str,
        customer_name: str,
        message: str,
        sentiment: str = SentimentLevel.NEUTRAL,
        **kwargs
    ) -> Any:
        """
        Format response for specified channel.

        Args:
            channel: Channel type (email, whatsapp, web_form)
            ticket_id: Support ticket ID
            customer_name: Customer name
            message: Response message
            sentiment: Customer sentiment
            **kwargs: Additional channel-specific arguments

        Returns:
            Formatted response (string or dict depending on channel)
        """
        if channel not in FormatterRouter.FORMATTERS:
            raise ValueError(f"Unknown channel: {channel}")

        formatter = FormatterRouter.FORMATTERS[channel]

        # Validate input
        input_data = {
            "ticket_id": ticket_id,
            "customer_name": customer_name,
            "message": message
        }
        if not formatter.validate_input(input_data):
            raise ValueError("Missing required fields for formatting")

        # Format based on channel
        if channel == "email":
            return formatter.format(
                ticket_id=ticket_id,
                customer_name=customer_name,
                message=message,
                sentiment=sentiment,
                reference_article=kwargs.get("reference_article")
            )
        elif channel == "whatsapp":
            return formatter.format(
                ticket_id=ticket_id,
                customer_name=customer_name,
                message=message,
                sentiment=sentiment,
                include_emoji=kwargs.get("include_emoji", True)
            )
        elif channel == "web_form":
            return formatter.format(
                ticket_id=ticket_id,
                customer_name=customer_name,
                message=message,
                sentiment=sentiment,
                next_steps=kwargs.get("next_steps"),
                include_action_buttons=kwargs.get("include_action_buttons", True)
            )

    @staticmethod
    def validate_channel(channel: str) -> bool:
        """Check if channel is supported"""
        return channel in FormatterRouter.FORMATTERS

    @staticmethod
    def get_channel_limits(channel: str) -> Dict[str, int]:
        """Get formatting limits for a channel"""
        limits = {
            "email": {"max_length": EmailFormatter.MAX_LENGTH},
            "whatsapp": {"max_length": WhatsAppFormatter.MAX_LENGTH},
            "web_form": {"max_length": WebFormFormatter.MAX_LENGTH, "max_lines": WebFormFormatter.MAX_LINES},
        }
        return limits.get(channel, {})
