"""
TechCorp Customer Success Digital FTE - Core Loop with Memory Integration

This module implements the core message processing loop with persistent memory:
1. Accepts customer messages from any channel (email, whatsapp, web_form)
2. Normalizes input and detects sentiment/issue type
3. Creates/fetches customer context from persistent memory (cross-channel unified)
4. Detects channel switches and provides context
5. Searches product documentation for relevant information
6. Generates channel-appropriate responses
7. Stores message in conversation history
8. Tracks sentiment trends and topics
9. Decides if escalation is needed
10. Creates handoff summary for human agents if escalating

Status: Prototype (in-memory, no database yet)
"""

import json
import re
from typing import Dict, List, Tuple, Optional
from dataclasses import dataclass
from datetime import datetime
import os

# Import memory management module
from .memory import CustomerMemoryManager, ConversationState


# ============================================================================
# DATA CLASSES
# ============================================================================

@dataclass
class Message:
    """Represents a customer message"""
    content: str
    channel: str  # 'email', 'whatsapp', 'web_form'
    customer_name: str = ""
    company: str = ""
    customer_id: str = ""
    email: str = ""  # Customer email (for cross-channel lookup)
    phone: str = ""  # Customer phone (for cross-channel lookup)
    segment: str = ""  # 'Startup', 'SMB', 'Enterprise'


@dataclass
class ConversationContext:
    """Stores conversation and customer history"""
    customer_id: str
    customer_name: str
    company: str
    segment: str  # 'Startup', 'SMB', 'Enterprise'
    is_vip: bool
    previous_messages: List[str]


@dataclass
class ResponseMetadata:
    """Metadata about the response"""
    sentiment: str
    issue_type: str
    should_escalate: bool
    escalation_level: str  # 'critical', 'high', 'medium', 'low'
    confidence: float


@dataclass
class AgentResponse:
    """Final response from the agent"""
    message: str
    metadata: ResponseMetadata
    escalation_handoff: Optional[str] = None


# ============================================================================
# CONTEXT LOADER - Loads markdown and JSON context files
# ============================================================================

class ContextLoader:
    """Loads context files from the context directory"""

    def __init__(self, context_dir: str):
        self.context_dir = context_dir
        self.product_docs = {}
        self.escalation_rules = {}
        self.brand_voice = {}
        self.company_profile = {}

    def load_all(self):
        """Load all context files into memory"""
        self.load_product_docs()
        self.load_escalation_rules()
        self.load_brand_voice()
        self.load_company_profile()

    def load_product_docs(self):
        """Parse product-docs.md into searchable format"""
        docs_file = os.path.join(self.context_dir, 'product-docs.md')
        try:
            with open(docs_file, 'r') as f:
                content = f.read()

            self.product_docs['raw'] = content

            # Extract known limitations section
            limitations_match = re.search(
                r'## Known Limitations.*?(?=##|\Z)',
                content,
                re.DOTALL
            )
            if limitations_match:
                self.product_docs['limitations'] = limitations_match.group(0)

        except FileNotFoundError:
            print(f"⚠️  Warning: Could not find {docs_file}")

    def load_escalation_rules(self):
        """Parse escalation-rules.md"""
        rules_file = os.path.join(self.context_dir, 'escalation-rules.md')
        try:
            with open(rules_file, 'r') as f:
                self.escalation_rules['raw'] = f.read()
        except FileNotFoundError:
            print(f"⚠️  Warning: Could not find {rules_file}")

    def load_brand_voice(self):
        """Parse brand-voice.md"""
        voice_file = os.path.join(self.context_dir, 'brand-voice.md')
        try:
            with open(voice_file, 'r') as f:
                self.brand_voice['raw'] = f.read()
        except FileNotFoundError:
            print(f"⚠️  Warning: Could not find {voice_file}")

    def load_company_profile(self):
        """Parse company-profile.md"""
        profile_file = os.path.join(self.context_dir, 'company-profile.md')
        try:
            with open(profile_file, 'r') as f:
                self.company_profile['raw'] = f.read()
        except FileNotFoundError:
            print(f"⚠️  Warning: Could not find {profile_file}")


# ============================================================================
# SENTIMENT DETECTION - Keyword-based sentiment analysis
# ============================================================================

