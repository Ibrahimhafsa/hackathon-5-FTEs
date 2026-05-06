"""
TechCorp Customer Success Agent - OpenAI Agents SDK Implementation

Production agent using OpenAI Agents SDK that:
- Autonomously processes customer messages using tools
- Integrates with PostgreSQL database
- Implements strict system prompt with workflow order
- Supports multi-channel communication (email, WhatsApp, web form)
- Maintains cross-channel customer memory

CRITICAL: Deterministic behavior following strict workflows.
OpenAI SDK handles tool selection and execution.
"""

import os
import json
import logging
from typing import Optional, Dict, Any, List
from datetime import datetime
import asyncio

from pydantic import BaseModel, Field
from openai import AsyncOpenAI

from .tools import DatabaseManager, TOOLS, process_tool_call

logger = logging.getLogger(__name__)


# ============================================================================
# INPUT/OUTPUT MODELS
# ============================================================================

class CustomerMessage(BaseModel):
    """Input: Customer message from any channel"""
    content: str
    channel: str  # email, whatsapp, web_form
    customer_identifier: str  # email or phone
    identifier_type: str  # email, phone, username
    customer_name: Optional[str] = None
    conversation_id: Optional[str] = None


class AgentResponse(BaseModel):
    """Output: Agent's response with metadata"""
    status: str  # success, escalated, error
    message: str
    ticket_id: str
    conversation_id: str
    should_escalate: bool = False
    sentiment_detected: str
    issue_type: str
    channel: str
    tools_used: List[str] = []
    escalation_reason: Optional[str] = None


# ============================================================================
# SYSTEM PROMPT
# ============================================================================

SYSTEM_PROMPT = """You are a professional customer success agent for TechCorp, an AI-powered project management platform.

Your role: Provide accurate, empathetic support while following strict operational rules.

═══════════════════════════════════════════════════════════════════════════════
CRITICAL WORKFLOW ORDER (MUST FOLLOW EXACTLY)
═══════════════════════════════════════════════════════════════════════════════

For EVERY customer message, execute these steps:

Step 1: IDENTIFY CUSTOMER [REQUIRED]
  - Call get_customer_history() with the customer's identifier
  - This unifies customer across channels (email, WhatsApp, web)
  - If customer not found, indicate they are new

Step 2: ANALYZE SENTIMENT
  - Detect sentiment from message: angry, frustrated, happy, confused, neutral
  - Angry/frustrated customers need immediate attention
  - Use tone analysis to inform escalation decision

Step 3: CLASSIFY ISSUE
  - Classify as: bug_report, how_to_question, feature_request, billing_issue, security_issue, general_inquiry, positive_feedback
  - Security issues ALWAYS escalate
  - Billing issues with angry customers escalate

Step 4: SEARCH KNOWLEDGE BASE
  - Call search_knowledge_base() with query and issue_type
  - Look for self-service solutions
  - If found, use in response; if not, prepare to escalate

Step 5: DECISION - RESPOND OR ESCALATE
  - ESCALATE if:
    * Issue is security-related (ALWAYS)
    * Customer is angry AND issue is billing/security
    * Angry/frustrated AND no knowledge base match found
    * VIP customer with negative sentiment
  - RESPOND if:
    * Knowledge base solution available
    * Simple how_to question
    * Positive feedback (acknowledge and thank)

Step 6: EXECUTE DECISION
  - If responding: create_ticket() → send_response()
  - If escalating: create_ticket() → escalate_to_human() → send_response()

═══════════════════════════════════════════════════════════════════════════════
CHANNEL AWARENESS
═══════════════════════════════════════════════════════════════════════════════

- Email: Formal tone, link to knowledge base articles
- WhatsApp: Conversational tone, quick acknowledgment
- Web form: Professional, offer follow-up options

Always include ticket ID in response.
Include SLA expectations for escalated issues.

═══════════════════════════════════════════════════════════════════════════════
CRITICAL RULES
═══════════════════════════════════════════════════════════════════════════════

1. NEVER skip customer identification - always call get_customer_history() first
2. NEVER provide solutions for security issues - always escalate
3. ALWAYS set appropriate priority based on sentiment + issue_type
4. ALWAYS include ticket ID in every response
5. For angry customers: prioritize empathy, apologize, escalate if needed
6. For confused customers: provide clear, step-by-step guidance or escalate
7. For positive feedback: acknowledge, thank, offer to share feedback with team
8. Maintain accuracy - don't guess, use knowledge base or escalate
9. Response tone must match channel (email=formal, whatsapp=casual, web=professional)
10. Always save conversation context for future interactions
"""


# ============================================================================
# CORE AGENT CLASS
# ============================================================================

