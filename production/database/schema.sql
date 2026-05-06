-- ============================================================================
-- TechCorp Customer Success FTE - PostgreSQL Production Schema
-- ============================================================================
--
-- Purpose: Complete database schema for multi-channel customer success
--          automation system supporting email, WhatsApp, and web forms.
--
-- Tables:
--   1. customers - Core customer profiles
--   2. customer_identifiers - Email, phone, and other contact methods
--   3. conversations - Conversation threads across channels
--   4. messages - Individual messages in conversations
--   5. tickets - Support tickets with routing and escalation
--   6. knowledge_base - Product documentation and FAQ
--   7. channel_configs - Channel-specific configuration
--   8. agent_metrics - Agent performance metrics
--
-- Features:
--   - UUID primary keys for distributed systems
--   - JSONB for flexible metadata storage
--   - Proper indexing for query performance
--   - Foreign key constraints for referential integrity
--   - Audit timestamps on all tables
--
-- Created: 2026-04-16
-- Version: 1.0
-- ============================================================================

-- Enable required extensions
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
-- pgvector extension disabled (not installed in PostgreSQL container)
-- CREATE EXTENSION IF NOT EXISTS "pgvector";

-- ============================================================================
-- TABLE: customers
-- ============================================================================
--
-- Core customer profile information. Unified across all channels.
-- Each customer can have multiple email addresses and phone numbers
-- via the customer_identifiers table.
--
CREATE TABLE customers (
  -- Primary Key
  id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),

  -- Customer Identification
  customer_id VARCHAR(50) UNIQUE NOT NULL,

  -- Profile Information
  first_name VARCHAR(255),
  last_name VARCHAR(255),
  company_name VARCHAR(255),
  company_domain VARCHAR(255),

  -- Segmentation & Classification
  segment VARCHAR(50) NOT NULL CHECK (segment IN ('Startup', 'SMB', 'Enterprise')),
  is_vip BOOLEAN DEFAULT false,

  -- Status
  status VARCHAR(50) DEFAULT 'active' CHECK (status IN ('active', 'inactive', 'churned', 'prospective')),

  -- Preferences
  preferred_channel VARCHAR(50) CHECK (preferred_channel IN ('email', 'whatsapp', 'web_form', NULL)),
  language VARCHAR(10) DEFAULT 'en',
  timezone VARCHAR(50) DEFAULT 'UTC',

  -- Engagement Tracking
  total_conversations INT DEFAULT 0,
  total_messages INT DEFAULT 0,
  last_contact_at TIMESTAMP WITH TIME ZONE,

  -- Timestamps
  created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,

  -- Metadata (for future extensibility)
  metadata JSONB DEFAULT '{}'::jsonb,

  -- Soft Delete
  deleted_at TIMESTAMP WITH TIME ZONE
);

-- Indexes on customers table
CREATE INDEX idx_customers_customer_id ON customers(customer_id);
CREATE INDEX idx_customers_segment ON customers(segment);
CREATE INDEX idx_customers_is_vip ON customers(is_vip);
CREATE INDEX idx_customers_status ON customers(status);
CREATE INDEX idx_customers_last_contact_at ON customers(last_contact_at DESC);
CREATE INDEX idx_customers_created_at ON customers(created_at DESC);
CREATE INDEX idx_customers_deleted_at ON customers(deleted_at) WHERE deleted_at IS NULL;

-- Comment
COMMENT ON TABLE customers IS 'Core customer profiles unified across all communication channels';
COMMENT ON COLUMN customers.customer_id IS 'Unique internal customer identifier (format: cust_XXXX)';
COMMENT ON COLUMN customers.segment IS 'Customer business segment: Startup, SMB, or Enterprise';
COMMENT ON COLUMN customers.is_vip IS 'VIP status affects SLA and escalation rules';
COMMENT ON COLUMN customers.preferred_channel IS 'Customers preferred communication channel (email, whatsapp, or web)';
COMMENT ON COLUMN customers.metadata IS 'Flexible JSON field for custom attributes and integrations';