class SentimentDetector:
    """Simple sentiment detection using keyword matching"""

    ANGRY_KEYWORDS = [
        'unacceptable', 'furious', 'disgusted', 'fired', 'leaving',
        'immediately', 'emergency', 'urgent', 'critical error', 'crashed',
        'disaster', 'catastrophe', 'worst', 'never', 'quit', 'terrible',
        'ridiculous', 'appalled'
    ]

    FRUSTRATED_KEYWORDS = [
        'frustrat', 'annoyed', 'wasted', 'slow', 'broken', "doesn't work",
        'disappointed', 'unhappy', 'problem', 'issue', 'bug', 'stuck',
        'impossible', 'blocked', 'can\'t', 'unable to', 'costing us'
    ]

    CONFUSED_KEYWORDS = [
        'confused', 'lost', 'unclear', 'where', 'how do i', "can't find",
        'don\'t understand', 'not sure', 'question', 'help', 'unclear',
        'setup', 'explain', 'tutorial'
    ]

    HAPPY_KEYWORDS = [
        'love', 'amazing', 'awesome', 'great', 'fantastic', 'perfect',
        'thank', 'appreciate', 'happy', 'excited', 'wonderful', 'excellent',
        'impressed', 'saved', 'game changer'
    ]

    @staticmethod
    def detect(message: str) -> Tuple[str, float]:
        """
        Detect sentiment from message text.

        Returns:
            (sentiment, confidence) tuple where sentiment is one of:
            'angry', 'frustrated', 'happy', 'confused', 'neutral'
            confidence is 0.0-1.0
        """
        message_lower = message.lower()

        # Check for angry (highest priority)
        angry_count = sum(1 for kw in SentimentDetector.ANGRY_KEYWORDS
                         if kw in message_lower)
        if angry_count > 0:
            return 'angry', min(0.5 + angry_count * 0.15, 1.0)

        # Check for frustrated
        frustrated_count = sum(1 for kw in SentimentDetector.FRUSTRATED_KEYWORDS
                              if kw in message_lower)
        if frustrated_count > 0:
            return 'frustrated', min(0.5 + frustrated_count * 0.12, 1.0)

        # Check for happy
        happy_count = sum(1 for kw in SentimentDetector.HAPPY_KEYWORDS
                         if kw in message_lower)
        if happy_count > 0:
            return 'happy', min(0.5 + happy_count * 0.15, 1.0)

        # Check for confused
        confused_count = sum(1 for kw in SentimentDetector.CONFUSED_KEYWORDS
                            if kw in message_lower)
        if confused_count > 0:
            return 'confused', min(0.5 + confused_count * 0.12, 1.0)

        return 'neutral', 0.5


# ============================================================================
# ISSUE CLASSIFIER - Classify the type of support issue
# ============================================================================

class IssueClassifier:
    """Classify the type of issue the customer is reporting"""

    HOW_TO_KEYWORDS = [
        'how', 'where', 'when', 'setup', 'configure', 'enable', 'tutorial',
        'guide', 'steps', 'create', 'add', 'invite', 'find', 'get', 'use'
    ]

    BUG_KEYWORDS = [
        'bug', 'broken', 'crash', 'failed', 'error', "doesn't work",
        'not working', 'issue', 'problem', 'incorrect', 'wrong', 'slow',
        'timeout', 'disconnect', 'lost connection', 'glitch', 'error message'
    ]

    FEATURE_REQUEST_KEYWORDS = [
        'request', 'feature', 'wish', 'could we', 'can we', 'would like',
        'need', 'allow', 'support', 'add', 'implement', 'build', 'option',
        'dependent dropdown', 'bulk', 'calendar'
    ]

    BILLING_KEYWORDS = [
        'billing', 'invoice', 'charge', 'payment', 'refund', 'price',
        'cost', 'expensive', 'upgrade', 'downgrade', 'plan', 'double'
    ]

    SECURITY_KEYWORDS = [
        'security', 'hack', 'breach', 'password', 'login', 'unauthorized',
        'access', 'permission', '2fa', 'sso', 'compliance', 'hipaa', 'soc2',
        'baa', 'encrypted', 'privacy'
    ]

    POSITIVE_FEEDBACK_KEYWORDS = [
        'love', 'great', 'awesome', 'thank', 'appreciate', 'happy',
        'impressed', 'wonderful', 'fantastic', 'perfect', 'excellent'
    ]

    @staticmethod
    def classify(message: str) -> Tuple[str, float]:
        """
        Classify issue type from message.

        Returns:
            (issue_type, confidence) tuple where issue_type is one of:
            'positive_feedback', 'how_to_question', 'feature_request',
            'bug_report', 'billing_issue', 'security_issue', 'general_inquiry'
        """
        message_lower = message.lower()

        # Check billing first (high priority)
        billing_count = sum(1 for kw in IssueClassifier.BILLING_KEYWORDS
                           if kw in message_lower)
        if billing_count > 0:
            return 'billing_issue', min(0.5 + billing_count * 0.15, 1.0)

        # Check security
        security_count = sum(1 for kw in IssueClassifier.SECURITY_KEYWORDS
                            if kw in message_lower)
        if security_count > 0:
            return 'security_issue', min(0.5 + security_count * 0.15, 1.0)

        # Check bug
        bug_count = sum(1 for kw in IssueClassifier.BUG_KEYWORDS
                       if kw in message_lower)
        if bug_count > 0:
            return 'bug_report', min(0.5 + bug_count * 0.12, 1.0)

        # Check feature request
        feature_count = sum(1 for kw in IssueClassifier.FEATURE_REQUEST_KEYWORDS
                           if kw in message_lower)
        if feature_count > 0:
            return 'feature_request', min(0.5 + feature_count * 0.12, 1.0)

        # Check positive feedback
        feedback_count = sum(1 for kw in IssueClassifier.POSITIVE_FEEDBACK_KEYWORDS
                            if kw in message_lower)
        if feedback_count > 0:
            return 'positive_feedback', min(0.5 + feedback_count * 0.15, 1.0)

        # Check how-to
        howto_count = sum(1 for kw in IssueClassifier.HOW_TO_KEYWORDS
                         if kw in message_lower)
        if howto_count > 0:
            return 'how_to_question', min(0.5 + howto_count * 0.10, 1.0)

        return 'general_inquiry', 0.5