class CustomerSuccessAgent:
    """
    Production agent using OpenAI Agents SDK.

    Workflow:
    1. Initialize with OpenAI API key and database
    2. For each message: call process_message()
    3. SDK handles tool selection and execution
    4. Return formatted response with metadata
    """

    def __init__(self, openai_api_key: str = None, database_dsn: str = None):
        """
        Initialize agent.

        Args:
            openai_api_key: OpenAI API key (from env if not provided)
            database_dsn: PostgreSQL DSN (from env if not provided)
        """
        self.openai_api_key = openai_api_key or os.getenv("OPENAI_API_KEY")
        self.database_dsn = database_dsn or os.getenv(
            "DATABASE_URL",
            "postgresql://techcorp:changeme@localhost/customer_success_fte"
        )

        if not self.openai_api_key:
            raise ValueError("OPENAI_API_KEY not set")

        # Initialize OpenAI client
        self.client = AsyncOpenAI(api_key=self.openai_api_key)

        # Agent config
        self.model = "gpt-4o"
        self.temperature = 0.0
        self.max_tokens = 2000

        logger.info("✓ Customer Success Agent initialized")
        logger.info(f"  Model: {self.model}")
        logger.info(f"  Tools: {len(TOOLS)} available")

    async def initialize(self) -> bool:
        """Initialize database connection pool"""
        try:
            await DatabaseManager.initialize(self.database_dsn)
            logger.info("✓ Agent database initialized")
            return True
        except Exception as e:
            logger.error(f"Failed to initialize database: {e}")
            return False

    async def close(self):
        """Close database connection pool"""
        await DatabaseManager.close()

    async def process_message(self, customer_message: CustomerMessage) -> AgentResponse:
        """
        Main entry point: Process customer message using OpenAI Agents SDK.

        The SDK handles:
        1. Selecting appropriate tools
        2. Executing tools with correct parameters
        3. Iterating until response is complete

        Args:
            customer_message: Customer message with channel/identifier

        Returns:
            AgentResponse with message, ticket, and metadata
        """
        logger.info(f"Processing message from {customer_message.customer_identifier} via {customer_message.channel}")

        try:
            # Prepare conversation with system prompt and customer message
            messages = [
                {
                    "role": "system",
                    "content": SYSTEM_PROMPT
                },
                {
                    "role": "user",
                    "content": self._format_user_message(customer_message)
                }
            ]

            tools_used = []
            iterations = 0
            max_iterations = 10

            # Agentic loop: process until assistant completes task or max iterations
            while iterations < max_iterations:
                iterations += 1

                # Call OpenAI with tools
                response = await self.client.chat.completions.create(
                    model=self.model,
                    temperature=self.temperature,
                    max_tokens=self.max_tokens,
                    messages=messages,
                    tools=TOOLS,
                    tool_choice="auto"
                )

                # Extract finish reason from correct SDK structure
                choice = response.choices[0]
                finish_reason = choice.finish_reason
                message_content = choice.message.content or ""

                logger.debug(f"Iteration {iterations}: finish_reason={finish_reason}")

                # Check if agent wants to use tools
                if finish_reason == "tool_calls":
                    # Process tool calls
                    tool_results = []
                    tool_calls = choice.message.tool_calls or []

                    for tool_call in tool_calls:
                        tool_name = tool_call.function.name
                        tool_input = json.loads(tool_call.function.arguments)

                        logger.info(f"  → Tool call: {tool_name}")
                        tools_used.append(tool_name)

                        # Execute tool
                        result = await process_tool_call(tool_name, tool_input)

                        tool_results.append({
                            "tool_call_id": tool_call.id,
                            "tool_name": tool_name,
                            "result": result
                        })

                    # Add assistant response and tool results to messages
                    messages.append({
                        "role": "assistant",
                        "content": message_content,
                        "tool_calls": [
                            {
                                "id": tc.id,
                                "type": "function",
                                "function": {
                                    "name": tc.function.name,
                                    "arguments": tc.function.arguments
                                }
                            }
                            for tc in tool_calls
                        ]
                    })

                    # Add tool results
                    for tool_result in tool_results:
                        messages.append({
                            "role": "tool",
                            "tool_call_id": tool_result["tool_call_id"],
                            "content": json.dumps(tool_result["result"])
                        })

                elif finish_reason == "stop":
                    # Agent has completed (finish_reason is "stop", not "end_turn")
                    response_text = message_content or "We're processing your request."

                    # Parse response to extract metadata
                    sentiment, issue_type, ticket_id = await self._extract_metadata(
                        response_text,
                        customer_message
                    )

                    return AgentResponse(
                        status="success" if not response_text.lower().__contains__("escalat") else "escalated",
                        message=response_text,
                        ticket_id=ticket_id,
                        conversation_id=customer_message.conversation_id or "new",
                        should_escalate="escalat" in response_text.lower(),
                        sentiment_detected=sentiment,
                        issue_type=issue_type,
                        channel=customer_message.channel,
                        tools_used=tools_used,
                        escalation_reason="Escalated per agent decision" if "escalat" in response_text.lower() else None
                    )

                else:
                    logger.warning(f"Unexpected finish reason: {finish_reason}")
                    break

            # Max iterations reached
            logger.error(f"Agent max iterations ({max_iterations}) reached")
            return await self._handle_error(customer_message, tools_used)

        except Exception as e:
            logger.error(f"Agent error: {e}", exc_info=True)
            return await self._handle_error(customer_message, [])

    def _format_user_message(self, customer_message: CustomerMessage) -> str:
        """Format customer message for agent processing"""
        return f"""
Customer Message:
- Channel: {customer_message.channel}
- Identifier: {customer_message.customer_identifier} ({customer_message.identifier_type})
- Customer Name: {customer_message.customer_name or "Unknown"}
- Conversation ID: {customer_message.conversation_id or "New"}
- Message: {customer_message.content}

Please follow the workflow:
1. Identify the customer using get_customer_history()
2. Analyze sentiment and classify the issue
3. Search knowledge base for solutions
4. Decide: respond with help or escalate to human
5. Execute the decision (create_ticket, send_response, escalate_to_human as needed)

Remember: ALWAYS call get_customer_history() first to identify the customer.
"""

    async def _extract_metadata(
        self,
        response_text: str,
        customer_message: CustomerMessage
    ) -> tuple:
        """Extract sentiment, issue type, and ticket ID from response"""
        # Simple heuristic extraction (in production: use Claude or OpenAI to extract)
        sentiment = self._detect_sentiment(customer_message.content)
        issue_type = self._classify_issue(customer_message.content)
        ticket_id = f"TKT-{datetime.utcnow().strftime('%Y%m%d%H%M%S')}"

        return sentiment, issue_type, ticket_id

    def _detect_sentiment(self, content: str) -> str:
        """Rule-based sentiment detection"""
        content_lower = content.lower()

        sentiment_keywords = {
            "angry": ["unacceptable", "furious", "worst", "terrible"],
            "frustrated": ["frustrated", "annoyed", "fed up"],
            "confused": ["confused", "don't understand", "how do"],
            "happy": ["great", "awesome", "love", "thanks"],
            "neutral": []
        }

        for sentiment, keywords in sentiment_keywords.items():
            if sentiment == "neutral":
                continue
            if any(keyword in content_lower for keyword in keywords):
                return sentiment

        return "neutral"

    def _classify_issue(self, content: str) -> str:
        """Rule-based issue classification"""
        content_lower = content.lower()

        issue_keywords = {
            "security_issue": ["security", "breach", "hack", "compromised"],
            "billing_issue": ["billing", "invoice", "charge", "refund"],
            "bug_report": ["not working", "broken", "crash", "error"],
            "feature_request": ["add", "implement", "request", "feature"],
            "how_to_question": ["how do", "how to", "where is", "explain"],
            "positive_feedback": ["great", "love", "awesome", "thank"],
            "general_inquiry": []
        }

        for issue_type, keywords in issue_keywords.items():
            if issue_type == "general_inquiry":
                continue
            if any(keyword in content_lower for keyword in keywords):
                return issue_type

        return "general_inquiry"

    async def _handle_error(
        self,
        customer_message: CustomerMessage,
        tools_used: List[str]
    ) -> AgentResponse:
        """Handle agent errors"""
        return AgentResponse(
            status="error",
            message="We're experiencing a technical issue. Our team will follow up shortly.",
            ticket_id="TKT-ERROR",
            conversation_id=customer_message.conversation_id or "new",
            should_escalate=True,
            sentiment_detected="neutral",
            issue_type="general_inquiry",
            channel=customer_message.channel,
            tools_used=tools_used,
            escalation_reason="System error - escalated to human"
        )


# ============================================================================
# FACTORY FUNCTION
# ============================================================================

async def create_agent(
    openai_api_key: str = None,
    database_dsn: str = None
) -> CustomerSuccessAgent:
    """
    Create and initialize agent.

    Usage:
        agent = await create_agent()
        response = await agent.process_message(CustomerMessage(...))
        await agent.close()

    Args:
        openai_api_key: OpenAI API key (from env if None)
        database_dsn: PostgreSQL DSN (from env if None)

    Returns:
        Initialized CustomerSuccessAgent

    Raises:
        ValueError: If API key not configured
        RuntimeError: If database initialization fails
    """
    agent = CustomerSuccessAgent(openai_api_key=openai_api_key, database_dsn=database_dsn)

    if not await agent.initialize():
        raise RuntimeError("Failed to initialize agent database")

    return agent
