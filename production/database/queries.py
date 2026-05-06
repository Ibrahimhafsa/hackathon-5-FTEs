"""
Database Query Helpers

Provides utility functions for common database operations
using asyncpg, complementing the ORM-style operations from tools.py

Used by:
- Message processor
- API endpoints
- Analytics and metrics
"""

import os
import logging
from typing import Optional, List, Dict, Any
from datetime import datetime, timedelta
import asyncpg

logger = logging.getLogger(__name__)


# ============================================================================
# CONNECTION MANAGEMENT
# ============================================================================

async def get_connection(pool: asyncpg.Pool) -> asyncpg.Connection:
    """Get connection from pool"""
    return await pool.acquire()


async def return_connection(pool: asyncpg.Pool, conn: asyncpg.Connection):
    """Return connection to pool"""
    await pool.release(conn)


# ============================================================================
# CUSTOMER QUERIES
# ============================================================================

async def get_or_create_customer(
    pool: asyncpg.Pool,
    identifier: str,
    identifier_type: str,
    customer_name: str = "Customer",
    company: str = None,
    segment: str = "SMB"
) -> str:
    """
    Get existing customer or create new one.

    Args:
        pool: Connection pool
        identifier: Email, phone, or username
        identifier_type: Type of identifier
        customer_name: Customer name
        company: Company name
        segment: Customer segment (startup/smb/enterprise)

    Returns:
        Customer ID (UUID)
    """
    conn = await pool.acquire()
    try:
        # Check if customer already exists
        existing = await conn.fetchval(
            """
            SELECT c.id FROM customers c
            JOIN customer_identifiers ci ON c.id = ci.customer_id
            WHERE ci.identifier_value = $1 AND ci.identifier_type = $2
            AND c.deleted_at IS NULL
            LIMIT 1
            """,
            identifier,
            identifier_type
        )

        if existing:
            return str(existing)

        # Create new customer
        customer_id = await conn.fetchval(
            """
            INSERT INTO customers (
                customer_id, first_name, company_name, segment, preferred_channel,
                created_at, updated_at
            ) VALUES (
                gen_random_uuid(), $1::TEXT, $2::TEXT, $3::TEXT, $4::TEXT,
                NOW(), NOW()
            )
            RETURNING id::text
            """,
            customer_name,
            company or "Unknown Company",
            segment,
            "email"  # Default preferred channel
        )

        # Add identifier
        await conn.execute(
            """
            INSERT INTO customer_identifiers (
                customer_id, identifier_type, identifier_value, is_primary,
                is_verified, created_at
            ) VALUES (
                $1::uuid, $2::TEXT, $3::TEXT, true, true, NOW()
            )
            """,
            customer_id,
            identifier_type,
            identifier
        )

        return customer_id

    finally:
        await pool.release(conn)


async def add_customer_identifier(
    pool: asyncpg.Pool,
    customer_id: str,
    identifier_type: str,
    identifier_value: str,
    is_primary: bool = False
) -> bool:
    """
    Add identifier to existing customer.

    Args:
        pool: Connection pool
        customer_id: Customer UUID
        identifier_type: Type of identifier
        identifier_value: Identifier value
        is_primary: Whether this is primary identifier

    Returns:
        True if successful
    """
    conn = await pool.acquire()
    try:
        await conn.execute(
            """
            INSERT INTO customer_identifiers (
                customer_id, identifier_type, identifier_value, is_primary,
                is_verified, created_at
            ) VALUES (
                $1::uuid, $2::TEXT, $3::TEXT, $4, true, NOW()
            )
            ON CONFLICT (identifier_type, identifier_value) DO NOTHING
            """,
            customer_id,
            identifier_type,
            identifier_value,
            is_primary
        )
        return True

    except Exception as e:
        logger.error(f"Error adding identifier: {e}")
        return False

    finally:
        await pool.release(conn)


# ============================================================================
# CONVERSATION QUERIES
# ============================================================================