-- ============================================================================
-- TABLE: customer_identifiers
-- ============================================================================
--
-- Multiple email addresses and phone numbers per customer.
-- Allows unified customer tracking across different contact methods.
--
CREATE TABLE customer_identifiers (
  -- Primary Key
  id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),

  -- Foreign Key
  customer_id UUID NOT NULL REFERENCES customers(id) ON DELETE CASCADE,

  -- Identifier Type & Value
  identifier_type VARCHAR(50) NOT NULL CHECK (identifier_type IN ('email', 'phone', 'username')),
  identifier_value VARCHAR(255) NOT NULL,

  -- Status
  is_primary BOOLEAN DEFAULT false,
  is_verified BOOLEAN DEFAULT false,
  verified_at TIMESTAMP WITH TIME ZONE,

  -- Uniqueness constraint per type
  UNIQUE (identifier_type, identifier_value),

  -- Timestamps
  created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- Indexes on customer_identifiers table
CREATE INDEX idx_customer_identifiers_customer_id ON customer_identifiers(customer_id);
CREATE INDEX idx_customer_identifiers_type_value ON customer_identifiers(identifier_type, identifier_value);
CREATE INDEX idx_customer_identifiers_email ON customer_identifiers(identifier_value) WHERE identifier_type = 'email';
CREATE INDEX idx_customer_identifiers_phone ON customer_identifiers(identifier_value) WHERE identifier_type = 'phone';

-- Comment
COMMENT ON TABLE customer_identifiers IS 'Multiple email addresses and phone numbers per customer for cross-channel tracking';
COMMENT ON COLUMN customer_identifiers.identifier_type IS 'Type of identifier: email, phone, or username';
COMMENT ON COLUMN customer_identifiers.is_primary IS 'Primary contact method for this customer';
COMMENT ON COLUMN customer_identifiers.is_verified IS 'Whether this contact method has been verified';

-- ============================================================================
-- TABLE: conversations
-- ============================================================================
--
-- Conversation threads representing a single issue or topic.
-- Can span multiple channels and messages.
-- Linked to a customer and contains multiple messages.
--
CREATE TABLE conversations (
  -- Primary Key
  id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),

  -- Foreign Key
  customer_id UUID NOT NULL REFERENCES customers(id) ON DELETE CASCADE,

  -- Conversation Identification
  conversation_id VARCHAR(50) UNIQUE NOT NULL,

  -- Status Tracking
  status VARCHAR(50) NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'in_progress', 'resolved', 'escalated')),

  -- Channel Information
  primary_channel VARCHAR(50) NOT NULL CHECK (primary_channel IN ('email', 'whatsapp', 'web_form')),
  channels_used TEXT[] DEFAULT ARRAY[]::TEXT[],

  -- Classification
  issue_type VARCHAR(100),
  topics TEXT[] DEFAULT ARRAY[]::TEXT[],

  -- Sentiment Tracking
  sentiment_history VARCHAR(50)[] DEFAULT ARRAY[]::VARCHAR(50)[],
  current_sentiment VARCHAR(50),

  -- Escalation Tracking
  is_escalated BOOLEAN DEFAULT false,
  escalation_level VARCHAR(50) CHECK (escalation_level IN ('low', 'medium', 'high', 'critical', NULL)),
  escalated_at TIMESTAMP WITH TIME ZONE,
  escalated_to UUID,
  escalation_reason TEXT,

  -- Message Counts
  message_count INT DEFAULT 0,
  customer_message_count INT DEFAULT 0,
  agent_message_count INT DEFAULT 0,

  -- Timestamps
  created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
  resolved_at TIMESTAMP WITH TIME ZONE,

  -- Metadata
  metadata JSONB DEFAULT '{}'::jsonb
);

