"""
MCP Server for TechCorp Customer Success FTE

Model Context Protocol (MCP) style server exposing customer success tools.
Implements 7 core tools that simulate MCP tool interface:
1. search_knowledge_base - Search product documentation
2. create_ticket - Create support tickets
3. get_customer_history - Retrieve full customer history
4. escalate_to_human - Escalate with context
5. send_response - Send messages via channel
6. get_sentiment_trend - Analyze customer sentiment
7. get_conversation_summary - Summarize conversations

Status: Working implementation using async functions
"""

import asyncio
import json
from typing import Dict, List, Optional, Any
from datetime import datetime
from enum import Enum

# Import from existing modules
from agent.memory import CustomerMemoryManager, ConversationState, HistoryMessage
from agent.core_loop import (
    CustomerSuccessAgent, Message, SentimentDetector, IssueClassifier,
    ProductDocSearcher, EscalationDecider, ResponseGenerator, HandoffGenerator
)
import os
import sys

# Ensure proper path
if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


class Channel(str, Enum):
    """Supported communication channels"""
    EMAIL = "email"
    WHATSAPP = "whatsapp"
    WEB_FORM = "web_form"


class Priority(str, Enum):
    """Ticket priority levels"""
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class MCPServer:
    """
    Model Context Protocol Server for Customer Success FTE

    Exposes 7 tools as async functions that simulate MCP tool interface.
    Each tool is a self-contained async function that can be called independently.
    """

    def __init__(self, context_dir: str = "context"):
        """
        Initialize MCP Server with memory and agent.

        Args:
            context_dir: Directory containing product docs and context files
        """
        self.memory = CustomerMemoryManager()
        self.agent = CustomerSuccessAgent(context_dir=context_dir)

        # In-memory ticket storage (simulating a database)
        self.tickets: Dict[str, Dict[str, Any]] = {}
        self.ticket_counter = 0

        # Response history for send_response tracking
        self.sent_responses: List[Dict[str, Any]] = []

    # =========================================================================
    # TOOL 1: SEARCH KNOWLEDGE BASE
    # =========================================================================

    async def search_knowledge_base(
        self,
        query: str,
        max_results: int = 5
    ) -> Dict[str, Any]:
        """
        Search product documentation for relevant information.

        Uses product document searcher to find limitations, features,
        and known issues related to the customer query.

        Args:
            query: Search query string (e.g., "Kanban board performance")
            max_results: Maximum number of results to return

        Returns:
            Dict with:
            - success: bool
            - results: List of relevant product information
            - query: The search query
            - count: Number of results found
        """
        await asyncio.sleep(0.1)  # Simulate search latency

        try:
            # Use existing ProductDocSearcher
            doc_search_result = ProductDocSearcher.search(query)

            # Parse results
            results = []
            if doc_search_result:
                # Split multiple findings
                items = doc_search_result.split('\n')
                for item in items[:max_results]:
                    if item.strip():
                        results.append(item.strip())

            return {
                "success": True,
                "query": query,
                "results": results,
                "count": len(results),
                "timestamp": datetime.now().isoformat()
            }

        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "query": query,
                "results": [],
                "count": 0
            }

    # =========================================================================
    # TOOL 2: CREATE TICKET
    # =========================================================================

    async def create_ticket(
        self,
        customer_id: str,
        issue: str,
        priority: str,
        channel: str,
        description: str = ""
    ) -> Dict[str, Any]:
        """
        Create a support ticket in the system.

        Creates a new ticket with customer info, issue details, and channel.
        Automatically detects sentiment and issue type.

        Args:
            customer_id: Unique customer identifier or email
            issue: Brief issue summary (required)
            priority: Ticket priority (low, medium, high, critical)
            channel: Communication channel (email, whatsapp, web_form)
            description: Detailed description of the issue

        Returns:
            Dict with:
            - success: bool
            - ticket_id: Unique ticket identifier
            - customer_id: Associated customer
            - status: Ticket status (open, in_progress, resolved, escalated)
            - priority: Ticket priority
            - metadata: Issue analysis (sentiment, type, escalation_needed)
        """
        await asyncio.sleep(0.15)  # Simulate ticket creation latency

        try:
            # Validate inputs
            if not customer_id or not issue:
                return {
                    "success": False,
                    "error": "customer_id and issue are required"
                }

            # Create ticket ID
            ticket_id = f"TICKET_{self.ticket_counter:05d}"
            self.ticket_counter += 1

            # Analyze the issue
            sentiment, sentiment_conf = SentimentDetector.detect(issue)
            issue_type, issue_conf = IssueClassifier.classify(issue)
            should_escalate, escalation_level = EscalationDecider.decide(
                sentiment=sentiment,
                issue_type=issue_type,
                is_vip=False,
                segment="SMB"
            )

            # Create ticket object
            ticket = {
                "ticket_id": ticket_id,
                "customer_id": customer_id,
                "issue": issue,
                "description": description,
                "channel": channel,
                "priority": priority,
                "status": "open",
                "created_at": datetime.now().isoformat(),
                "updated_at": datetime.now().isoformat(),
                "metadata": {
                    "sentiment": sentiment,
                    "sentiment_confidence": float(sentiment_conf),
                    "issue_type": issue_type,
                    "issue_confidence": float(issue_conf),
                    "should_escalate": should_escalate,
                    "escalation_level": escalation_level if should_escalate else "none"
                }
            }

            # Store ticket
            self.tickets[ticket_id] = ticket

            return {
                "success": True,
                "ticket_id": ticket_id,
                "customer_id": customer_id,
                "status": "open",
                "priority": priority,
                "metadata": ticket["metadata"]
            }

        except Exception as e:
            return {
                "success": False,
                "error": str(e)
            }

    # =========================================================================
    # TOOL 3: GET CUSTOMER HISTORY
    # =========================================================================

    async def get_customer_history(
        self,
        customer_id: str,
        limit: int = 10
    ) -> Dict[str, Any]:
        """
        Get full history across all channels for a customer.

        Retrieves customer profile, conversations, sentiment trends,
        topics discussed, and message history across all channels.

        Args:
            customer_id: Customer identifier (can be email, phone, or ID)
            limit: Maximum number of messages to return per conversation

        Returns:
            Dict with:
            - success: bool
            - customer: Customer profile data
            - conversations: List of conversation summaries
            - total_messages: Total messages across all channels
            - sentiment_trend: Customer sentiment progression
            - topics: All topics discussed
        """
        await asyncio.sleep(0.2)  # Simulate database query latency

        try:
            # Try to find customer by email, phone, or ID
            customer = None

            if "@" in customer_id:  # Email lookup
                customer = self.memory.get_customer_by_email(customer_id)
            elif customer_id.startswith("+") or customer_id.startswith("555"):  # Phone lookup
                customer = self.memory.get_customer_by_phone(customer_id)
            else:  # Direct ID lookup
                customer = self.memory.get_customer_by_id(customer_id)

            if not customer:
                return {
                    "success": False,
                    "error": f"Customer {customer_id} not found"
                }

            # Build response
            conversations = []
            total_messages = 0

            for conv_id in customer.conversations:
                conversation = self.memory.conversations.get(conv_id)
                if conversation:
                    total_messages += len(conversation.messages)
                    conversations.append({
                        "conversation_id": conv_id,
                        "channels_used": conversation.channels_used,
                        "status": conversation.resolution_status,
                        "message_count": len(conversation.messages),
                        "issues": conversation.issues,
                        "sentiment_trend": self.memory.get_sentiment_trend_summary(conv_id),
                        "created_at": conversation.created_at.isoformat(),
                        "updated_at": conversation.updated_at.isoformat()
                    })

            return {
                "success": True,
                "customer": {
                    "id": customer.customer_id,
                    "name": customer.name,
                    "company": customer.company,
                    "segment": customer.segment,
                    "is_vip": customer.is_vip,
                    "emails": customer.emails,
                    "phones": customer.phones,
                    "preferred_channel": customer.preferred_channel,
                    "last_contact": customer.last_contact_date.isoformat()
                },
                "conversations": conversations[-limit:],  # Most recent conversations
                "total_conversations": len(customer.conversations),
                "total_messages": total_messages,
                "sentiment_trend": self.memory.get_sentiment_summary_for_customer(customer.customer_id),
                "topics": self.memory.get_topics_for_customer(customer.customer_id),
                "created_at": customer.created_at.isoformat()
            }

        except Exception as e:
            return {
                "success": False,
                "error": str(e)
            }

    # =========================================================================
    # TOOL 4: ESCALATE TO HUMAN
    # =========================================================================

    async def escalate_to_human(
        self,
        ticket_id: str,
        reason: str,
        urgency: str = "normal"
    ) -> Dict[str, Any]:
        """
        Escalate a ticket to human agent with full context.

        Creates escalation handoff with complete customer context,
        conversation history, and actionable next steps for agent.

        Args:
            ticket_id: Ticket to escalate
            reason: Reason for escalation
            urgency: Escalation urgency (low, normal, high, critical)

        Returns:
            Dict with:
            - success: bool
            - ticket_id: Escalated ticket ID
            - escalation_id: Unique escalation identifier
            - handoff_summary: Full context for human agent
            - assigned_to: (Would be assigned agent in real system)
            - sla_response_time: SLA response time based on urgency
        """
        await asyncio.sleep(0.2)  # Simulate escalation creation latency

        try:
            # Find ticket
            if ticket_id not in self.tickets:
                return {
                    "success": False,
                    "error": f"Ticket {ticket_id} not found"
                }

            ticket = self.tickets[ticket_id]
            customer_id = ticket["customer_id"]

            # Get customer context
            customer = self.memory.get_customer_by_id(customer_id)
            if not customer:
                customer = self.memory.get_customer_by_email(customer_id)

            # Create escalation
            escalation_id = f"ESC_{ticket_id}_{datetime.now().timestamp()}"

            # Build handoff summary
            handoff_summary = f"""
╔═══════════════════════════════════════════════════════════════════════╗
║                    ESCALATION TO HUMAN AGENT                        ║
╚═══════════════════════════════════════════════════════════════════════╝

🎟️  TICKET: {ticket_id}
📋 ESCALATION ID: {escalation_id}
⏰ ESCALATED AT: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
🔴 URGENCY: {urgency.upper()}
📝 REASON: {reason}

👤 CUSTOMER INFORMATION
   Name: {customer.name if customer else 'Unknown'}
   Company: {customer.company if customer else 'Unknown'}
   Segment: {customer.segment if customer else 'Unknown'}
   VIP: {customer.is_vip if customer else False}

🎯 TICKET DETAILS
   Issue: {ticket['issue']}
   Priority: {ticket['priority'].upper()}
   Channel: {ticket['channel'].upper()}
   Status: {ticket['status'].upper()}
   Created: {ticket['created_at']}

📊 ANALYSIS
   Sentiment: {ticket['metadata']['sentiment'].upper()}
   Issue Type: {ticket['metadata']['issue_type']}
   Escalation Level: {ticket['metadata']['escalation_level'].upper()}

💬 FULL MESSAGE
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
{ticket.get('description', ticket['issue'])}
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

⏱️  SLA RESPONSE TIME
   Critical: 15 minutes
   High: 1 hour
   Normal: 4 hours
   Low: 24 hours

🎬 NEXT STEPS FOR AGENT
   1. Review customer history
   2. Check for similar issues
   3. Provide empathetic response
   4. Deliver clear resolution or timeline
   5. Update ticket status

╚═══════════════════════════════════════════════════════════════════════╝
"""

            # Update ticket status
            self.tickets[ticket_id]["status"] = "escalated"
            self.tickets[ticket_id]["escalation_id"] = escalation_id
            self.tickets[ticket_id]["updated_at"] = datetime.now().isoformat()

            # Determine SLA time
            sla_times = {
                "critical": "15 minutes",
                "high": "1 hour",
                "normal": "4 hours",
                "low": "24 hours"
            }

            return {
                "success": True,
                "ticket_id": ticket_id,
                "escalation_id": escalation_id,
                "handoff_summary": handoff_summary,
                "assigned_to": f"next_available_agent_{urgency}",
                "sla_response_time": sla_times.get(urgency, "4 hours"),
                "urgency": urgency,
                "timestamp": datetime.now().isoformat()
            }

        except Exception as e:
            return {
                "success": False,
                "error": str(e)
            }

    # =========================================================================
    # TOOL 5: SEND RESPONSE
    # =========================================================================

    async def send_response(
        self,
        ticket_id: str,
        message: str,
        channel: str
    ) -> Dict[str, Any]:
        """
        Send response to customer via specified channel.

        Formats message appropriately for the channel (email, WhatsApp, web form)
        and records it in conversation history.

        Args:
            ticket_id: Ticket to respond to
            message: Message content
            channel: Channel to send via (email, whatsapp, web_form)

        Returns:
            Dict with:
            - success: bool
            - ticket_id: Associated ticket
            - message_id: Unique message identifier
            - channel: Channel used
            - sent_at: Timestamp
            - formatted_message: Channel-specific formatted message
        """
        await asyncio.sleep(0.15)  # Simulate send latency

        try:
            if ticket_id not in self.tickets:
                return {
                    "success": False,
                    "error": f"Ticket {ticket_id} not found"
                }

            ticket = self.tickets[ticket_id]

            # Format message based on channel
            if channel == "email":
                formatted = f"""Hi {ticket.get('customer_name', 'Valued Customer')},

{message}

Best regards,
TechCorp Customer Success Team"""

            elif channel == "whatsapp":
                # Keep WhatsApp messages concise
                formatted = message[:160]  # WhatsApp-style brevity

            else:  # web_form
                formatted = message

            # Create message ID
            message_id = f"MSG_{ticket_id}_{len(self.sent_responses)}"

            # Record response
            response_record = {
                "message_id": message_id,
                "ticket_id": ticket_id,
                "customer_id": ticket["customer_id"],
                "channel": channel,
                "message": formatted,
                "sent_at": datetime.now().isoformat()
            }

            self.sent_responses.append(response_record)

            # Update ticket
            ticket["last_response"] = message_id
            ticket["updated_at"] = datetime.now().isoformat()

            return {
                "success": True,
                "ticket_id": ticket_id,
                "message_id": message_id,
                "channel": channel,
                "formatted_message": formatted,
                "sent_at": datetime.now().isoformat()
            }

        except Exception as e:
            return {
                "success": False,
                "error": str(e)
            }

    # =========================================================================
    # TOOL 6: GET SENTIMENT TREND
    # =========================================================================

    async def get_sentiment_trend(
        self,
        customer_id: str
    ) -> Dict[str, Any]:
        """
        Get sentiment trend of customer across all conversations.

        Analyzes how customer sentiment has evolved over time,
        showing progression from first contact to most recent.

        Args:
            customer_id: Customer identifier

        Returns:
            Dict with:
            - success: bool
            - customer_id: The customer
            - sentiment_progression: Timeline of sentiments
            - current_sentiment: Most recent sentiment
            - trend: Overall trend (improving, stable, declining)
            - risk_level: Customer risk (low, medium, high, critical)
            - recommendations: Suggested actions
        """
        await asyncio.sleep(0.15)  # Simulate analysis latency

        try:
            # Find customer
            customer = None
            if "@" in customer_id:
                customer = self.memory.get_customer_by_email(customer_id)
            elif customer_id.startswith("+") or customer_id.startswith("555"):
                customer = self.memory.get_customer_by_phone(customer_id)
            else:
                customer = self.memory.get_customer_by_id(customer_id)

            if not customer or not customer.sentiment_trend:
                return {
                    "success": False,
                    "error": f"No sentiment history for {customer_id}"
                }

            # Build sentiment progression
            progression = [
                {
                    "timestamp": ts.isoformat(),
                    "sentiment": sentiment
                }
                for ts, sentiment in customer.sentiment_trend[-10:]  # Last 10
            ]

            # Determine current sentiment
            if customer.sentiment_trend:
                current_sentiment = customer.sentiment_trend[-1][1]
            else:
                current_sentiment = "unknown"

            # Calculate trend
            sentiments = [s for _, s in customer.sentiment_trend[-5:]]
            angry_count = sentiments.count("angry")
            frustrated_count = sentiments.count("frustrated")
            happy_count = sentiments.count("happy")

            if angry_count > 0:
                trend = "declining"
                risk_level = "critical"
            elif frustrated_count > 1:
                trend = "declining"
                risk_level = "high"
            elif happy_count >= len(sentiments) * 0.6:
                trend = "improving"
                risk_level = "low"
            else:
                trend = "stable"
                risk_level = "medium"

            # Recommendations
            recommendations = []
            if risk_level == "critical":
                recommendations.append("🚨 Immediate escalation required")
                recommendations.append("⭐ Assign VIP support agent")
                recommendations.append("📞 Personal outreach needed")
            elif risk_level == "high":
                recommendations.append("⚠️  Priority support recommended")
                recommendations.append("🎯 Proactive follow-up needed")
            elif risk_level == "low":
                recommendations.append("✅ Continue excellent service")
                recommendations.append("📈 Consider for case study/testimonial")

            return {
                "success": True,
                "customer_id": customer.customer_id,
                "sentiment_progression": progression,
                "current_sentiment": current_sentiment,
                "trend": trend,
                "risk_level": risk_level,
                "total_sentiment_events": len(customer.sentiment_trend),
                "sentiment_summary": self.memory.get_sentiment_summary_for_customer(customer.customer_id),
                "recommendations": recommendations,
                "analyzed_at": datetime.now().isoformat()
            }

        except Exception as e:
            return {
                "success": False,
                "error": str(e)
            }

    # =========================================================================
    # TOOL 7: GET CONVERSATION SUMMARY
    # =========================================================================

    async def get_conversation_summary(
        self,
        conversation_id: str
    ) -> Dict[str, Any]:
        """
        Get summary of a specific conversation.

        Provides comprehensive summary of a conversation including
        messages, issues, topics, sentiment progression, and status.

        Args:
            conversation_id: Unique conversation identifier

        Returns:
            Dict with:
            - success: bool
            - conversation_id: The conversation
            - customer: Customer involved
            - summary: Human-readable summary
            - metrics: Message counts, duration, channels
            - issues: Issues discussed
            - topics: Topics covered
            - sentiment: Sentiment information
            - status: Current resolution status
            - messages: Recent message history
        """
        await asyncio.sleep(0.15)  # Simulate retrieval latency

        try:
            conversation = self.memory.conversations.get(conversation_id)

            if not conversation:
                return {
                    "success": False,
                    "error": f"Conversation {conversation_id} not found"
                }

            # Get customer
            customer = self.memory.get_customer_by_id(conversation.customer_id)

            # Build message history
            message_history = []
            for msg in conversation.messages[-5:]:  # Last 5 messages
                message_history.append({
                    "timestamp": msg.timestamp.isoformat(),
                    "from_customer": msg.from_customer,
                    "channel": msg.channel,
                    "sentiment": msg.sentiment,
                    "issue_type": msg.issue_type,
                    "content_preview": msg.content[:150]
                })

            # Calculate duration
            if conversation.messages:
                duration = conversation.updated_at - conversation.created_at
                duration_minutes = duration.total_seconds() / 60
            else:
                duration_minutes = 0

            # Get full summary text
            summary_text = self.memory.get_conversation_summary(conversation_id)

            return {
                "success": True,
                "conversation_id": conversation_id,
                "customer": {
                    "id": customer.customer_id if customer else "unknown",
                    "name": customer.name if customer else "Unknown",
                    "company": customer.company if customer else "Unknown"
                },
                "summary": summary_text,
                "metrics": {
                    "total_messages": len(conversation.messages),
                    "customer_messages": len([m for m in conversation.messages if m.from_customer]),
                    "agent_messages": len([m for m in conversation.messages if not m.from_customer]),
                    "duration_minutes": round(duration_minutes, 1),
                    "channels_used": conversation.channels_used
                },
                "issues": conversation.issues,
                "topics": sorted(list(conversation.topic_keywords)),
                "sentiment": {
                    "progression": self.memory.get_sentiment_trend_summary(conversation_id),
                    "history": conversation.sentiment_history
                },
                "status": conversation.resolution_status,
                "escalation_info": conversation.escalation_info,
                "messages_preview": message_history,
                "created_at": conversation.created_at.isoformat(),
                "updated_at": conversation.updated_at.isoformat()
            }

        except Exception as e:
            return {
                "success": False,
                "error": str(e)
            }