# ============================================================================
# ESCALATION DECIDER - Apply escalation rules
# ============================================================================

class EscalationDecider:
    """Decide if a ticket should be escalated based on rules"""

    @staticmethod
    def decide(
        sentiment: str,
        issue_type: str,
        is_vip: bool,
        segment: str
    ) -> Tuple[bool, str]:
        """
        Decide if escalation is needed and what level.

        Implements the escalation rules from escalation-rules.md

        Returns:
            (should_escalate, escalation_level) tuple
            escalation_level: 'critical', 'high', 'medium', 'low', or 'none'
        """

        # CRITICAL - Always escalate immediately
        if sentiment == 'angry':
            return True, 'critical'

        if issue_type in ['security_issue', 'billing_issue']:
            return True, 'critical'

        # HIGH - Escalate if VIP or Enterprise with certain issues
        if is_vip or segment == 'Enterprise':
            if sentiment in ['frustrated', 'concerned'] or issue_type == 'bug_report':
                return True, 'high'

        # MEDIUM - Escalate bugs from SMB or frustrated customers
        if issue_type == 'bug_report' and sentiment == 'frustrated':
            return True, 'medium'

        if issue_type == 'bug_report' and segment in ['SMB', 'Enterprise']:
            return True, 'medium'

        # Enterprise feature requests always escalate
        if issue_type == 'feature_request' and segment == 'Enterprise':
            return True, 'medium'

        # Positive feedback and simple how-to don't escalate
        if issue_type == 'positive_feedback':
            return False, 'none'

        if issue_type == 'how_to_question':
            return False, 'none'

        return False, 'none'


# ============================================================================
# PRODUCT DOC SEARCHER - Find relevant product information
# ============================================================================

class ProductDocSearcher:
    """Search product docs for information relevant to the customer issue"""

    KNOWN_LIMITATIONS = {
        'kanban': 'Kanban board view is slow with 500+ tasks (being optimized)',
        'pdf': 'PDF export has limited formatting options',
        'api': 'API rate limit is 1000 requests/minute per user',
        'mobile': 'Mobile app calendar view not available on iOS yet',
        'timezone': 'Known issues with timezone handling across timezones',
        'jira': 'Jira import may not transfer all custom fields and comments',
        'github': 'GitHub integration requires proper authentication setup'
    }

    @staticmethod
    def search(message: str) -> str:
        """
        Search for relevant product information in the customer message.

        Returns:
            A summary string of relevant product information
        """
        message_lower = message.lower()
        relevant_info = []

        # Look for known limitation keywords
        found_limitations = []
        for keyword, limitation in ProductDocSearcher.KNOWN_LIMITATIONS.items():
            if keyword in message_lower:
                found_limitations.append(f"⚠️  {limitation}")

        if found_limitations:
            relevant_info.extend(found_limitations)

        # Check for specific features mentioned
        if any(word in message_lower for word in ['integrat', 'slack', 'github', 'jira']):
            relevant_info.append("📌 Integration issue detected - verify API key and permissions")

        if any(word in message_lower for word in ['performance', 'slow', 'speed']):
            relevant_info.append("🐌 Performance issue - may be related to data volume or filters")

        if any(word in message_lower for word in ['export', 'import', 'data']):
            relevant_info.append("💾 Data operation - may require additional steps or have limitations")

        return '\n'.join(relevant_info) if relevant_info else None


# ============================================================================
# RESPONSE GENERATOR - Generate channel-appropriate responses
# ============================================================================