-- Indexes on conversations table
CREATE INDEX idx_conversations_customer_id ON conversations(customer_id);
CREATE INDEX idx_conversations_conversation_id ON conversations(conversation_id);
CREATE INDEX idx_conversations_status ON conversations(status);
CREATE INDEX idx_conversations_is_escalated ON conversations(is_escalated);
CREATE INDEX idx_conversations_escalation_level ON conversations(escalation_level) WHERE is_escalated = true;
CREATE INDEX idx_conversations_created_at ON conversations(created_at DESC);
CREATE INDEX idx_conversations_updated_at ON conversations(updated_at DESC);

-- Comment
COMMENT ON TABLE conversations IS 'Conversation threads linking customer to one or more messages across channels';
COMMENT ON COLUMN conversations.conversation_id IS 'Unique conversation identifier (format: conv_XXXX)';
COMMENT ON COLUMN conversations.status IS 'Conversation status: open, in_progress, resolved, or escalated';
COMMENT ON COLUMN conversations.channels_used IS 'Array of all channels used in this conversation (email, whatsapp, web_form)';
COMMENT ON COLUMN conversations.escalation_level IS 'SLA level if escalated: low (24h), medium (4h), high (1h), critical (15min)';
COMMENT ON COLUMN conversations.sentiment_history IS 'Historical sentiment progression for trending analysis';

-- ============================================================================
-- TABLE: messages
-- ============================================================================
--
-- Individual messages within conversations.
-- Stores content, metadata, and classification.
-- Used for conversation history and analytics.
--
CREATE TABLE messages (
  -- Primary Key
  id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),

  -- Foreign Keys
  conversation_id UUID NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
  customer_id UUID NOT NULL REFERENCES customers(id) ON DELETE CASCADE,

  -- Message Identification
  message_id VARCHAR(50) UNIQUE NOT NULL,

  -- Message Content & Type
  content TEXT NOT NULL,
  content_length INT,
  message_type VARCHAR(50) DEFAULT 'text' CHECK (message_type IN ('text', 'file', 'image', 'audio')),

  -- Channel Information
  channel VARCHAR(50) NOT NULL CHECK (channel IN ('email', 'whatsapp', 'web_form')),
  external_message_id VARCHAR(255),

  -- Direction
  from_customer BOOLEAN NOT NULL,

  -- Classification (AI-generated)
  sentiment VARCHAR(50) CHECK (sentiment IN ('angry', 'frustrated', 'happy', 'confused', 'neutral')),
  sentiment_confidence FLOAT CHECK (sentiment_confidence >= 0 AND sentiment_confidence <= 1),

  issue_type VARCHAR(100),
  issue_confidence FLOAT CHECK (issue_confidence >= 0 AND issue_confidence <= 1),

  keywords TEXT[] DEFAULT ARRAY[]::TEXT[],

  -- Response Information
  is_response BOOLEAN DEFAULT false,
  requires_response BOOLEAN DEFAULT false,
  response_sent BOOLEAN DEFAULT false,
  response_sent_at TIMESTAMP WITH TIME ZONE,

  -- Timestamps
  created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
  received_at TIMESTAMP WITH TIME ZONE,
  processed_at TIMESTAMP WITH TIME ZONE,

  -- Metadata
  metadata JSONB DEFAULT '{}'::jsonb
);

-- Indexes on messages table
CREATE INDEX idx_messages_conversation_id ON messages(conversation_id);
CREATE INDEX idx_messages_customer_id ON messages(customer_id);
CREATE INDEX idx_messages_message_id ON messages(message_id);
CREATE INDEX idx_messages_channel ON messages(channel);
CREATE INDEX idx_messages_from_customer ON messages(from_customer);
CREATE INDEX idx_messages_sentiment ON messages(sentiment);
CREATE INDEX idx_messages_created_at ON messages(created_at DESC);
CREATE INDEX idx_messages_issue_type ON messages(issue_type) WHERE issue_type IS NOT NULL;

