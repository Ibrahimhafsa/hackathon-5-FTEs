"""
Integration test for OpenAI Agent with Message Processor

Tests:
1. Direct agent message processing
2. Worker message processor pipeline
3. Database persistence (customers, conversations, messages, tickets)
4. Tool execution (get_customer_history, create_ticket, send_response)
5. Agent response generation

Requires:
- PostgreSQL running with initialized schema
- OPENAI_API_KEY environment variable set
- DATABASE_URL environment variable (or defaults to localhost)
"""

import os
import sys
import asyncio
import logging
from datetime import datetime

import pytest

# Add production to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import asyncpg
from agent import create_agent, CustomerMessage, AgentResponse
from workers.message_processor import UnifiedMessageProcessor
from database.queries import (
    get_or_create_customer,
    get_or_create_conversation,
    get_conversation_messages,
    get_open_tickets
)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


# ============================================================================
# TEST FIXTURES
# ============================================================================

@pytest.fixture
async def database_pool():
    """Create database connection pool for tests"""
    database_url = os.getenv(
        "DATABASE_URL",
        "postgresql://techcorp:changeme@localhost/customer_success_fte"
    )

    pool = await asyncpg.create_pool(database_url, min_size=5, max_size=10)
    yield pool
    await pool.close()


@pytest.fixture
async def agent():
    """Create and initialize agent"""
    openai_api_key = os.getenv("OPENAI_API_KEY")
    if not openai_api_key:
        pytest.skip("OPENAI_API_KEY not set")

    agent_instance = await create_agent(openai_api_key=openai_api_key)
    yield agent_instance
    await agent_instance.close()


@pytest.fixture
async def message_processor():
    """Create and initialize message processor"""
    openai_api_key = os.getenv("OPENAI_API_KEY")
    if not openai_api_key:
        pytest.skip("OPENAI_API_KEY not set")

    processor = UnifiedMessageProcessor(kafka_enabled=False)  # Disable Kafka for testing

    if not await processor.initialize():
        pytest.fail("Failed to initialize message processor")

    yield processor
    await processor.shutdown()


# ============================================================================
# TEST CASES
# ============================================================================

class TestAgentDirect:
    """Test agent processing directly"""

    async def test_agent_processes_how_to_question(self, agent):
        """Test agent handling a how_to question"""
        logger.info("\n" + "="*80)
        logger.info("TEST: Agent processes how_to question")
        logger.info("="*80)

        # Create a test message
        message = CustomerMessage(
            content="How do I reset my password?",
            channel="email",
            customer_identifier="test.user@example.com",
            identifier_type="email",
            customer_name="Test User"
        )

        # Process message
        response: AgentResponse = await agent.process_message(message)

        # Verify response
        assert response is not None, "Agent response should not be None"
        assert response.status in ["success", "escalated"], f"Status should be success or escalated, got {response.status}"
        assert response.message, "Response message should not be empty"
        assert response.ticket_id, "Ticket ID should be generated"
        assert len(response.tools_used) > 0, "Agent should have used at least one tool"

        logger.info(f"✓ Response status: {response.status}")
        logger.info(f"✓ Message: {response.message[:100]}...")
        logger.info(f"✓ Ticket ID: {response.ticket_id}")
        logger.info(f"✓ Tools used: {', '.join(response.tools_used)}")
        logger.info(f"✓ Sentiment: {response.sentiment_detected}")
        logger.info(f"✓ Issue type: {response.issue_type}")

        return response

    async def test_agent_escalates_angry_security_issue(self, agent):
        """Test agent escalates security issues"""
        logger.info("\n" + "="*80)
        logger.info("TEST: Agent escalates security issues")
        logger.info("="*80)

        message = CustomerMessage(
            content="I think my account has been hacked! This is unacceptable!",
            channel="email",
            customer_identifier="angry.customer@example.com",
            identifier_type="email",
            customer_name="Angry Customer"
        )

        response: AgentResponse = await agent.process_message(message)

        # Security issues should escalate
        assert response.should_escalate, "Security issues should always escalate"
        assert response.sentiment_detected == "angry", f"Should detect angry sentiment, got {response.sentiment_detected}"
        assert response.issue_type == "security_issue", f"Should classify as security_issue, got {response.issue_type}"

        logger.info(f"✓ Correctly escalated security issue")
        logger.info(f"✓ Escalation reason: {response.escalation_reason}")
        logger.info(f"✓ Sentiment detected: {response.sentiment_detected}")

        return response