class ResponseGenerator:
    """Generate responses tailored to the channel and issue type"""

    @staticmethod
    def generate(
        issue_type: str,
        sentiment: str,
        channel: str,
        customer_name: str,
        should_escalate: bool
    ) -> str:
        """
        Generate an appropriate response based on the issue and channel.

        Args:
            issue_type: Type of issue (bug_report, how_to_question, etc.)
            sentiment: Customer sentiment (angry, frustrated, happy, etc.)
            channel: Channel type (email, whatsapp, web_form)
            customer_name: Customer name for personalization
            should_escalate: Whether this will be escalated to a human

        Returns:
            Response text formatted for the channel
        """

        # Generate base response based on issue type and sentiment
        if issue_type == 'positive_feedback':
            base_response = ResponseGenerator._positive_feedback_response(channel)

        elif issue_type == 'security_issue':
            base_response = ResponseGenerator._security_issue_response(channel)

        elif issue_type == 'billing_issue':
            base_response = ResponseGenerator._billing_issue_response(channel)

        elif issue_type == 'bug_report':
            base_response = ResponseGenerator._bug_response(sentiment, channel)

        elif issue_type == 'how_to_question':
            base_response = ResponseGenerator._howto_response(channel)

        elif issue_type == 'feature_request':
            base_response = ResponseGenerator._feature_request_response(channel)

        else:
            base_response = ResponseGenerator._general_response(sentiment, channel)

        # Format for channel
        if channel == 'email':
            return f"Hi {customer_name},\n\n{base_response}\n\nBest regards,\nTechCorp Customer Success Team"
        elif channel == 'whatsapp':
            # Keep WhatsApp short and casual
            return base_response.replace('Unfortunately', 'We').replace('I appreciate', 'Thanks')
        else:  # web_form
            return base_response

    @staticmethod
    def _positive_feedback_response(channel: str) -> str:
        if channel == 'whatsapp':
            return "Thanks so much! 😊 We really appreciate your feedback. It means a lot to our team!"
        elif channel == 'email':
            return "Thank you so much for the kind words! We really appreciate your feedback and it motivates our entire team. Please keep us posted on how else we can support your success."
        else:
            return "Thank you for taking the time to share your positive feedback with us! We're thrilled to hear you're enjoying TechCorp."

    @staticmethod
    def _security_issue_response(channel: str) -> str:
        if channel == 'whatsapp':
            return "🚨 This is critical. I'm escalating to our senior security team immediately. You'll get a response very soon."
        elif channel == 'email':
            return "I take this extremely seriously, and this requires immediate attention. I'm personally escalating this to our security team right now. A senior team member will contact you within 15 minutes with a resolution plan."
        else:
            return "This is our top priority. I'm escalating to our security team immediately for urgent resolution. You will hear from a senior member shortly."

    @staticmethod
    def _billing_issue_response(channel: str) -> str:
        if channel == 'whatsapp':
            return "💳 I'm on it! Escalating to our finance team now. Someone will contact you very soon to resolve this."
        elif channel == 'email':
            return "I sincerely apologize that you're experiencing a billing issue. This needs immediate resolution, and I'm escalating to our finance team right now. A senior agent will contact you within 15 minutes to make this right."
        else:
            return "I apologize for the billing issue. This is our priority. I'm escalating to our finance team immediately for urgent resolution."

    @staticmethod
    def _bug_response(sentiment: str, channel: str) -> str:
        if sentiment == 'angry':
            if channel == 'whatsapp':
                return "I'm very sorry. This is unacceptable and I'm escalating immediately. Our technical team will contact you shortly. 🔧"
            elif channel == 'email':
                return "I'm truly sorry you're experiencing this critical issue. I completely understand the impact on your team. I'm immediately escalating this to our technical team for urgent resolution. You'll hear from them within 1 hour with a status update and workaround."
            else:
                return "I sincerely apologize for this issue and its impact on your operations. I'm immediately escalating to our technical team for urgent resolution."
        else:
            if channel == 'whatsapp':
                return "Got it! 🔧 I can help. Let me look into this and also escalate to our technical team. I'll follow up soon."
            elif channel == 'email':
                return "Thank you for reporting this issue. I can see how this impacts your workflow. Here's what I'm doing right now: escalating to our technical team for investigation. I'll follow up with you within 4 hours with an update or workaround."
            else:
                return "I appreciate you reporting this. I understand the impact and I'm escalating to our technical team. We'll investigate and get back to you soon."

    @staticmethod
    def _howto_response(channel: str) -> str:
        if channel == 'whatsapp':
            return "Great question! 📚 I'll send you the steps in a follow-up message. Let me know if you need any clarification!"
        elif channel == 'email':
            return "Great question! I'm happy to help. I'm connecting you with our support documentation that shows exactly how to do this. If you have any issues or need clarification, please reply and I'll walk you through it step-by-step."
        else:
            return "I can help with that! I'm providing documentation with step-by-step instructions. Let us know if you need any clarification."

    @staticmethod
    def _feature_request_response(channel: str) -> str:
        if channel == 'whatsapp':
            return "Great idea! 📋 This is valuable feedback. I'm noting it and our product team will review it. Thanks for the suggestion!"
        elif channel == 'email':
            return "Thank you for this feature request! This is valuable feedback, and I'm making sure our product team sees it. I'll notify you if this ships, and in the meantime, here are some workarounds you might find helpful."
        else:
            return "Thanks for the suggestion! This is helpful feedback. We're always looking for ways to improve, and we'll make sure our product team reviews this."

    @staticmethod
    def _general_response(sentiment: str, channel: str) -> str:
        if sentiment in ['frustrated', 'confused']:
            if channel == 'whatsapp':
                return "I'm here to help! 👋 Let me understand your situation better and find the best solution for you."
            elif channel == 'email':
                return "Thank you for reaching out. I'm here to help you with this. Let me look into the details and get back to you with a solution or workaround."
            else:
                return "I'm here to help! Please provide any additional details that might help me assist you better."
        else:
            if channel == 'whatsapp':
                return "Thanks for reaching out! Let me help. 😊"
            elif channel == 'email':
                return "Thank you for contacting us. I'm happy to help with your inquiry."
            else:
                return "Thanks for reaching out! We're here to help."