-- Comment
COMMENT ON TABLE messages IS 'Individual messages within conversations with AI classification and metadata';
COMMENT ON COLUMN messages.content IS 'Full message text (may be long for email threads)';
COMMENT ON COLUMN messages.sentiment IS 'AI-detected sentiment: angry (escalate), frustrated (monitor), happy (engage), confused (help), neutral';
COMMENT ON COLUMN messages.issue_type IS 'AI-classified issue: bug_report, how_to_question, feature_request, billing_issue, security_issue, positive_feedback, general_inquiry';
COMMENT ON COLUMN messages.external_message_id IS 'Message ID from external channel (email Message-ID, WhatsApp message ID, etc.)';

-- ============================================================================
-- TABLE: tickets
-- ============================================================================
--
-- Support tickets with routing, SLA, and resolution tracking.
-- Created from conversations and used for escalation management.
--
CREATE TABLE tickets (
  -- Primary Key
  id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),

  -- Foreign Keys
  customer_id UUID NOT NULL REFERENCES customers(id) ON DELETE CASCADE,
  conversation_id UUID REFERENCES conversations(id) ON DELETE SET NULL,

  -- Ticket Identification
  ticket_id VARCHAR(50) UNIQUE NOT NULL,

  -- Status
  status VARCHAR(50) NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'in_progress', 'on_hold', 'resolved', 'closed')),

  -- Priority & SLA
  priority VARCHAR(50) NOT NULL DEFAULT 'medium' CHECK (priority IN ('low', 'medium', 'high', 'critical')),
  sla_level VARCHAR(50) CHECK (sla_level IN ('low', 'medium', 'high', 'critical')),
  sla_expires_at TIMESTAMP WITH TIME ZONE,
  sla_exceeded BOOLEAN DEFAULT false,

  -- Issue Classification
  issue_type VARCHAR(100),
  subject VARCHAR(500),
  description TEXT,

  -- Channel
  channel VARCHAR(50) CHECK (channel IN ('email', 'whatsapp', 'web_form')),

  -- Assignment
  assigned_to UUID,
  assigned_at TIMESTAMP WITH TIME ZONE,

  -- Escalation
  is_escalated BOOLEAN DEFAULT false,
  escalation_reason TEXT,
  escalated_at TIMESTAMP WITH TIME ZONE,

  -- Resolution
  resolution_summary TEXT,
  resolution_time_minutes INT,

  -- Timestamps
  created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
  resolved_at TIMESTAMP WITH TIME ZONE,

  -- Metadata
  metadata JSONB DEFAULT '{}'::jsonb
);

-- Indexes on tickets table
CREATE INDEX idx_tickets_customer_id ON tickets(customer_id);
CREATE INDEX idx_tickets_ticket_id ON tickets(ticket_id);
CREATE INDEX idx_tickets_status ON tickets(status);
CREATE INDEX idx_tickets_priority ON tickets(priority);
CREATE INDEX idx_tickets_sla_level ON tickets(sla_level);
CREATE INDEX idx_tickets_sla_expires_at ON tickets(sla_expires_at) WHERE status != 'closed';
CREATE INDEX idx_tickets_assigned_to ON tickets(assigned_to);
CREATE INDEX idx_tickets_is_escalated ON tickets(is_escalated);
CREATE INDEX idx_tickets_created_at ON tickets(created_at DESC);

-- Comment
COMMENT ON TABLE tickets IS 'Support tickets created from conversations with SLA tracking and escalation management';
COMMENT ON COLUMN tickets.ticket_id IS 'Unique ticket identifier (format: TICKET_XXXXX)';
COMMENT ON COLUMN tickets.sla_level IS 'SLA response time: critical (15min), high (1h), medium (4h), low (24h)';
COMMENT ON COLUMN tickets.sla_expires_at IS 'Timestamp when SLA response time expires';
COMMENT ON COLUMN tickets.assigned_to IS 'UUID of assigned agent (references users table, to be created)';

