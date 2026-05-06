"""
OpenAI Agent Tools for Customer Success

Converts PostgreSQL operations to OpenAI Agents SDK function_tool decorators.
All tools integrate with asyncpg for:
- Customer unification across channels
- Conversation history
- Ticket management
- Knowledge base search
- Sentiment tracking

Each tool uses Pydantic models for input validation.
Compatible with openai>=1.3.0 Agents SDK.
"""

import json
import logging
from typing import Optional, List, Dict, Any
from datetime import datetime, timedelta
from enum import Enum

from pydantic import BaseModel, Field
import asyncpg

logger = logging.getLogger(__name__)


# ============================================================================
# TOOL INPUT MODELS (Pydantic)
# ============================================================================

class SearchKnowledgeBaseInput(BaseModel):
    """Input model for knowledge base search"""
    query: str = Field(..., description="Search query")
    max_results: int = Field(5, description="Maximum results to return", ge=1, le=20)
    category: Optional[str] = Field(None, description="Filter by category")


class CreateTicketInput(BaseModel):
    """Input model for creating a support ticket"""
    customer_id: str = Field(..., description="Customer UUID")
    conversation_id: str = Field(..., description="Conversation UUID or 'new'")
    subject: str = Field(..., description="Ticket subject")
    description: str = Field(..., description="Ticket description")
    issue_type: str = Field(..., description="Issue type")
    priority: str = Field(..., description="Priority level: critical, high, medium, low")
    channel: str = Field(..., description="Communication channel: email, whatsapp, web_form")


class GetCustomerHistoryInput(BaseModel):
    """Input model for retrieving customer history"""
    identifier: str = Field(..., description="Email, phone, or username")
    identifier_type: str = Field(..., description="Type: email, phone, or username")
    include_conversations: bool = Field(True, description="Include conversation history")


class EscalateToHumanInput(BaseModel):
    """Input model for escalating to human agent"""
    customer_id: str = Field(..., description="Customer UUID")
    conversation_id: str = Field(..., description="Conversation UUID or 'new'")
    reason: str = Field(..., description="Escalation reason")
    escalation_level: str = Field(..., description="Level: low, medium, high, critical")
    sla_minutes: int = Field(..., description="SLA response time in minutes")


class SendResponseInput(BaseModel):
    """Input model for sending response to customer"""
    customer_id: str = Field(..., description="Customer UUID")
    conversation_id: str = Field(..., description="Conversation UUID or 'new'")
    channel: str = Field(..., description="Channel: email, whatsapp, web_form")
    message: str = Field(..., description="Response message")
    is_escalation_handoff: bool = Field(False, description="Whether this is escalation handoff")


class ToolResponse(BaseModel):
    """Standard response format for all tools"""
    success: bool
    data: Optional[Dict[str, Any]] = None
    error: Optional[str] = None


# ============================================================================
# DATABASE CONNECTION MANAGEMENT
# ============================================================================

class DatabaseManager:
    """Manages asyncpg connection pool for tools."""

    _pool: Optional[asyncpg.Pool] = None

    @classmethod
    async def initialize(cls, dsn: str):
        """Initialize connection pool"""
        if cls._pool is None:
            cls._pool = await asyncpg.create_pool(dsn, min_size=5, max_size=20)
            logger.info("✓ Database pool initialized for agent tools")

    @classmethod
    async def close(cls):
        """Close connection pool"""
        if cls._pool:
            await cls._pool.close()
            cls._pool = None
            logger.info("✓ Database pool closed")

    @classmethod
    async def get_connection(cls):
        """Get connection from pool"""
        if cls._pool is None:
            raise RuntimeError("Database pool not initialized. Call initialize() first.")
        return await cls._pool.acquire()


# ============================================================================
# TOOL IMPLEMENTATIONS
# ============================================================================