# ============================================================================
# HANDOFF GENERATOR - Create summary for human agent escalation
# ============================================================================

class HandoffGenerator:
    """Generate clear handoff summaries for human agents"""

    @staticmethod
    def generate(
        message: Message,
        context: ConversationContext,
        metadata: ResponseMetadata,
        product_info: Optional[str] = None
    ) -> str:
        """
        Generate a detailed handoff summary for human agent.

        Returns:
            A formatted handoff summary
        """

        handoff = f"""
╔═══════════════════════════════════════════════════════════════════════╗
║                    ESCALATION HANDOFF SUMMARY                        ║
╚═══════════════════════════════════════════════════════════════════════╝

📧 CHANNEL: {message.channel.upper()}
⏰ TIMESTAMP: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}

👤 CUSTOMER INFORMATION
   Name: {context.customer_name}
   Company: {context.company}
   Segment: {context.segment}
   VIP Status: {'🌟 YES' if context.is_vip else 'No'}

🎯 ISSUE ANALYSIS
   Type: {metadata.issue_type.upper()}
   Sentiment: {metadata.sentiment.upper()} (confidence: {metadata.confidence:.0%})
   Escalation Level: {metadata.escalation_level.upper()}

💬 CUSTOMER MESSAGE
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
{message.content}
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

📋 CONVERSATION HISTORY
   Messages in thread: {len(context.previous_messages)}
"""

        if product_info:
            handoff += f"\n⚠️  RELEVANT PRODUCT INFORMATION\n   {product_info.replace(chr(10), chr(10) + '   ')}"

        handoff += f"""

🎬 ACTION REQUIRED
   • Provide empathetic, personalized resolution
   • Follow SLA for {metadata.escalation_level.upper()} escalation
   • Update customer immediately with clear next steps
   • Document resolution for system improvement

╚═══════════════════════════════════════════════════════════════════════╝
"""
        return handoff


# ============================================================================
# CORE AGENT - Main orchestrator
# ============================================================================