async def create_conversation(
    pool: asyncpg.Pool,
    customer_id: str,
    channel: str,
    message_content: str = ""
) -> str:
    """
    Create new conversation.

    Args:
        pool: Connection pool
        customer_id: Customer UUID
        channel: Communication channel
        message_content: Initial message content

    Returns:
        Conversation ID
    """
    conn = await pool.acquire()
    try:
        conversation_id = await conn.fetchval(
            """
            INSERT INTO conversations (
                customer_id, conversation_id, status, primary_channel,
                channels_used, current_sentiment, message_count,
                created_at, updated_at
            ) VALUES (
                $1::uuid, gen_random_uuid()::text, 'open', $2::TEXT,
                ARRAY[$2::TEXT], 'neutral', 1,
                NOW(), NOW()
            )
            RETURNING id::text
            """,
            customer_id,
            channel
        )
        return conversation_id

    finally:
        await pool.release(conn)


async def get_or_create_conversation(
    pool: asyncpg.Pool,
    customer_id: str,
    conversation_id: Optional[str],
    channel: str
) -> str:
    """
    Get existing conversation or create new one.

    Args:
        pool: Connection pool
        customer_id: Customer UUID
        conversation_id: Existing conversation ID or None
        channel: Communication channel

    Returns:
        Conversation ID
    """
    if conversation_id:
        return conversation_id

    return await create_conversation(pool, customer_id, channel)


# ============================================================================
# MESSAGE QUERIES
# ============================================================================

async def save_message(
    pool: asyncpg.Pool,
    conversation_id: str,
    customer_id: str,
    content: str,
    channel: str,
    from_customer: bool = True,
    sentiment: str = "neutral",
    issue_type: Optional[str] = None,
    is_response: bool = False
) -> str:
    """
    Save message to database.

    Args:
        pool: Connection pool
        conversation_id: Conversation ID
        customer_id: Customer ID
        content: Message content
        channel: Communication channel
        from_customer: Whether message is from customer
        sentiment: Detected sentiment
        issue_type: Detected issue type
        is_response: Whether this is a response

    Returns:
        Message ID
    """
    conn = await pool.acquire()
    try:
        message_id = await conn.fetchval(
            """
            INSERT INTO messages (
                conversation_id, customer_id, message_id, content, channel,
                from_customer, sentiment, issue_type, is_response, response_sent,
                created_at
            ) VALUES (
                $1::uuid, $2::uuid, gen_random_uuid()::text, $3::TEXT, $4::TEXT,
                $5, $6::TEXT, $7::TEXT, $8, $9, NOW()
            )
            RETURNING id::text
            """,
            conversation_id,
            customer_id,
            content,
            channel,
            from_customer,
            sentiment,
            issue_type,
            is_response,
            is_response
        )

        # Update conversation message count
        await conn.execute(
            """
            UPDATE conversations
            SET message_count = message_count + 1,
                current_sentiment = $2,
                updated_at = NOW()
            WHERE id = $1::uuid
            """,
            conversation_id,
            sentiment
        )

        return message_id

    finally:
        await pool.release(conn)


async def get_conversation_messages(
    pool: asyncpg.Pool,
    conversation_id: str,
    limit: int = 10
) -> List[Dict[str, Any]]:
    """
    Get recent messages in conversation.

    Args:
        pool: Connection pool
        conversation_id: Conversation ID
        limit: Number of messages to return

    Returns:
        List of message records
    """
    conn = await pool.acquire()
    try:
        messages = await conn.fetch(
            """
            SELECT id, from_customer, content, channel, sentiment, issue_type,
                   created_at
            FROM messages
            WHERE conversation_id = $1::uuid
            ORDER BY created_at DESC
            LIMIT $2
            """,
            conversation_id,
            limit
        )
        return [dict(m) for m in messages]

    finally:
        await pool.release(conn)


# ============================================================================
# METRICS QUERIES
# ============================================================================