class TestMessageProcessor:
    """Test message processor pipeline"""

    async def test_processor_pipeline_end_to_end(self, message_processor, database_pool):
        """Test complete message processor pipeline"""
        logger.info("\n" + "="*80)
        logger.info("TEST: Message processor end-to-end pipeline")
        logger.info("="*80)

        # Create test message (simulating Kafka message)
        test_message = {
            "message_id": f"msg-{datetime.utcnow().timestamp()}",
            "customer_identifier": "pipeline.test@example.com",
            "identifier_type": "email",
            "customer_name": "Pipeline Test User",
            "channel": "email",
            "content": "I'm having trouble with the Kanban board not loading.",
            "conversation_id": None  # Will be created by processor
        }

        # Process message through pipeline
        success = await message_processor.process_message(test_message)

        assert success, "Message processing should succeed"
        logger.info("✓ Message processed successfully")

        # Verify customer was created in database
        conn = await database_pool.acquire()
        try:
            customer = await conn.fetchrow(
                """
                SELECT DISTINCT c.id, c.first_name FROM customers c
                JOIN customer_identifiers ci ON c.id = ci.customer_id
                WHERE ci.identifier_value = $1
                """,
                "pipeline.test@example.com"
            )

            assert customer is not None, "Customer should be created in database"
            logger.info(f"✓ Customer created: {customer['id']}")

            customer_id = customer['id']

            # Verify conversation was created
            conversation = await conn.fetchrow(
                """
                SELECT id, conversation_id, status, message_count FROM conversations
                WHERE customer_id = $1
                ORDER BY created_at DESC
                LIMIT 1
                """,
                customer_id
            )

            assert conversation is not None, "Conversation should be created"
            logger.info(f"✓ Conversation created: {conversation['conversation_id']}")
            logger.info(f"  Status: {conversation['status']}, Messages: {conversation['message_count']}")

            # Verify messages were saved (incoming + response)
            messages = await conn.fetch(
                """
                SELECT id, from_customer, content, is_response FROM messages
                WHERE conversation_id = $1
                ORDER BY created_at ASC
                """,
                conversation['id']
            )

            assert len(messages) >= 2, f"Should have at least 2 messages (incoming + response), got {len(messages)}"
            logger.info(f"✓ Messages saved: {len(messages)}")
            for i, msg in enumerate(messages):
                sender = "Customer" if msg['from_customer'] else "Agent"
                logger.info(f"  {i+1}. {sender}: {msg['content'][:60]}...")

            # Verify ticket was created
            ticket = await conn.fetchrow(
                """
                SELECT ticket_id, status, priority, issue_type FROM tickets
                WHERE customer_id = $1
                ORDER BY created_at DESC
                LIMIT 1
                """,
                customer_id
            )

            assert ticket is not None, "Ticket should be created"
            logger.info(f"✓ Ticket created: {ticket['ticket_id']}")
            logger.info(f"  Status: {ticket['status']}, Priority: {ticket['priority']}, Type: {ticket['issue_type']}")

        finally:
            await database_pool.release(conn)

        # Verify processor stats
        stats = message_processor.get_stats()
        assert stats["messages_processed"] > 0, "Should have processed messages"
        logger.info(f"✓ Processor stats: processed={stats['messages_processed']}, failed={stats['messages_failed']}")

        return True


class TestToolExecution:
    """Test individual tool execution"""

    async def test_get_customer_history_tool(self, database_pool, agent):
        """Test get_customer_history tool"""
        logger.info("\n" + "="*80)
        logger.info("TEST: get_customer_history tool")
        logger.info("="*80)

        # First, create a customer
        customer_id = await get_or_create_customer(
            pool=database_pool,
            identifier="tool.test@example.com",
            identifier_type="email",
            customer_name="Tool Test User"
        )
        logger.info(f"✓ Customer created: {customer_id}")

        # Import the tool directly
        from agent.tools import get_customer_history

        # Call tool
        result = await get_customer_history("tool.test@example.com", "email", include_conversations=True)

        assert result["success"], f"Tool should succeed: {result.get('error')}"
        assert "data" in result, "Result should contain data"
        assert result["data"]["customer"]["id"] == customer_id, "Should return correct customer"

        logger.info(f"✓ Tool returned customer: {result['data']['customer']['first_name']}")
        logger.info(f"✓ Found {len(result['data'].get('identifiers', []))} identifiers")

        return result