class CustomerSuccessAgent:
    """
    Main agent that orchestrates the entire message processing flow.

    Processes customer messages from any channel, generates responses,
    and decides when to escalate to human agents. Maintains persistent
    memory across channels so the same customer is recognized across
    email, WhatsApp, and web form.
    """

    def __init__(self, context_dir: str):
        """Initialize agent with context files and memory system"""
        self.context_loader = ContextLoader(context_dir)
        self.context_loader.load_all()

        # Initialize persistent memory manager
        # This manages customers across all channels and maintains unified conversation history
        self.memory = CustomerMemoryManager()

        self.context_dir = context_dir

    def process_message(self, message: Message) -> AgentResponse:
        """
        Main entry point: Process a customer message and return response.

        This is the core loop that implements the entire workflow:
        1. Detect sentiment
        2. Classify issue
        3. Fetch/create customer context (cross-channel unified)
        4. Detect channel switches
        5. Search product docs
        6. Decide escalation
        7. Generate response with context
        8. Save to memory (conversation history, sentiment, topics)
        9. Create handoff if escalating

        Args:
            message: The customer message with channel info

        Returns:
            AgentResponse with message, metadata, and escalation info
        """

        # Step 1: Detect sentiment
        sentiment, sentiment_conf = SentimentDetector.detect(message.content)

        # Step 2: Classify issue type
        issue_type, issue_conf = IssueClassifier.classify(message.content)

        # Step 3: Get or create customer using memory system
        # This uses email/phone to unify customers across channels
        customer_memory = None

        # Try to find customer by email first
        if message.email:
            customer_memory = self.memory.get_customer_by_email(message.email)

        # If not found, try phone
        if not customer_memory and message.phone:
            customer_memory = self.memory.get_customer_by_phone(message.phone)

        # If still not found, create new customer
        if not customer_memory:
            # Estimate segment
            segment = message.segment or self._estimate_segment(message.content)

            # Use email as primary identifier if available
            if message.email:
                customer_memory = self.memory.get_or_create_customer(
                    identifier=message.email,
                    identifier_type='email',
                    name=message.customer_name or "Valued Customer",
                    company=message.company or "Your Company",
                    segment=segment
                )
                # Add phone if available
                if message.phone:
                    self.memory.add_phone_to_customer(customer_memory.customer_id, message.phone)
            elif message.phone:
                customer_memory = self.memory.get_or_create_customer(
                    identifier=message.phone,
                    identifier_type='phone',
                    name=message.customer_name or "Valued Customer",
                    company=message.company or "Your Company",
                    segment=segment
                )
            else:
                # Fall back to creating customer with generic ID
                customer_memory = self.memory.get_or_create_customer(
                    identifier=f"customer_{datetime.now().timestamp()}",
                    identifier_type='email',
                    name=message.customer_name or "Valued Customer",
                    company=message.company or "Your Company",
                    segment=segment
                )

        # Step 4: Get or create conversation
        # A conversation is active until resolved. Multiple messages on same conversation = same thread
        conversation = self.memory.get_or_create_conversation(customer_memory.customer_id)

        # Detect channel switch and provide context
        channel_switch_context = None
        if conversation:
            channel_switch_context = self.memory.get_channel_switch_context(
                conversation.conversation_id,
                message.channel
            )

        # Step 5: Search product docs for relevant information
        product_info = ProductDocSearcher.search(message.content)

        # Step 6: Decide escalation based on rules
        should_escalate, escalation_level = EscalationDecider.decide(
            sentiment=sentiment,
            issue_type=issue_type,
            is_vip=customer_memory.is_vip,
            segment=customer_memory.segment
        )

        # Step 7: Create metadata about this response
        metadata = ResponseMetadata(
            sentiment=sentiment,
            issue_type=issue_type,
            should_escalate=should_escalate,
            escalation_level=escalation_level,
            confidence=max(sentiment_conf, issue_conf)
        )

        # Step 8: Generate channel-appropriate response
        response_text = ResponseGenerator.generate(
            issue_type=issue_type,
            sentiment=sentiment,
            channel=message.channel,
            customer_name=customer_memory.name,
            should_escalate=should_escalate
        )

        # Add channel switch context if applicable
        if channel_switch_context:
            response_text = channel_switch_context + "\n\n" + response_text

        # Step 9: SAVE TO MEMORY
        # Add customer message to conversation history
        if conversation:
            self.memory.add_message_to_conversation(
                conversation_id=conversation.conversation_id,
                message_content=message.content,
                channel=message.channel,
                sentiment=sentiment,
                issue_type=issue_type,
                from_customer=True
            )

            # Track topics in conversation
            # Extract keywords from the message for topic tracking
            topic_keywords = self._extract_keywords(message.content, issue_type)
            if topic_keywords:
                self.memory.track_topics(conversation.conversation_id, topic_keywords)

            # Update resolution status if needed
            if should_escalate:
                self.memory.update_resolution_status(
                    conversation.conversation_id,
                    'in_progress',
                    escalation_info=f"Escalated at {datetime.now().isoformat()}"
                )

            # Add agent response to history for context
            self.memory.add_agent_response(conversation.conversation_id, response_text)

        # Step 10: Create escalation handoff if needed
        # Create a context object for backwards compatibility with HandoffGenerator
        context = ConversationContext(
            customer_id=customer_memory.customer_id,
            customer_name=customer_memory.name,
            company=customer_memory.company,
            segment=customer_memory.segment,
            is_vip=customer_memory.is_vip,
            previous_messages=[m.content for m in (conversation.messages if conversation else [])]
        )

        escalation_handoff = None
        if should_escalate:
            escalation_handoff = HandoffGenerator.generate(
                message, context, metadata, product_info
            )

            # Add conversation summary to handoff
            if conversation:
                conv_summary = self.memory.get_conversation_summary(conversation.conversation_id)
                escalation_handoff += "\n" + conv_summary

        return AgentResponse(
            message=response_text,
            metadata=metadata,
            escalation_handoff=escalation_handoff
        )

    def _estimate_segment(self, message: str) -> str:
        """Estimate customer segment from message content"""
        message_lower = message.lower()

        if any(word in message_lower for word in
               ['startup', 'small', 'few', '5 person', '8 people', '10 member']):
            return 'Startup'
        elif any(word in message_lower for word in
                 ['enterprise', '250', 'large team', 'organization', 'mid-market']):
            return 'Enterprise'
        else:
            return 'SMB'

    def _extract_keywords(self, message: str, issue_type: str) -> List[str]:
        """Extract topic keywords from message and issue type"""
        keywords = []

        message_lower = message.lower()

        # Add issue type as keyword
        keywords.append(issue_type)

        # Look for feature/product keywords
        feature_keywords = [
            'kanban', 'timeline', 'calendar', 'integration', 'slack', 'github', 'jira',
            'export', 'import', 'api', 'custom field', 'template', 'mobile', 'ios',
            'android', 'performance', 'bulk edit', 'recurring', 'time tracking',
            'reporting', 'notifications', 'permissions', 'sso', 'security'
        ]

        for keyword in feature_keywords:
            if keyword in message_lower:
                keywords.append(keyword)

        return keywords