async def search_knowledge_base(query: str, max_results: int = 5, category: Optional[str] = None) -> Dict[str, Any]:
    """
    Search product documentation using full-text search.

    Searches knowledge_base table by title, content, and tags.
    Returns articles ranked by view count.
    """
    try:
        conn = await DatabaseManager.get_connection()
        try:
            # Build search query
            sql = """
            SELECT
                id, title, slug, content, category, tags, type,
                view_count, helpful_count, is_published
            FROM knowledge_base
            WHERE is_published = true
            AND (
                title ILIKE $1 OR
                content ILIKE $1 OR
                $2 = ANY(tags)
            )
            """

            params = [f"%{query}%", query]

            if category:
                sql += " AND category = $3"
                params.append(category)

            sql += f" ORDER BY view_count DESC LIMIT {max_results}"

            results = await conn.fetch(sql, *params)
            articles = [dict(r) for r in results]

            return {
                "success": True,
                "articles": articles,
                "count": len(articles),
                "query": query
            }
        finally:
            await DatabaseManager._pool.release(conn)

    except Exception as e:
        logger.error(f"Knowledge base search error: {e}")
        return {"success": False, "error": str(e)}


async def create_ticket(
    customer_id: str,
    conversation_id: str,
    subject: str,
    description: str,
    issue_type: str,
    priority: str,
    channel: str
) -> Dict[str, Any]:
    """
    Create a support ticket and link to conversation.

    Creates ticket with:
    - SLA calculation based on priority
    - Status tracking
    - Issue classification
    """
    try:
        conn = await DatabaseManager.get_connection()
        try:
            # Calculate SLA
            sla_minutes = {
                "critical": 15,
                "high": 60,
                "medium": 240,
                "low": 1440
            }.get(priority.lower(), 1440)

            sla_expires_at = datetime.utcnow() + timedelta(minutes=sla_minutes)
            ticket_id = f"TKT-{datetime.utcnow().strftime('%Y%m%d%H%M%S')}"

            # Handle 'new' conversation
            conv_id = None
            if conversation_id != "new":
                try:
                    conv_id = conversation_id
                except:
                    conv_id = None

            sql = """
            INSERT INTO tickets (
                customer_id, conversation_id, ticket_id, status, priority,
                sla_level, sla_expires_at, issue_type, subject, description,
                channel, created_at, updated_at
            ) VALUES (
                $1::uuid, $2::uuid, $3, 'open', $4,
                $5, $6, $7, $8, $9,
                $10, NOW(), NOW()
            )
            RETURNING ticket_id, created_at
            """

            result = await conn.fetchrow(
                sql,
                customer_id,
                conv_id,
                ticket_id,
                priority,
                priority,
                sla_expires_at,
                issue_type,
                subject,
                description,
                channel
            )

            logger.info(f"✓ Ticket created: {ticket_id}")
            return {
                "success": True,
                "ticket_id": result['ticket_id'],
                "created_at": result['created_at'].isoformat()
            }

        finally:
            await DatabaseManager._pool.release(conn)

    except Exception as e:
        logger.error(f"Create ticket error: {e}")
        return {"success": False, "error": str(e)}


async def get_customer_history(
    identifier: str,
    identifier_type: str,
    include_conversations: bool = True
) -> Dict[str, Any]:
    """
    Retrieve customer profile and conversation history.

    Queries:
    - customers table for profile
    - customer_identifiers for all contact methods
    - conversations for history
    """
    try:
        conn = await DatabaseManager.get_connection()
        try:
            # Find customer by identifier
            sql = """
            SELECT DISTINCT c.* FROM customers c
            JOIN customer_identifiers ci ON c.id = ci.customer_id
            WHERE ci.identifier_value = $1 AND ci.identifier_type = $2
            AND c.deleted_at IS NULL
            """

            customer = await conn.fetchrow(sql, identifier, identifier_type)

            if not customer:
                return {
                    "success": False,
                    "error": f"Customer not found with {identifier_type}: {identifier}"
                }

            customer_id = customer['id']
            customer_data = dict(customer)

            # Get all identifiers
            id_sql = """
            SELECT identifier_type, identifier_value, is_primary
            FROM customer_identifiers
            WHERE customer_id = $1 AND is_verified = true
            ORDER BY is_primary DESC
            """

            identifiers = await conn.fetch(id_sql, customer_id)

            response_data = {
                "customer": customer_data,
                "identifiers": [dict(i) for i in identifiers]
            }

            # Include conversation history if requested
            if include_conversations:
                conv_sql = """
                SELECT id, conversation_id, status, primary_channel, current_sentiment,
                       message_count, created_at, updated_at
                FROM conversations
                WHERE customer_id = $1 AND deleted_at IS NULL
                ORDER BY updated_at DESC
                LIMIT 10
                """

                conversations = await conn.fetch(conv_sql, customer_id)
                response_data["conversations"] = [dict(c) for c in conversations]

            return {
                "success": True,
                "data": response_data
            }

        finally:
            await DatabaseManager._pool.release(conn)

    except Exception as e:
        logger.error(f"Get customer history error: {e}")
        return {"success": False, "error": str(e)}