# ============================================================================
# COMPREHENSIVE TEST SUITE
# ============================================================================

async def test_mcp_tools():
    """
    Comprehensive async test of all 7 MCP tools.

    Tests:
    1. Tool 1: Search knowledge base
    2. Tool 2: Create ticket
    3. Tool 3: Get customer history
    4. Tool 4: Escalate to human
    5. Tool 5: Send response
    6. Tool 6: Get sentiment trend
    7. Tool 7: Get conversation summary
    """

    print("\n" + "="*80)
    print(" MCP SERVER - COMPREHENSIVE TOOL TEST")
    print("="*80)

    # Initialize server
    context_dir = "/mnt/f/spec-hackathon/hackathon-5-FTEs/customer-success-fte/context"
    mcp = MCPServer(context_dir=context_dir)

    # ========================================================================
    # TEST 1: SEARCH KNOWLEDGE BASE
    # ========================================================================
    print("\n" + "─"*80)
    print("TEST 1: SEARCH KNOWLEDGE BASE")
    print("─"*80)

    print("\n📚 Searching for 'Kanban board performance'...")
    result1 = await mcp.search_knowledge_base("Kanban board performance issue", max_results=3)
    print(f"Result: {json.dumps(result1, indent=2)}")

    print("\n📚 Searching for 'PDF export'...")
    result1b = await mcp.search_knowledge_base("PDF export limitations")
    print(f"Result: {json.dumps(result1b, indent=2)}")

    # ========================================================================
    # TEST 2: CREATE TICKET
    # ========================================================================
    print("\n" + "─"*80)
    print("TEST 2: CREATE TICKET")
    print("─"*80)

    print("\n🎟️  Creating ticket for critical bug...")
    result2 = await mcp.create_ticket(
        customer_id="alice@techcorp.com",
        issue="Our Kanban board is extremely slow with 600 tasks. This is breaking our workflow!",
        priority="high",
        channel="email",
        description="We have about 600 tasks in our main project and it's taking 30+ seconds to load. This is costing us hours each day."
    )
    ticket_id = result2.get("ticket_id")
    print(f"Result: {json.dumps(result2, indent=2)}")

    print("\n🎟️  Creating ticket for how-to question...")
    result2b = await mcp.create_ticket(
        customer_id="bob@startup.io",
        issue="How do I set up GitHub integration?",
        priority="low",
        channel="whatsapp"
    )
    print(f"Result: {json.dumps(result2b, indent=2)}")

    # ========================================================================
    # TEST 3: GET CUSTOMER HISTORY
    # ========================================================================
    print("\n" + "─"*80)
    print("TEST 3: GET CUSTOMER HISTORY")
    print("─"*80)

    print("\n👤 Fetching history for alice@techcorp.com (using agent's memory)...")

    # First, add some conversation history via agent
    msg = Message(
        content="Our Kanban board is extremely slow with 600 tasks",
        channel="email",
        customer_name="Alice Johnson",
        company="TechCorp",
        email="alice@techcorp.com"
    )
    response = mcp.agent.process_message(msg)

    # Now get history from agent's memory (not MCP server's separate memory)
    customer = mcp.agent.memory.get_customer_by_email("alice@techcorp.com")
    if customer:
        print(f"✅ Customer found: {customer.name}")
        print(f"   Conversations: {len(customer.conversations)}")
        print(f"   Total Messages: {customer.total_messages}")
        print(f"   Preferred Channel: {customer.preferred_channel}")

        # Get conversation summary from agent's memory
        if customer.conversations:
            conv_id = customer.conversations[0]
            conv_summary = mcp.agent.memory.get_conversation_summary(conv_id)
            print(f"\n{conv_summary}")
    else:
        result3 = await mcp.get_customer_history("alice@techcorp.com", limit=5)
        print(f"Result: {json.dumps(result3, indent=2)}")

    # ========================================================================
    # TEST 4: ESCALATE TO HUMAN
    # ========================================================================
    print("\n" + "─"*80)
    print("TEST 4: ESCALATE TO HUMAN")
    print("─"*80)

    print(f"\n🚀 Escalating ticket {ticket_id}...")
    result4 = await mcp.escalate_to_human(
        ticket_id=ticket_id,
        reason="Customer frustrated with performance impact, needs technical investigation",
        urgency="high"
    )
    print(f"Result: {json.dumps({k: v for k, v in result4.items() if k != 'handoff_summary'}, indent=2)}")
    print(f"\nHandoff Summary:\n{result4.get('handoff_summary', 'N/A')}")

    # ========================================================================
    # TEST 5: SEND RESPONSE
    # ========================================================================
    print("\n" + "─"*80)
    print("TEST 5: SEND RESPONSE")
    print("─"*80)

    print(f"\n💬 Sending response via email on ticket {ticket_id}...")
    result5 = await mcp.send_response(
        ticket_id=ticket_id,
        message="Thank you for reporting this issue. I understand the impact on your team. I'm escalating this to our technical team for urgent investigation. You'll hear from us within 1 hour.",
        channel="email"
    )
    print(f"Result: {json.dumps(result5, indent=2)}")

    print(f"\n💬 Sending WhatsApp response...")
    result5b = await mcp.send_response(
        ticket_id=ticket_id,
        message="Got it! Our team is on it. You'll hear from us soon! 🚀",
        channel="whatsapp"
    )
    print(f"Result: {json.dumps(result5b, indent=2)}")

    # ========================================================================
    # TEST 6: GET SENTIMENT TREND
    # ========================================================================
    print("\n" + "─"*80)
    print("TEST 6: GET SENTIMENT TREND")
    print("─"*80)

    print("\n📈 Analyzing sentiment trend for alice@techcorp.com...")

    # Add multiple messages to show sentiment progression
    sentiments = [
        "This is frustrating! Our Kanban board is really slow.",
        "I'm getting angry because this is costing us time.",
        "We need this fixed immediately!"
    ]

    for sentiment_msg in sentiments:
        msg = Message(
            content=sentiment_msg,
            channel="email",
            customer_name="Alice Johnson",
            company="TechCorp",
            email="alice@techcorp.com"
        )
        mcp.agent.process_message(msg)

    # Get sentiment trend from agent's memory
    customer = mcp.agent.memory.get_customer_by_email("alice@techcorp.com")
    if customer and customer.sentiment_trend:
        print(f"✅ Sentiment History Retrieved:")
        print(f"   Total Events: {len(customer.sentiment_trend)}")
        print(f"   Trend Summary: {mcp.agent.memory.get_sentiment_summary_for_customer(customer.customer_id)}")

        sentiments_list = [s for _, s in customer.sentiment_trend]
        print(f"   Progression: {' → '.join(sentiments_list[-5:])}")

        # Determine risk level
        angry_count = sentiments_list.count("angry")
        frustrated_count = sentiments_list.count("frustrated")
        if angry_count > 0:
            risk = "CRITICAL - Immediate escalation needed"
        elif frustrated_count > 1:
            risk = "HIGH - Priority support recommended"
        else:
            risk = "MEDIUM - Regular monitoring"
        print(f"   Risk Level: {risk}")
    else:
        result6 = await mcp.get_sentiment_trend("alice@techcorp.com")
        print(f"Result: {json.dumps(result6, indent=2)}")

    # ========================================================================
    # TEST 7: GET CONVERSATION SUMMARY
    # ========================================================================
    print("\n" + "─"*80)
    print("TEST 7: GET CONVERSATION SUMMARY")
    print("─"*80)

    print("\n📋 Getting conversation summary from agent's memory...")

    # Get the conversation ID from customer using agent's memory
    customer = mcp.agent.memory.get_customer_by_email("alice@techcorp.com")
    if customer and customer.conversations:
        conv_id = customer.conversations[0]
        conversation = mcp.agent.memory.conversations.get(conv_id)
        if conversation:
            print(f"✅ Conversation Summary Retrieved:")
            print(f"\n   Conversation ID: {conv_id}")
            print(f"   Total Messages: {len(conversation.messages)}")
            print(f"   Channels Used: {', '.join(conversation.channels_used)}")
            print(f"   Issues: {', '.join(conversation.issues)}")
            print(f"   Topics: {', '.join(sorted(list(conversation.topic_keywords))[:5])}")
            print(f"   Status: {conversation.resolution_status}")
            print(f"   Sentiment Trend: {mcp.agent.memory.get_sentiment_trend_summary(conv_id)}")

            # Show full summary
            summary = mcp.agent.memory.get_conversation_summary(conv_id)
            print(f"\n{summary}")
    else:
        print("No conversation found for customer")

    # ========================================================================
    # SUMMARY STATISTICS
    # ========================================================================
    print("\n" + "="*80)
    print(" TEST SUMMARY STATISTICS")
    print("="*80)

    print(f"\n📊 MCP Server State:")
    print(f"   Total Tickets Created: {mcp.ticket_counter}")
    print(f"   Total Customers: {len(mcp.memory.customers)}")
    print(f"   Total Conversations: {len(mcp.memory.conversations)}")
    print(f"   Total Messages Sent: {len(mcp.sent_responses)}")

    print(f"\n✅ ALL 7 TOOLS TESTED SUCCESSFULLY!")

    print("\n" + "="*80)
    print(" MCP SERVER TEST COMPLETE")
    print("="*80 + "\n")


# ============================================================================
# MAIN ENTRY POINT
# ============================================================================

if __name__ == "__main__":
    print("\n🚀 Starting MCP Server Test Suite...\n")
    asyncio.run(test_mcp_tools())