async def record_metric(
    pool: asyncpg.Pool,
    agent_id: str,
    metric_type: str,
    metric_value: int,
    metadata: Optional[Dict[str, Any]] = None
) -> bool:
    """
    Record agent metric.

    Args:
        pool: Connection pool
        agent_id: Agent ID
        metric_type: Type of metric
        metric_value: Metric value
        metadata: Additional metadata

    Returns:
        True if successful
    """
    conn = await pool.acquire()
    try:
        now = datetime.utcnow()

        await conn.execute(
            """
            INSERT INTO agent_metrics (
                agent_id, metric_date, metric_hour, messages_processed,
                messages_responded, created_at
            ) VALUES (
                $1::uuid, $2::date, $3, $4, $5, NOW()
            )
            ON CONFLICT (agent_id, metric_date, metric_hour)
            DO UPDATE SET
                messages_processed = agent_metrics.messages_processed + $4,
                messages_responded = agent_metrics.messages_responded + $5,
                updated_at = NOW()
            """,
            agent_id,
            now.date(),
            now.hour,
            1 if metric_type == "message_processed" else 0,
            1 if metric_type == "message_responded" else 0
        )

        return True

    except Exception as e:
        logger.error(f"Error recording metric: {e}")
        return False

    finally:
        await pool.release(conn)


async def get_channel_metrics(
    pool: asyncpg.Pool,
    hours: int = 24
) -> Dict[str, Any]:
    """
    Get metrics by channel for past N hours.

    Args:
        pool: Connection pool
        hours: Number of hours to look back

    Returns:
        Metrics dict with channel breakdown
    """
    conn = await pool.acquire()
    try:
        # Get recent messages grouped by channel
        cutoff = datetime.utcnow() - timedelta(hours=hours)

        metrics = await conn.fetch(
            """
            SELECT
                channel,
                COUNT(*) as total_messages,
                COUNT(CASE WHEN from_customer THEN 1 END) as customer_messages,
                COUNT(CASE WHEN NOT from_customer THEN 1 END) as agent_messages,
                AVG(CASE WHEN sentiment = 'angry' THEN 1 ELSE 0 END) as angry_rate,
                AVG(CASE WHEN sentiment = 'frustrated' THEN 1 ELSE 0 END) as frustrated_rate
            FROM messages
            WHERE created_at > $1
            GROUP BY channel
            """,
            cutoff
        )

        result = {
            "period_hours": hours,
            "channels": {}
        }

        for row in metrics:
            result["channels"][row["channel"]] = {
                "total_messages": row["total_messages"],
                "customer_messages": row["customer_messages"],
                "agent_messages": row["agent_messages"],
                "angry_rate": float(row["angry_rate"] or 0),
                "frustrated_rate": float(row["frustrated_rate"] or 0)
            }

        return result

    finally:
        await pool.release(conn)


# ============================================================================
# TICKET QUERIES
# ============================================================================

async def save_ticket(
    pool: asyncpg.Pool,
    customer_id: str,
    conversation_id: str,
    ticket_id: str,
    priority: str,
    issue_type: str,
    subject: str,
    description: str,
    channel: str
) -> str:
    """
    Save ticket to database.

    Args:
        pool: Connection pool
        customer_id: Customer UUID
        conversation_id: Conversation UUID
        ticket_id: Ticket ID
        priority: Priority level
        issue_type: Type of issue
        subject: Ticket subject
        description: Ticket description
        channel: Communication channel

    Returns:
        Ticket ID
    """
    conn = await pool.acquire()
    try:
        sla_expires_at = _calculate_sla_expiry(priority)

        result = await conn.fetchval(
            """
            INSERT INTO tickets (
                customer_id, conversation_id, ticket_id, status, priority,
                sla_level, sla_expires_at, issue_type, subject, description,
                channel, created_at, updated_at
            ) VALUES (
                $1::uuid, $2::uuid, $3::TEXT, 'open', $4::TEXT,
                $5::TEXT, $6, $7::TEXT, $8::TEXT, $9::TEXT,
                $10::TEXT, NOW(), NOW()
            )
            RETURNING id::text
            """,
            customer_id,
            conversation_id,
            ticket_id,
            priority,
            priority,
            sla_expires_at,
            issue_type,
            subject,
            description,
            channel
        )

        logger.info(f"✓ Ticket inserted: {ticket_id} for customer {customer_id}")
        return result

    except Exception as e:
        logger.error(f"✗ Error saving ticket {ticket_id}: {e}", exc_info=True)
        raise

    finally:
        await pool.release(conn)