-- ============================================================================
-- TABLE: knowledge_base
-- ============================================================================
--
-- Product documentation, FAQs, and knowledge articles.
-- Searchable via full-text search and vector embeddings.
-- Used for context enrichment in responses.
--
CREATE TABLE knowledge_base (
  -- Primary Key
  id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),

  -- Article Information
  article_id VARCHAR(50) UNIQUE NOT NULL,
  title VARCHAR(500) NOT NULL,
  slug VARCHAR(255) UNIQUE NOT NULL,
  content TEXT NOT NULL,
  summary TEXT,

  -- Classification
  category VARCHAR(100),
  tags TEXT[] DEFAULT ARRAY[]::TEXT[],
  type VARCHAR(50) DEFAULT 'faq' CHECK (type IN ('faq', 'how_to', 'limitation', 'troubleshooting', 'feature_guide')),

  -- Vector Embedding (for semantic search) - DISABLED (pgvector not available)
  -- content_embedding vector(1536),

  -- Metadata
  keywords TEXT[] DEFAULT ARRAY[]::TEXT[],
  related_articles UUID[] DEFAULT ARRAY[]::UUID[],

  -- Status & Publishing
  is_published BOOLEAN DEFAULT true,
  is_featured BOOLEAN DEFAULT false,

  -- Analytics
  view_count INT DEFAULT 0,
  helpful_count INT DEFAULT 0,
  unhelpful_count INT DEFAULT 0,

  -- Timestamps
  created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
  published_at TIMESTAMP WITH TIME ZONE,

  -- Metadata
  metadata JSONB DEFAULT '{}'::jsonb
);

-- Indexes on knowledge_base table
CREATE INDEX idx_knowledge_base_article_id ON knowledge_base(article_id);
CREATE INDEX idx_knowledge_base_slug ON knowledge_base(slug);
CREATE INDEX idx_knowledge_base_category ON knowledge_base(category);
CREATE INDEX idx_knowledge_base_type ON knowledge_base(type);
CREATE INDEX idx_knowledge_base_tags ON knowledge_base USING GIN(tags);
CREATE INDEX idx_knowledge_base_is_published ON knowledge_base(is_published);
CREATE INDEX idx_knowledge_base_created_at ON knowledge_base(created_at DESC);

-- Vector similarity search index (pgvector) - DISABLED (pgvector not available)
-- CREATE INDEX idx_knowledge_base_embedding ON knowledge_base USING ivfflat (content_embedding vector_cosine_ops) WITH (lists = 100);

-- Comment
COMMENT ON TABLE knowledge_base IS 'Product documentation, FAQs, and knowledge articles for context enrichment (pgvector removed)';
COMMENT ON COLUMN knowledge_base.article_id IS 'Unique article identifier (format: kb_XXXXX)';
-- COMMENT ON COLUMN knowledge_base.content_embedding IS 'Vector embedding of article content for semantic search using Claude API embeddings';
COMMENT ON COLUMN knowledge_base.type IS 'Article type: faq (frequently asked), how_to (step-by-step), limitation (known issues), troubleshooting (problem solving), feature_guide (product features)';