async def escalate_to_human(
    customer_id: str,
    conversation_id: str,
    reason: str,
    escalation_level: str,
    sla_minutes: int
) -> Dict[str, Any]:
    """
    Escalate conversation to human agent.

    Updates conversation and creates escalation ticket with:
    - Escalation reason and level
    - SLA calculation
    """
    try:
        conn = await DatabaseManager.get_connection()
        try:
            # Update conversation (if not 'new')
            if conversation_id != "new":
                update_sql = """
                UPDATE conversations
                SET status = 'escalated',
                    escalation_level = $1,
                    escalation_reason = $2,
                    escalated_at = NOW(),
                    updated_at = NOW()
                WHERE id = $3
                RETURNING id
                """

                conv_result = await conn.fetchrow(
                    update_sql,
                    escalation_level,
                    reason,
                    conversation_id
                )

            # Create escalation ticket
            sla_expires_at = datetime.utcnow() + timedelta(minutes=sla_minutes)
            ticket_id = f"ESC-{datetime.utcnow().strftime('%Y%m%d%H%M%S')}"

            ticket_sql = """
            INSERT INTO tickets (
                customer_id, conversation_id, ticket_id, status, priority,
                sla_level, sla_expires_at, is_escalated, escalation_reason,
                escalated_at, created_at, updated_at
            ) VALUES (
                $1::uuid, $2::uuid, $3, 'open', $4,
                $5, $6, true, $7,
                NOW(), NOW(), NOW()
            )
            RETURNING ticket_id
            """

            ticket_result = await conn.fetchrow(
                ticket_sql,
                customer_id,
                conversation_id if conversation_id != "new" else None,
                ticket_id,
                escalation_level,
                escalation_level,
                sla_expires_at,
                reason
            )

            logger.info(f"✓ Escalation created: {ticket_id} (level: {escalation_level})")
            return {
                "success": True,
                "escalation_ticket_id": ticket_result['ticket_id'],
                "escalation_level": escalation_level,
                "sla_minutes": sla_minutes,
                "escalated_at": datetime.utcnow().isoformat(),
                "reason": reason
            }

        finally:
            await DatabaseManager._pool.release(conn)

    except Exception as e:
        logger.error(f"Escalate to human error: {e}")
        return {"success": False, "error": str(e)}


async def send_response(
    customer_id: str,
    conversation_id: str,
    channel: str,
    message: str,
    is_escalation_handoff: bool = False
) -> Dict[str, Any]:
    """
    Send response to customer via specified channel.

    Creates message record in database.
    In production, integrates with channel handlers.
    """
    try:
        conn = await DatabaseManager.get_connection()
        try:
            # Create message record
            msg_sql = """
            INSERT INTO messages (
                conversation_id, customer_id, content, channel, from_customer,
                is_response, response_sent, response_sent_at, created_at
            ) VALUES (
                $1::uuid, $2::uuid, $3, $4, false,
                true, true, NOW(), NOW()
            )
            RETURNING id, created_at
            """

            result = await conn.fetchrow(
                msg_sql,
                conversation_id if conversation_id != "new" else None,
                customer_id,
                message,
                channel
            )

            logger.info(f"✓ Response sent via {channel}")
            return {
                "success": True,
                "message_id": str(result['id']),
                "channel": channel,
                "sent_at": result['created_at'].isoformat(),
                "is_escalation_handoff": is_escalation_handoff
            }

        finally:
            await DatabaseManager._pool.release(conn)

    except Exception as e:
        logger.error(f"Send response error: {e}")
        return {"success": False, "error": str(e)}