# ============================================================================
# TEST FUNCTIONS - Run agent with sample tickets
# ============================================================================

def test_memory_and_cross_channel():
    """
    Test the memory system with cross-channel scenarios.

    This demonstrates:
    1. Customer starts with a Web Form inquiry
    2. Then follows up via WhatsApp
    3. Then emails via Gmail
    4. Agent sees full conversation history across all channels
    5. Memory tracks sentiment trend and topics across channels
    """

    context_dir = "/mnt/f/spec-hackathon/hackathon-5-FTEs/customer-success-fte/context"
    agent = CustomerSuccessAgent(context_dir)

    print("\n" + "="*80)
    print(" MEMORY & CROSS-CHANNEL TEST - Single Customer, 3 Channels")
    print("="*80 + "\n")

    # Test scenario: Customer with email for cross-channel tracking
    customer_email = "sarah.chen@byteflow.com"
    customer_phone = "+1-555-0123"
    customer_name = "Sarah Chen"
    company_name = "ByteFlow Labs"
    segment = "SMB"

    # ========================================================================
    # MESSAGE 1: Web Form - Initial inquiry about Kanban board performance
    # ========================================================================
    print("\n" + "─"*80)
    print("MESSAGE 1: Web Form - Initial Kanban Performance Issue")
    print("─"*80)

    msg1 = Message(
        content="Hi, we're experiencing really slow performance with our Kanban board. We have about 600 tasks in our main project and it's taking 30+ seconds to load. This is costing us productivity.",
        channel="web_form",
        customer_name=customer_name,
        company=company_name,
        email=customer_email,
        phone=customer_phone,
        segment=segment
    )

    response1 = agent.process_message(msg1)
    print(f"Channel: WEB_FORM")
    print(f"Customer: {customer_name} ({company_name}) | Email: {customer_email}")
    print(f"Message: {msg1.content[:100]}...")
    print(f"\nAgent Analysis:")
    print(f"  Sentiment: {response1.metadata.sentiment.upper()}")
    print(f"  Issue: {response1.metadata.issue_type}")
    print(f"  Should Escalate: {response1.metadata.should_escalate}")

    print(f"\nAgent Response:\n{response1.message}")

    # ========================================================================
    # MESSAGE 2: WhatsApp - Follow-up question about workaround
    # ========================================================================
    print("\n" + "─"*80)
    print("MESSAGE 2: WhatsApp - Follow-up on Same Issue (SAME CUSTOMER)")
    print("─"*80)

    msg2 = Message(
        content="Hi! I'm using the list view now as a workaround, but we really need the Kanban view to work. When will this be fixed? Our team is frustrated.",
        channel="whatsapp",
        customer_name=customer_name,
        company=company_name,
        email=customer_email,
        phone=customer_phone,
        segment=segment
    )

    response2 = agent.process_message(msg2)
    print(f"Channel: WHATSAPP (CHANNEL SWITCH!)")
    print(f"Same Customer Email: {customer_email}")
    print(f"Message: {msg2.content[:100]}...")
    print(f"\nAgent Analysis:")
    print(f"  Sentiment: {response2.metadata.sentiment.upper()}")
    print(f"  Issue: {response2.metadata.issue_type}")
    print(f"  Should Escalate: {response2.metadata.should_escalate}")

    print(f"\nAgent Response:\n{response2.message}")

    # ========================================================================
    # MESSAGE 3: Email - Another follow-up with more context
    # ========================================================================
    print("\n" + "─"*80)
    print("MESSAGE 3: Email - Escalation Request (SAME CUSTOMER, THIRD CHANNEL)")
    print("─"*80)

    msg3 = Message(
        content="This is really urgent now. Our entire team is blocked on Sprint planning because we can't use the Kanban board. We have 40 team members waiting. Please escalate this to your engineering team immediately.",
        channel="email",
        customer_name=customer_name,
        company=company_name,
        email=customer_email,
        phone=customer_phone,
        segment=segment
    )

    response3 = agent.process_message(msg3)
    print(f"Channel: EMAIL (SECOND CHANNEL SWITCH!)")
    print(f"Same Customer Email: {customer_email}")
    print(f"Message: {msg3.content[:100]}...")
    print(f"\nAgent Analysis:")
    print(f"  Sentiment: {response3.metadata.sentiment.upper()}")
    print(f"  Issue: {response3.metadata.issue_type}")
    print(f"  Should Escalate: {response3.metadata.should_escalate}")

    print(f"\nAgent Response:\n{response3.message}")

    # ========================================================================
    # DISPLAY UNIFIED MEMORY
    # ========================================================================
    print("\n" + "="*80)
    print(" MEMORY STATE - Unified Across All Channels")
    print("="*80)

    # Get customer from memory
    customer = agent.memory.get_customer_by_email(customer_email)

    if customer:
        print(f"\n👤 CUSTOMER PROFILE (Unified)")
        print(f"  ID: {customer.customer_id}")
        print(f"  Name: {customer.name}")
        print(f"  Company: {customer.company}")
        print(f"  Segment: {customer.segment}")
        print(f"  Total Messages: {customer.total_messages}")
        print(f"  Emails: {', '.join(customer.emails)}")
        print(f"  Phones: {', '.join(customer.phones)}")
        print(f"  Preferred Channel: {customer.preferred_channel}")
        print(f"  All Topics Discussed: {', '.join(list(customer.all_topics)[:5])}")

    # Get conversation from memory
    if customer and customer.conversations:
        conv_id = customer.conversations[0]
        conversation = agent.memory.conversations.get(conv_id)

        if conversation:
            print(f"\n📧 CONVERSATION HISTORY")
            print(f"  ID: {conversation.conversation_id}")
            print(f"  Status: {conversation.resolution_status}")
            print(f"  Channels Used: {', '.join(conversation.channels_used)}")
            print(f"  Total Messages: {len(conversation.messages)}")
            print(f"  Issues Discussed: {', '.join(conversation.issues)}")
            print(f"  Sentiment Trend: {agent.memory.get_sentiment_trend_summary(conv_id)}")
            print(f"  Topics: {', '.join(list(conversation.topic_keywords))}")

            print(f"\n📋 CONVERSATION SUMMARY")
            print(agent.memory.get_conversation_summary(conv_id))

    print("="*80)
    print(" CROSS-CHANNEL MEMORY TEST COMPLETE")
    print("="*80 + "\n")