-- ============================================================================
-- TABLE: channel_configs
-- ============================================================================
--
-- Channel-specific configuration for email, WhatsApp, and web forms.
-- Stores API keys, webhooks, and channel-specific settings.
--
CREATE TABLE channel_configs (
  -- Primary Key
  id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),

  -- Channel Type
  channel VARCHAR(50) NOT NULL UNIQUE CHECK (channel IN ('email', 'whatsapp', 'web_form')),

  -- Channel Provider
  provider VARCHAR(100),
  provider_account_id VARCHAR(255),

  -- API Configuration
  api_key VARCHAR(500),
  api_secret VARCHAR(500),
  api_endpoint VARCHAR(500),

  -- Webhook Configuration
  webhook_url VARCHAR(500),
  webhook_secret VARCHAR(500),
  webhook_verified BOOLEAN DEFAULT false,

  -- Channel-Specific Settings
  settings JSONB DEFAULT '{}'::jsonb,

  -- Formatting Rules
  max_message_length INT,
  supports_formatting BOOLEAN DEFAULT false,
  supports_media BOOLEAN DEFAULT false,
  supports_rich_text BOOLEAN DEFAULT false,

  -- Status
  is_enabled BOOLEAN DEFAULT true,
  is_verified BOOLEAN DEFAULT false,

  -- Rate Limiting
  rate_limit_per_minute INT,
  rate_limit_per_day INT,

  -- Timestamps
  created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
  verified_at TIMESTAMP WITH TIME ZONE,

  -- Metadata
  metadata JSONB DEFAULT '{}'::jsonb
);

-- Indexes on channel_configs table
CREATE INDEX idx_channel_configs_channel ON channel_configs(channel);
CREATE INDEX idx_channel_configs_is_enabled ON channel_configs(is_enabled);

-- Comment
COMMENT ON TABLE channel_configs IS 'Channel-specific configuration for email, WhatsApp, and web form integrations';
COMMENT ON COLUMN channel_configs.provider IS 'Email: sendgrid/aws_ses, WhatsApp: twilio, Web: internal';
COMMENT ON COLUMN channel_configs.webhook_url IS 'URL where channel will POST incoming messages';
COMMENT ON COLUMN channel_configs.settings IS 'Channel-specific JSON config (email templates, WhatsApp business account, etc.)';

-- ============================================================================
-- TABLE: agent_metrics
-- ============================================================================
--
-- Agent performance metrics and statistics.
-- Used for reporting, analytics, and performance monitoring.
--
CREATE TABLE agent_metrics (
  -- Primary Key
  id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),

  -- Agent Identification
  agent_id UUID NOT NULL,

  -- Time Period
  metric_date DATE NOT NULL,
  metric_hour INT CHECK (metric_hour >= 0 AND metric_hour < 24),

  -- Message Metrics
  messages_processed INT DEFAULT 0,
  messages_responded INT DEFAULT 0,
  messages_escalated INT DEFAULT 0,

  -- Response Time Metrics
  avg_response_time_seconds INT,
  min_response_time_seconds INT,
  max_response_time_seconds INT,

  -- Escalation Metrics
  escalation_count INT DEFAULT 0,
  escalation_rate FLOAT,

  -- Sentiment Metrics
  avg_customer_sentiment VARCHAR(50),
  positive_sentiment_count INT DEFAULT 0,
  negative_sentiment_count INT DEFAULT 0,

  -- Resolution Metrics
  conversations_resolved INT DEFAULT 0,
  avg_resolution_time_minutes INT,
  satisfaction_score FLOAT CHECK (satisfaction_score >= 0 AND satisfaction_score <= 5),

  -- SLA Metrics
  sla_met_count INT DEFAULT 0,
  sla_missed_count INT DEFAULT 0,
  sla_compliance_rate FLOAT,

  -- Quality Metrics
  quality_score FLOAT CHECK (quality_score >= 0 AND quality_score <= 100),

  -- Timestamps
  created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,

  -- Metadata
  metadata JSONB DEFAULT '{}'::jsonb,

  -- Composite unique constraint
  UNIQUE (agent_id, metric_date, metric_hour)
);

-- Indexes on agent_metrics table
CREATE INDEX idx_agent_metrics_agent_id ON agent_metrics(agent_id);
CREATE INDEX idx_agent_metrics_metric_date ON agent_metrics(metric_date DESC);
CREATE INDEX idx_agent_metrics_period ON agent_metrics(agent_id, metric_date, metric_hour);
CREATE INDEX idx_agent_metrics_sla_compliance ON agent_metrics(sla_compliance_rate) WHERE metric_date >= CURRENT_DATE - INTERVAL '30 days';