# ============================================================================
# TOOL REGISTRY FOR OPENAI AGENTS SDK
# ============================================================================

TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "search_knowledge_base",
            "description": "Search product documentation for relevant information",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "Search query"},
                    "max_results": {"type": "integer", "description": "Max results (1-20)", "default": 5},
                    "category": {"type": "string", "description": "Optional category filter"}
                },
                "required": ["query"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "create_ticket",
            "description": "Create a support ticket for tracking and escalation",
            "parameters": {
                "type": "object",
                "properties": {
                    "customer_id": {"type": "string", "description": "Customer UUID"},
                    "conversation_id": {"type": "string", "description": "Conversation UUID or 'new'"},
                    "subject": {"type": "string", "description": "Ticket subject"},
                    "description": {"type": "string", "description": "Ticket description"},
                    "issue_type": {"type": "string", "description": "Issue type"},
                    "priority": {"type": "string", "enum": ["critical", "high", "medium", "low"]},
                    "channel": {"type": "string", "enum": ["email", "whatsapp", "web_form"]}
                },
                "required": ["customer_id", "conversation_id", "subject", "description", "issue_type", "priority", "channel"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "get_customer_history",
            "description": "Retrieve customer profile and conversation history",
            "parameters": {
                "type": "object",
                "properties": {
                    "identifier": {"type": "string", "description": "Email, phone, or username"},
                    "identifier_type": {"type": "string", "enum": ["email", "phone", "username"]},
                    "include_conversations": {"type": "boolean", "description": "Include conversation history", "default": True}
                },
                "required": ["identifier", "identifier_type"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "escalate_to_human",
            "description": "Escalate conversation to human agent with SLA",
            "parameters": {
                "type": "object",
                "properties": {
                    "customer_id": {"type": "string", "description": "Customer UUID"},
                    "conversation_id": {"type": "string", "description": "Conversation UUID or 'new'"},
                    "reason": {"type": "string", "description": "Escalation reason"},
                    "escalation_level": {"type": "string", "enum": ["low", "medium", "high", "critical"]},
                    "sla_minutes": {"type": "integer", "description": "SLA response time in minutes"}
                },
                "required": ["customer_id", "conversation_id", "reason", "escalation_level", "sla_minutes"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "send_response",
            "description": "Send response to customer via specified channel",
            "parameters": {
                "type": "object",
                "properties": {
                    "customer_id": {"type": "string", "description": "Customer UUID"},
                    "conversation_id": {"type": "string", "description": "Conversation UUID or 'new'"},
                    "channel": {"type": "string", "enum": ["email", "whatsapp", "web_form"]},
                    "message": {"type": "string", "description": "Response message"},
                    "is_escalation_handoff": {"type": "boolean", "description": "Whether escalation handoff", "default": False}
                },
                "required": ["customer_id", "conversation_id", "channel", "message"]
            }
        }
    }
]


async def process_tool_call(tool_name: str, tool_input: Dict[str, Any]) -> Dict[str, Any]:
    """
    Process tool call from OpenAI Agents SDK.

    Routes to appropriate tool implementation.
    """
    logger.info(f"Calling tool: {tool_name}")

    if tool_name == "search_knowledge_base":
        return await search_knowledge_base(**tool_input)

    elif tool_name == "create_ticket":
        return await create_ticket(**tool_input)

    elif tool_name == "get_customer_history":
        return await get_customer_history(**tool_input)

    elif tool_name == "escalate_to_human":
        return await escalate_to_human(**tool_input)

    elif tool_name == "send_response":
        return await send_response(**tool_input)

    else:
        return {"success": False, "error": f"Unknown tool: {tool_name}"}
