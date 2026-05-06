"""
TechCorp Customer Success FTE - Memory and State Management

This module implements persistent memory and conversation state management:
- Unified customer profiles (same customer across email, phone, WhatsApp)
- Conversation state tracking (open, in_progress, resolved, escalated)
- Sentiment tracking over time
- Topic tracking across conversations
- Channel switch detection
- Full conversation history with context

Status: Prototype (in-memory, no database yet)
"""

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple, Set
from datetime import datetime
from collections import Counter


# ============================================================================
# DATA CLASSES FOR MEMORY STORAGE
# ============================================================================

@dataclass
class HistoryMessage:
    """Represents a single message in conversation history"""
    timestamp: datetime
    channel: str
    content: str
    sentiment: str
    issue_type: str
    from_customer: bool  # True if from customer, False if from agent


@dataclass
class ConversationState:
    """Stores the state of an active conversation"""
    conversation_id: str
    customer_id: str
    channels_used: List[str] = field(default_factory=list)  # e.g., ['web_form', 'whatsapp', 'email']
    messages: List[HistoryMessage] = field(default_factory=list)
    issues: List[str] = field(default_factory=list)  # e.g., ['how_to_question', 'bug_report']
    sentiment_history: List[str] = field(default_factory=list)  # Sentiment progression
    resolution_status: str = 'open'  # 'open', 'in_progress', 'resolved', 'escalated'
    escalation_info: Optional[str] = None
    topic_keywords: Set[str] = field(default_factory=set)
    created_at: datetime = field(default_factory=datetime.now)
    updated_at: datetime = field(default_factory=datetime.now)
    last_message_channel: str = ''
    agent_responses: List[str] = field(default_factory=list)  # Store agent responses


@dataclass
class CustomerMemory:
    """Stores all information about a customer"""
    customer_id: str
    emails: List[str] = field(default_factory=list)  # Can have multiple email addresses
    phones: List[str] = field(default_factory=list)  # Can have multiple phone numbers
    name: str = ""
    company: str = ""
    segment: str = ""  # 'Startup', 'SMB', 'Enterprise'
    is_vip: bool = False
    created_at: datetime = field(default_factory=datetime.now)
    updated_at: datetime = field(default_factory=datetime.now)
    conversations: List[str] = field(default_factory=list)  # List of conversation IDs
    sentiment_trend: List[Tuple[datetime, str]] = field(default_factory=list)  # Track over time
    all_topics: Set[str] = field(default_factory=set)  # All topics across all conversations
    preferred_channel: str = ''
    last_contact_date: datetime = field(default_factory=datetime.now)
    total_messages: int = 0


# ============================================================================
# MEMORY MANAGER - Central coordinator for all memory operations
# ============================================================================