def _calculate_sla_expiry(priority: str):
    """Calculate SLA expiry time based on priority"""
    from datetime import datetime, timedelta

    sla_hours = {
        "critical": 0.25,  # 15 minutes
        "high": 1,
        "medium": 4,
        "low": 24
    }

    hours = sla_hours.get(priority, 24)
    return datetime.utcnow() + timedelta(hours=hours)


async def get_open_tickets(
    pool: asyncpg.Pool,
    limit: int = 50
) -> List[Dict[str, Any]]:
    """
    Get open tickets sorted by priority and SLA.

    Args:
        pool: Connection pool
        limit: Maximum tickets to return

    Returns:
        List of ticket records
    """
    conn = await pool.acquire()
    try:
        # Using the v_open_tickets view from schema
        tickets = await conn.fetch(
            """
            SELECT * FROM v_open_tickets
            ORDER BY sla_status DESC, priority_order DESC
            LIMIT $1
            """,
            limit
        )
        return [dict(t) for t in tickets]

    finally:
        await pool.release(conn)


async def update_ticket_status(
    pool: asyncpg.Pool,
    ticket_id: str,
    new_status: str
) -> bool:
    """
    Update ticket status.

    Args:
        pool: Connection pool
        ticket_id: Ticket ID
        new_status: New status (open, in_progress, resolved, closed)

    Returns:
        True if successful
    """
    conn = await pool.acquire()
    try:
        result = await conn.execute(
            """
            UPDATE tickets
            SET status = $1, updated_at = NOW()
            WHERE ticket_id = $2
            """,
            new_status,
            ticket_id
        )
        return "UPDATE" in result

    finally:
        await pool.release(conn)


# ============================================================================
# ANALYTICS QUERIES
# ============================================================================

async def get_customer_summary(
    pool: asyncpg.Pool,
    customer_id: str
) -> Optional[Dict[str, Any]]:
    """
    Get customer summary using analytics view.

    Args:
        pool: Connection pool
        customer_id: Customer ID

    Returns:
        Customer summary record
    """
    conn = await pool.acquire()
    try:
        # Using the v_customer_summary view
        summary = await conn.fetchrow(
            """
            SELECT * FROM v_customer_summary
            WHERE customer_id = $1::uuid
            """,
            customer_id
        )
        return dict(summary) if summary else None

    finally:
        await pool.release(conn)


async def get_conversation_status(
    pool: asyncpg.Pool,
    customer_id: str
) -> List[Dict[str, Any]]:
    """
    Get open conversations for customer using analytics view.

    Args:
        pool: Connection pool
        customer_id: Customer ID

    Returns:
        List of open conversations
    """
    conn = await pool.acquire()
    try:
        # Using the v_conversation_status view
        conversations = await conn.fetch(
            """
            SELECT * FROM v_conversation_status
            WHERE customer_id = $1::uuid
            """,
            customer_id
        )
        return [dict(c) for c in conversations]

    finally:
        await pool.release(conn)


# ============================================================================
# HELPER FUNCTIONS
# ============================================================================

async def health_check(pool: asyncpg.Pool) -> bool:
    """
    Check database connectivity.

    Args:
        pool: Connection pool

    Returns:
        True if healthy
    """
    conn = await pool.acquire()
    try:
        result = await conn.fetchval("SELECT 1")
        return result == 1

    except Exception as e:
        logger.error(f"Health check failed: {e}")
        return False

    finally:
        await pool.release(conn)