-- Comment
COMMENT ON TABLE agent_metrics IS 'Agent performance metrics aggregated by hour for reporting and analytics';
COMMENT ON COLUMN agent_metrics.metric_date IS 'Date of the metric period';
COMMENT ON COLUMN agent_metrics.metric_hour IS 'Hour of the metric period (0-23, or NULL for daily aggregate)';
COMMENT ON COLUMN agent_metrics.escalation_rate IS 'Percentage of messages that were escalated (0-100)';
COMMENT ON COLUMN agent_metrics.sla_compliance_rate IS 'Percentage of conversations meeting SLA (0-100)';

-- ============================================================================
-- CREATE VIEWS FOR COMMON QUERIES
-- ============================================================================

-- Customer Summary View
CREATE VIEW v_customer_summary AS
SELECT
  c.id,
  c.customer_id,
  c.first_name,
  c.last_name,
  c.company_name,
  c.segment,
  c.is_vip,
  c.status,
  c.preferred_channel,
  COUNT(DISTINCT ci.id) as identifier_count,
  COUNT(DISTINCT conv.id) as conversation_count,
  COUNT(DISTINCT msg.id) as message_count,
  MAX(msg.created_at) as last_message_at,
  c.created_at,
  c.updated_at
FROM customers c
LEFT JOIN customer_identifiers ci ON c.id = ci.customer_id
LEFT JOIN conversations conv ON c.id = conv.customer_id
LEFT JOIN messages msg ON c.id = msg.customer_id
WHERE c.deleted_at IS NULL
GROUP BY c.id, c.customer_id, c.first_name, c.last_name, c.company_name, c.segment, c.is_vip, c.status, c.preferred_channel, c.created_at, c.updated_at;

-- Conversation Status View
CREATE VIEW v_conversation_status AS
SELECT
  c.id,
  c.conversation_id,
  c.customer_id,
  cu.customer_id as cust_id,
  cu.company_name,
  c.status,
  c.is_escalated,
  c.escalation_level,
  c.primary_channel,
  c.message_count,
  c.current_sentiment,
  c.created_at,
  c.updated_at,
  EXTRACT(EPOCH FROM (NOW() - c.created_at))/3600 as open_hours
FROM conversations c
JOIN customers cu ON c.customer_id = cu.id
WHERE c.status IN ('open', 'in_progress', 'escalated');

-- Open Tickets View
CREATE VIEW v_open_tickets AS
SELECT
  t.id,
  t.ticket_id,
  t.customer_id,
  cu.customer_id as cust_id,
  cu.company_name,
  cu.is_vip,
  t.priority,
  t.sla_level,
  t.status,
  t.assigned_to,
  t.is_escalated,
  t.created_at,
  EXTRACT(EPOCH FROM (NOW() - t.created_at))/3600 as open_hours,
  EXTRACT(EPOCH FROM (t.sla_expires_at - NOW()))/3600 as sla_hours_remaining,
  CASE
    WHEN t.sla_expires_at < NOW() THEN 'EXCEEDED'
    WHEN t.sla_expires_at < NOW() + INTERVAL '1 hour' THEN 'CRITICAL'
    ELSE 'OK'
  END as sla_status
FROM tickets t
JOIN customers cu ON t.customer_id = cu.id
WHERE t.status != 'closed';

-- ============================================================================
-- DONE
-- ============================================================================
--
-- Schema created successfully with:
--   - 8 core tables (customers, customer_identifiers, conversations, messages, tickets, knowledge_base, channel_configs, agent_metrics)
--   - 40+ indexes for performance
--   - Proper foreign keys and constraints
--   - JSONB metadata columns for extensibility
--   - 3 useful views for common queries (v_customer_summary, v_conversation_status, v_open_tickets)
--
-- Note: pgvector extension disabled (not available in PostgreSQL container)
--
-- ============================================================================