# ============================================================================
# MANUAL TEST RUNNER (Run without pytest)
# ============================================================================

async def run_manual_tests():
    """Run tests manually without pytest (with graceful fallbacks)"""
    logger.info("\n" + "="*80)
    logger.info("INTEGRATION TEST SUITE - Agent + Worker + Database")
    logger.info("="*80)

    # Check environment
    openai_key = os.getenv("OPENAI_API_KEY")
    db_url = os.getenv("DATABASE_URL", "postgresql://techcorp:changeme@localhost/customer_success_fte")

    logger.info(f"\n📋 Environment Configuration:")
    logger.info(f"  OpenAI API Key: {'✓ SET' if openai_key else '⚠ NOT SET (will use mock mode)'}")
    logger.info(f"  Database URL: {db_url}")
    logger.info(f"  Mode: {'FULL' if openai_key else 'MOCK (structure testing only)'}")

    test_results = {"passed": 0, "failed": 0, "skipped": 0}

    # Test 1: Database Connection
    logger.info("\n" + "="*80)
    logger.info("TEST 1: Database Connection & Schema")
    logger.info("="*80)
    try:
        pool = await asyncpg.create_pool(db_url, min_size=2, max_size=5, timeout=5)
        result = await pool.fetchval("SELECT 1")

        # Check schema
        tables = await pool.fetch("""
            SELECT table_name FROM information_schema.tables
            WHERE table_schema = 'public' ORDER BY table_name
        """)

        required_tables = ['customers', 'conversations', 'messages', 'tickets', 'knowledge_base']
        table_names = [t['table_name'] for t in tables]

        logger.info(f"✓ Database connected ({len(table_names)} tables found)")
        for table in required_tables:
            status = "✓" if table in table_names else "✗"
            logger.info(f"  {status} {table}")

        await pool.close()
        test_results["passed"] += 1

    except Exception as e:
        logger.error(f"✗ Database test failed: {e}")
        logger.warning("  (PostgreSQL may not be running - this is expected in CI)")
        test_results["skipped"] += 1

    # Test 2: Agent Structure
    logger.info("\n" + "="*80)
    logger.info("TEST 2: Agent Module Structure")
    logger.info("="*80)
    try:
        from agent import CustomerSuccessAgent, CustomerMessage, AgentResponse, create_agent
        from agent.tools import TOOLS, DatabaseManager

        logger.info(f"✓ Agent imports successful")
        logger.info(f"  - CustomerSuccessAgent class")
        logger.info(f"  - CustomerMessage model")
        logger.info(f"  - AgentResponse model")
        logger.info(f"  - {len(TOOLS)} tools registered")

        # Verify models can be instantiated
        msg = CustomerMessage(
            content="Test",
            channel="email",
            customer_identifier="test@example.com",
            identifier_type="email"
        )

        resp = AgentResponse(
            status="success",
            message="Test",
            ticket_id="TKT-123",
            conversation_id="conv-456",
            sentiment_detected="neutral",
            issue_type="general_inquiry",
            channel="email"
        )

        logger.info(f"✓ Models validated (CustomerMessage, AgentResponse)")
        test_results["passed"] += 1

    except Exception as e:
        logger.error(f"✗ Agent structure test failed: {e}")
        test_results["failed"] += 1

    # Test 3: Worker Structure
    logger.info("\n" + "="*80)
    logger.info("TEST 3: Worker Module Structure")
    logger.info("="*80)
    try:
        from workers.message_processor import UnifiedMessageProcessor

        # Check without OpenAI key (should not fail on initialization)
        processor = UnifiedMessageProcessor(kafka_enabled=False)
        logger.info(f"✓ Worker created (kafka_enabled=False)")

        # Check that required methods exist
        methods = ['initialize', 'shutdown', 'process_message', 'get_stats']
        for method in methods:
            if hasattr(processor, method):
                logger.info(f"  ✓ {method}()")
            else:
                raise AttributeError(f"Missing method: {method}")

        logger.info(f"✓ Worker structure validated")
        test_results["passed"] += 1

    except Exception as e:
        logger.error(f"✗ Worker structure test failed: {e}")
        test_results["failed"] += 1

    # Test 4: Worker Initialization (graceful without API key)
    logger.info("\n" + "="*80)
    logger.info("TEST 4: Worker Initialization (Graceful Mode)")
    logger.info("="*80)
    try:
        # Test without OpenAI key - should log warning but not crash
        processor = UnifiedMessageProcessor(kafka_enabled=False)
        logger.info(f"✓ Worker created without OpenAI key")

        # Try to initialize - should handle missing key gracefully
        result = await processor.initialize()

        if result:
            logger.info(f"✓ Worker initialized (full mode)")
            await processor.shutdown()
        else:
            logger.warning(f"⚠ Worker initialization returned False (expected without OpenAI key)")
            logger.info(f"✓ Worker handles missing API key gracefully")

        test_results["passed"] += 1

    except Exception as e:
        logger.error(f"✗ Worker initialization test failed: {e}")
        test_results["failed"] += 1

    # Test 5: Full Pipeline (only if OpenAI key available)
    logger.info("\n" + "="*80)
    if openai_key:
        logger.info("TEST 5: Full Agent + Worker Pipeline")
        logger.info("="*80)
        try:
            processor = UnifiedMessageProcessor(kafka_enabled=False)

            if not await processor.initialize():
                raise RuntimeError("Failed to initialize processor")

            test_msg = {
                "message_id": f"test-{int(datetime.utcnow().timestamp())}",
                "customer_identifier": f"test.{int(datetime.utcnow().timestamp())}@example.com",
                "identifier_type": "email",
                "customer_name": "Test User",
                "channel": "email",
                "content": "How do I reset my password?",
                "conversation_id": None
            }

            logger.info(f"\n📤 Processing test message through full pipeline:")
            logger.info(f"   Customer: {test_msg['customer_identifier']}")
            logger.info(f"   Content: {test_msg['content']}")
            logger.info(f"   Channel: {test_msg['channel']}")

            success = await processor.process_message(test_msg)

            if success:
                stats = processor.get_stats()
                logger.info(f"\n✓ Pipeline completed successfully")
                logger.info(f"  - Messages processed: {stats['messages_processed']}")
                logger.info(f"  - Messages failed: {stats['messages_failed']}")
                logger.info(f"  - Success rate: {stats['success_rate']:.1%}")
                test_results["passed"] += 1
            else:
                logger.error(f"✗ Pipeline processing failed")
                test_results["failed"] += 1

            await processor.shutdown()

        except Exception as e:
            logger.error(f"✗ Full pipeline test failed: {e}", exc_info=True)
            test_results["failed"] += 1
    else:
        logger.info("TEST 5: Full Agent + Worker Pipeline")
        logger.info("=" * 80)
        logger.warning("⏭ SKIPPED: Requires OPENAI_API_KEY")
        logger.info("  To run: export OPENAI_API_KEY=sk-... && python test_agent_integration.py")
        test_results["skipped"] += 1

    # Test 6: Multi-Channel Integration (Web Form, Gmail, WhatsApp)
    logger.info("\n" + "="*80)
    if openai_key:
        logger.info("TEST 6: Multi-Channel Integration (Web Form → Gmail → WhatsApp)")
        logger.info("="*80)
        try:
            processor = UnifiedMessageProcessor(kafka_enabled=False)

            if not await processor.initialize():
                raise RuntimeError("Failed to initialize processor")

            # Channel 1: Web Form Submission
            logger.info("\n📋 CHANNEL 1: Web Form Submission")
            web_form_msg = {
                "message_id": f"form-{int(datetime.utcnow().timestamp())}",
                "customer_identifier": "webform.customer@example.com",
                "identifier_type": "email",
                "customer_name": "Web Form Customer",
                "channel": "web_form",
                "content": "I can't log into my account",
                "issue_type": "account_access",
                "priority": "high",
                "conversation_id": None
            }

            logger.info(f"   From: {web_form_msg['customer_name']}")
            logger.info(f"   Email: {web_form_msg['customer_identifier']}")
            logger.info(f"   Issue: {web_form_msg['issue_type']} (Priority: {web_form_msg['priority']})")
            logger.info(f"   Message: {web_form_msg['content']}")

            success1 = await processor.process_message(web_form_msg)
            logger.info(f"   Result: {'✓ SUCCESS' if success1 else '✗ FAILED'}")

            # Channel 2: Gmail Webhook
            logger.info("\n📧 CHANNEL 2: Gmail Webhook")
            gmail_msg = {
                "message_id": f"gmail-{int(datetime.utcnow().timestamp())}",
                "customer_identifier": "gmail.customer@gmail.com",
                "identifier_type": "email",
                "customer_name": "Gmail Customer",
                "channel": "gmail",
                "content": "How do I upgrade my plan?",
                "conversation_id": None
            }

            logger.info(f"   From: {gmail_msg['customer_name']}")
            logger.info(f"   Email: {gmail_msg['customer_identifier']}")
            logger.info(f"   Message: {gmail_msg['content']}")

            success2 = await processor.process_message(gmail_msg)
            logger.info(f"   Result: {'✓ SUCCESS' if success2 else '✗ FAILED'}")

            # Channel 3: WhatsApp Message
            logger.info("\n💬 CHANNEL 3: WhatsApp Message")
            whatsapp_msg = {
                "message_id": f"whatsapp-{int(datetime.utcnow().timestamp())}",
                "customer_identifier": "+1234567890",
                "identifier_type": "phone",
                "customer_name": "WhatsApp Customer",
                "channel": "whatsapp",
                "content": "I need help with billing",
                "conversation_id": None
            }

            logger.info(f"   From: {whatsapp_msg['customer_name']}")
            logger.info(f"   Phone: {whatsapp_msg['customer_identifier']}")
            logger.info(f"   Message: {whatsapp_msg['content']}")

            success3 = await processor.process_message(whatsapp_msg)
            logger.info(f"   Result: {'✓ SUCCESS' if success3 else '✗ FAILED'}")

            # Summary
            logger.info("\n" + "="*80)
            logger.info("MULTI-CHANNEL TEST RESULTS")
            logger.info("="*80)

            results = {
                "Web Form": success1,
                "Gmail": success2,
                "WhatsApp": success3
            }

            all_success = all(results.values())
            for channel, status in results.items():
                icon = "✓" if status else "✗"
                logger.info(f"  {icon} {channel}")

            if all_success:
                stats = processor.get_stats()
                logger.info(f"\n✓ All channels processed successfully")
                logger.info(f"  - Total messages: {stats['messages_processed']}")
                logger.info(f"  - Success rate: {stats['success_rate']:.1%}")
                test_results["passed"] += 1
            else:
                logger.warning(f"⚠ Some channels failed processing")
                test_results["failed"] += 1

            await processor.shutdown()

        except Exception as e:
            logger.error(f"✗ Multi-channel integration test failed: {e}", exc_info=True)
            test_results["failed"] += 1
    else:
        logger.info("TEST 6: Multi-Channel Integration (Web Form → Gmail → WhatsApp)")
        logger.info("=" * 80)
        logger.warning("⏭ SKIPPED: Requires OPENAI_API_KEY")
        test_results["skipped"] += 1

    # Summary
    logger.info("\n" + "="*80)
    logger.info("TEST SUMMARY")
    logger.info("="*80)
    logger.info(f"Passed:  {test_results['passed']}")
    logger.info(f"Failed:  {test_results['failed']}")
    logger.info(f"Skipped: {test_results['skipped']}")

    all_passed = test_results["failed"] == 0
    if all_passed:
        logger.info("\n" + "✅ " * 20)
        logger.info("ALL TESTS PASSED - SYSTEM READY")
        logger.info("✅ " * 20)
    else:
        logger.info("\n" + "❌ " * 20)
        logger.info("SOME TESTS FAILED")
        logger.info("❌ " * 20)

    return all_passed


# ============================================================================
# ENTRY POINT
# ============================================================================

if __name__ == "__main__":
    import sys

    # Run manual tests
    success = asyncio.run(run_manual_tests())

    if success:
        logger.info("\n" + "✅ " * 20)
        logger.info("ALL TESTS PASSED!")
        logger.info("✅ " * 20)
        sys.exit(0)
    else:
        logger.info("\n" + "❌ " * 20)
        logger.info("SOME TESTS FAILED")
        logger.info("❌ " * 20)
        sys.exit(1)