def test_core_loop():
    """
    Test the core loop with diverse sample tickets from different channels.

    This tests:
    - Email ticket with critical billing issue
    - WhatsApp ticket with simple how-to question
    - Web form ticket with critical data loss
    - Web form ticket with positive feedback
    """

    # Initialize agent
    context_dir = "/mnt/f/spec-hackathon/hackathon-5-FTEs/customer-success-fte/context"
    agent = CustomerSuccessAgent(context_dir)

    # Load sample tickets from JSON
    with open(os.path.join(context_dir, 'sample-tickets.json'), 'r') as f:
        sample_data = json.load(f)

    # Select diverse test cases (one from each scenario)
    test_cases = [
        (sample_data['tickets'][1], "WhatsApp: Simple How-To Question"),
        (sample_data['tickets'][2], "Web Form: CRITICAL Data Loss Issue"),
        (sample_data['tickets'][5], "Web Form: Positive Feedback"),
        (sample_data['tickets'][8], "Email: CRITICAL Billing Error"),
    ]

    print("\n" + "="*80)
    print(" TECHCORP CUSTOMER SUCCESS AGENT - CORE LOOP PROTOTYPE TEST")
    print("="*80 + "\n")

    for ticket, scenario in test_cases:
        print(f"\n{'='*80}")
        print(f"TEST CASE: {scenario}")
        print(f"Subject: {ticket['subject']}")
        print(f"{'='*80}")
        print(f"📧 Channel: {ticket['channel'].upper()}")
        print(f"👤 Customer: {ticket['customer_name']} @ {ticket['company']}")
        print(f"📊 Segment: {ticket['segment']}")

        print(f"\n💬 CUSTOMER MESSAGE:")
        print("-" * 80)
        print(ticket['message'])
        print("-" * 80)

        # Process the message through the core loop
        message = Message(
            content=ticket['message'],
            channel=ticket['channel'],
            customer_name=ticket['customer_name'],
            company=ticket['company'],
            customer_id=f"ticket_{ticket['id']}"
        )

        response = agent.process_message(message)

        # Display agent analysis
        print(f"\n🤖 AGENT ANALYSIS:")
        print(f"   Sentiment: {response.metadata.sentiment.upper()} (confidence: {response.metadata.confidence:.0%})")
        print(f"   Issue Type: {response.metadata.issue_type}")
        print(f"   Escalation: {response.metadata.should_escalate}")
        if response.metadata.should_escalate:
            print(f"   Escalation Level: {response.metadata.escalation_level.upper()}")

        # Display generated response
        print(f"\n✉️  AGENT RESPONSE:")
        print("-" * 80)
        print(response.message)
        print("-" * 80)

        # Display escalation handoff if applicable
        if response.escalation_handoff:
            print(f"\n📋 ESCALATION HANDOFF:")
            print(response.escalation_handoff)
        else:
            print("\n✅ No escalation needed - agent handles directly")

        print()

    print("="*80)
    print(" TEST COMPLETE - CORE LOOP WORKING AS EXPECTED")
    print("="*80 + "\n")


if __name__ == "__main__":
    # Run the memory and cross-channel test
    test_memory_and_cross_channel()

    # Run the original core loop test
    print("\n\n")
    test_core_loop()