class CustomerMemoryManager:
    """
    Manages all customer memory and conversation state.

    This is the central hub for:
    - Customer discovery (by email, phone, or create new)
    - Conversation creation and management
    - Message history tracking
    - Sentiment tracking over time
    - Topic and issue tracking
    - Channel switch detection
    - Full context retrieval for customer interactions
    """

    def __init__(self):
        """Initialize memory manager with empty storage"""
        self.customers: Dict[str, CustomerMemory] = {}
        self.conversations: Dict[str, ConversationState] = {}

        # Lookup tables for finding customers by identifier
        self.email_to_customer: Dict[str, str] = {}  # email -> customer_id
        self.phone_to_customer: Dict[str, str] = {}  # phone -> customer_id

        # Counters
        self.customer_counter = 0
        self.conversation_counter = 0

    # ========================================================================
    # CUSTOMER MANAGEMENT
    # ========================================================================

    def get_or_create_customer(
        self,
        identifier: str,
        identifier_type: str,
        name: str,
        company: str,
        segment: str
    ) -> CustomerMemory:
        """
        Get existing customer or create new one.

        Args:
            identifier: Email address, phone number, or unique ID
            identifier_type: 'email', 'phone'
            name: Customer name
            company: Company name
            segment: 'Startup', 'SMB', 'Enterprise'

        Returns:
            CustomerMemory object (existing or newly created)
        """
        # Check if customer already exists
        if identifier_type == 'email' and identifier in self.email_to_customer:
            return self.customers[self.email_to_customer[identifier]]

        if identifier_type == 'phone' and identifier in self.phone_to_customer:
            return self.customers[self.phone_to_customer[identifier]]

        # Create new customer
        customer_id = f"cust_{self.customer_counter}"
        self.customer_counter += 1

        customer = CustomerMemory(
            customer_id=customer_id,
            emails=[identifier] if identifier_type == 'email' else [],
            phones=[identifier] if identifier_type == 'phone' else [],
            name=name,
            company=company,
            segment=segment,
            is_vip=False,  # Would come from VIP list in real system
            created_at=datetime.now(),
            updated_at=datetime.now()
        )

        # Store customer
        self.customers[customer_id] = customer

        # Update lookup tables
        if identifier_type == 'email':
            self.email_to_customer[identifier] = customer_id
        elif identifier_type == 'phone':
            self.phone_to_customer[identifier] = customer_id

        return customer

    def get_customer_by_email(self, email: str) -> Optional[CustomerMemory]:
        """Lookup customer by email address"""
        if email in self.email_to_customer:
            return self.customers[self.email_to_customer[email]]
        return None

    def get_customer_by_phone(self, phone: str) -> Optional[CustomerMemory]:
        """Lookup customer by phone number"""
        if phone in self.phone_to_customer:
            return self.customers[self.phone_to_customer[phone]]
        return None

    def get_customer_by_id(self, customer_id: str) -> Optional[CustomerMemory]:
        """Lookup customer by customer ID"""
        return self.customers.get(customer_id)

    def add_email_to_customer(self, customer_id: str, email: str):
        """Add another email address to an existing customer"""
        if customer_id not in self.customers:
            return False

        customer = self.customers[customer_id]
        if email not in customer.emails:
            customer.emails.append(email)
            self.email_to_customer[email] = customer_id
            customer.updated_at = datetime.now()
            return True
        return False

    def add_phone_to_customer(self, customer_id: str, phone: str):
        """Add another phone number to an existing customer"""
        if customer_id not in self.customers:
            return False

        customer = self.customers[customer_id]
        if phone not in customer.phones:
            customer.phones.append(phone)
            self.phone_to_customer[phone] = customer_id
            customer.updated_at = datetime.now()
            return True
        return False

    # ========================================================================
    # CONVERSATION MANAGEMENT
    # ========================================================================

    def get_or_create_conversation(self, customer_id: str) -> Optional[ConversationState]:
        """
        Get active conversation or create new one.

        A conversation is active if it's 'open' or 'in_progress'.
        Once resolved/escalated and no activity for 7+ days, a new conversation is created.

        Args:
            customer_id: The customer ID

        Returns:
            ConversationState object (existing active or newly created)
        """
        customer = self.customers.get(customer_id)
        if not customer:
            return None

        # Look for active conversation
        for conv_id in customer.conversations:
            conv = self.conversations.get(conv_id)
            if conv and conv.resolution_status in ['open', 'in_progress']:
                return conv

        # Create new conversation
        conversation_id = f"conv_{self.conversation_counter}"
        self.conversation_counter += 1

        conversation = ConversationState(
            conversation_id=conversation_id,
            customer_id=customer_id,
            created_at=datetime.now(),
            updated_at=datetime.now()
        )

        # Store conversation
        self.conversations[conversation_id] = conversation
        customer.conversations.append(conversation_id)
        customer.updated_at = datetime.now()

        return conversation

    def add_message_to_conversation(
        self,
        conversation_id: str,
        message_content: str,
        channel: str,
        sentiment: str,
        issue_type: str,
        from_customer: bool = True
    ) -> ConversationState:
        """
        Add a message to conversation history and update state.

        Args:
            conversation_id: The conversation to add to
            message_content: The message text
            channel: 'email', 'whatsapp', or 'web_form'
            sentiment: 'angry', 'frustrated', 'happy', 'confused', 'neutral'
            issue_type: Issue classification
            from_customer: True if from customer, False if from agent

        Returns:
            Updated ConversationState
        """
        conversation = self.conversations.get(conversation_id)
        if not conversation:
            return None

        # Create history message
        msg = HistoryMessage(
            timestamp=datetime.now(),
            channel=channel,
            content=message_content,
            sentiment=sentiment,
            issue_type=issue_type,
            from_customer=from_customer
        )

        # Add to conversation
        conversation.messages.append(msg)
        conversation.updated_at = datetime.now()

        # Track channel usage
        if channel not in conversation.channels_used:
            conversation.channels_used.append(channel)

        conversation.last_message_channel = channel

        # Track sentiment history (only for customer messages)
        if from_customer:
            conversation.sentiment_history.append(sentiment)

        # Track issues (only for customer messages)
        if issue_type and from_customer:
            if issue_type not in conversation.issues:
                conversation.issues.append(issue_type)

        # Update customer-level tracking
        customer = self.customers.get(conversation.customer_id)
        if customer and from_customer:
            # Track sentiment trend
            customer.sentiment_trend.append((datetime.now(), sentiment))

            # Update total messages and last contact
            customer.total_messages += 1
            customer.last_contact_date = datetime.now()

            # Update preferred channel based on usage
            channel_usage = Counter()
            for msg in conversation.messages:
                channel_usage[msg.channel] += 1

            if channel_usage:
                customer.preferred_channel = channel_usage.most_common(1)[0][0]

        return conversation

    def detect_channel_switch(self, conversation_id: str, new_channel: str) -> bool:
        """
        Detect if customer switched to a different channel.

        Args:
            conversation_id: The conversation
            new_channel: The incoming channel

        Returns:
            True if customer switched from previous channel
        """
        conversation = self.conversations.get(conversation_id)
        if not conversation:
            return False

        if not conversation.channels_used:
            return False

        return new_channel != conversation.last_message_channel

    def get_channel_switch_context(
        self,
        conversation_id: str,
        new_channel: str
    ) -> Optional[str]:
        """
        Get helpful context when customer switches channels.

        Args:
            conversation_id: The conversation
            new_channel: The incoming channel

        Returns:
            Context message about the channel switch
        """
        if not self.detect_channel_switch(conversation_id, new_channel):
            return None

        conversation = self.conversations.get(conversation_id)
        if not conversation:
            return None

        last_channel = conversation.last_message_channel
        message_count = len([m for m in conversation.messages if m.from_customer])

        return f"(Channel switch detected: {last_channel} → {new_channel}. I have your full conversation history with {message_count} messages.)"

    # ========================================================================
    # SENTIMENT AND TOPIC TRACKING
    # ========================================================================

    def get_sentiment_history(self, conversation_id: str) -> List[str]:
        """Get full sentiment history for a conversation"""
        conversation = self.conversations.get(conversation_id)
        if not conversation:
            return []
        return conversation.sentiment_history

    def get_sentiment_trend_summary(self, conversation_id: str) -> str:
        """
        Summarize sentiment trend (e.g., "neutral → frustrated → frustrated").

        Returns:
            A string showing the sentiment progression
        """
        trend = self.get_sentiment_history(conversation_id)
        if not trend:
            return "No sentiment history"

        # Show last 5 sentiments or all if less than 5
        display_trend = trend[-5:] if len(trend) > 5 else trend
        return " → ".join(display_trend)

    def get_sentiment_summary_for_customer(self, customer_id: str) -> str:
        """Get overall sentiment summary across all customer conversations"""
        customer = self.customers.get(customer_id)
        if not customer or not customer.sentiment_trend:
            return "No sentiment history"

        # Count sentiments across all conversations
        sentiment_counts = Counter([s for _, s in customer.sentiment_trend])

        # Sort by count
        summary_parts = []
        for sentiment, count in sentiment_counts.most_common():
            summary_parts.append(f"{sentiment}({count})")

        return ", ".join(summary_parts)

    def track_topics(self, conversation_id: str, keywords: List[str]):
        """
        Track topics discussed in a conversation.

        Args:
            conversation_id: The conversation
            keywords: List of topic keywords
        """
        conversation = self.conversations.get(conversation_id)
        if not conversation:
            return

        # Add to conversation topics
        for keyword in keywords:
            conversation.topic_keywords.add(keyword)

        # Also add to customer's lifetime topics
        customer = self.customers.get(conversation.customer_id)
        if customer:
            customer.all_topics.update(keywords)

    def get_topics_for_customer(self, customer_id: str) -> List[str]:
        """Get all topics this customer has discussed"""
        customer = self.customers.get(customer_id)
        if not customer:
            return []
        return sorted(list(customer.all_topics))

    # ========================================================================
    # CONVERSATION STATUS MANAGEMENT
    # ========================================================================

    def update_resolution_status(
        self,
        conversation_id: str,
        status: str,
        escalation_info: Optional[str] = None
    ):
        """
        Update the resolution status of a conversation.

        Args:
            conversation_id: The conversation
            status: 'open', 'in_progress', 'resolved', 'escalated'
            escalation_info: Details if escalating
        """
        conversation = self.conversations.get(conversation_id)
        if not conversation:
            return

        conversation.resolution_status = status
        if escalation_info:
            conversation.escalation_info = escalation_info
        conversation.updated_at = datetime.now()

    def add_agent_response(self, conversation_id: str, response: str):
        """Store an agent response in conversation history for context"""
        conversation = self.conversations.get(conversation_id)
        if not conversation:
            return

        conversation.agent_responses.append(response)

    # ========================================================================
    # CONTEXT RETRIEVAL
    # ========================================================================

    def get_conversation_summary(self, conversation_id: str) -> str:
        """Get a human-readable summary of a conversation"""
        conversation = self.conversations.get(conversation_id)
        if not conversation:
            return ""

        customer_messages = [m for m in conversation.messages if m.from_customer]
        agent_messages = [m for m in conversation.messages if not m.from_customer]

        issues_str = ", ".join(conversation.issues) if conversation.issues else "None"
        topics_str = ", ".join(sorted(list(conversation.topic_keywords))[:5]) if conversation.topic_keywords else "None"
        channels_str = ", ".join(conversation.channels_used)
        duration_hours = (conversation.updated_at - conversation.created_at).total_seconds() / 3600

        summary = f"""
CONVERSATION SUMMARY (ID: {conversation.conversation_id})
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
📊 Metrics:
   • Messages: {len(customer_messages)} customer + {len(agent_messages)} agent
   • Channels: {channels_str}
   • Duration: {duration_hours:.1f} hours
   • Status: {conversation.resolution_status.upper()}

🎯 Content:
   • Issues: {issues_str}
   • Topics: {topics_str}
   • Sentiment: {self.get_sentiment_trend_summary(conversation_id)}

⏰ Timing:
   • Created: {conversation.created_at.strftime('%Y-%m-%d %H:%M:%S')}
   • Updated: {conversation.updated_at.strftime('%Y-%m-%d %H:%M:%S')}
"""
        return summary

    def get_full_context(
        self,
        customer_id: str,
        conversation_id: str
    ) -> Dict:
        """
        Get complete context for a customer interaction.

        Returns comprehensive data about both customer and conversation.
        """
        customer = self.customers.get(customer_id)
        conversation = self.conversations.get(conversation_id)

        if not customer or not conversation:
            return {}

        customer_messages = [m for m in conversation.messages if m.from_customer]
        agent_messages = [m for m in conversation.messages if not m.from_customer]

        return {
            'customer': {
                'id': customer.customer_id,
                'name': customer.name,
                'company': customer.company,
                'segment': customer.segment,
                'is_vip': customer.is_vip,
                'emails': customer.emails,
                'phones': customer.phones,
                'total_conversations': len(customer.conversations),
                'total_messages': customer.total_messages,
                'preferred_channel': customer.preferred_channel,
                'last_contact': customer.last_contact_date.isoformat(),
                'all_topics': self.get_topics_for_customer(customer_id),
                'sentiment_summary': self.get_sentiment_summary_for_customer(customer_id)
            },
            'conversation': {
                'id': conversation.conversation_id,
                'channels_used': conversation.channels_used,
                'issues': conversation.issues,
                'message_count': len(conversation.messages),
                'customer_messages': len(customer_messages),
                'agent_messages': len(agent_messages),
                'sentiment_history': conversation.sentiment_history,
                'sentiment_trend': self.get_sentiment_trend_summary(conversation_id),
                'topics': sorted(list(conversation.topic_keywords)),
                'resolution_status': conversation.resolution_status,
                'escalation_info': conversation.escalation_info,
                'created_at': conversation.created_at.isoformat(),
                'updated_at': conversation.updated_at.isoformat()
            }
        }

    def get_message_history_for_display(
        self,
        conversation_id: str,
        max_messages: int = 10
    ) -> str:
        """
        Get formatted message history for display to agent.

        Args:
            conversation_id: The conversation
            max_messages: Maximum messages to show (most recent)

        Returns:
            Formatted message history
        """
        conversation = self.conversations.get(conversation_id)
        if not conversation:
            return ""

        # Get most recent messages
        messages = conversation.messages[-max_messages:]

        output = "CONVERSATION HISTORY\n"
        output += "━" * 80 + "\n"

        for msg in messages:
            from_who = "👤 CUSTOMER" if msg.from_customer else "🤖 AGENT"
            timestamp = msg.timestamp.strftime("%H:%M")

            output += f"\n[{timestamp}] {from_who} ({msg.channel})\n"
            output += f"Sentiment: {msg.sentiment} | Issue: {msg.issue_type}\n"
            output += f"Message: {msg.content[:200]}"
            if len(msg.content) > 200:
                output += "..."
            output += "\n"

        return output

    def get_customer_history_summary(self, customer_id: str) -> str:
        """Get summary of customer's entire history"""
        customer = self.customers.get(customer_id)
        if not customer:
            return ""

        summary = f"""
CUSTOMER HISTORY SUMMARY
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
👤 {customer.name} @ {customer.company}

📊 Metrics:
   • Customer ID: {customer.customer_id}
   • Segment: {customer.segment}
   • VIP: {customer.is_vip}
   • Total Messages: {customer.total_messages}
   • Total Conversations: {len(customer.conversations)}
   • Preferred Channel: {customer.preferred_channel or 'Unknown'}

📧 Contact Info:
   • Emails: {', '.join(customer.emails) if customer.emails else 'None'}
   • Phones: {', '.join(customer.phones) if customer.phones else 'None'}

🎯 Topics Discussed:
   • {', '.join(self.get_topics_for_customer(customer_id)) if self.get_topics_for_customer(customer_id) else 'None yet'}

📈 Sentiment Trend:
   • {self.get_sentiment_summary_for_customer(customer_id)}

⏰ Engagement:
   • Member Since: {customer.created_at.strftime('%Y-%m-%d')}
   • Last Contact: {customer.last_contact_date.strftime('%Y-%m-%d %H:%M')}
"""
        return summary
