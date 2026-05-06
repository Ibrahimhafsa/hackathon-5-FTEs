# Production Agent Module
# OpenAI Agents SDK implementation with PostgreSQL integration

from .customer_success_agent import (
    CustomerSuccessAgent,
    AgentResponse,
    CustomerMessage,
    create_agent
)

from .tools import (
    DatabaseManager,
    TOOLS,
    process_tool_call,
    ToolResponse,
    SearchKnowledgeBaseInput,
    CreateTicketInput,
    GetCustomerHistoryInput,
    EscalateToHumanInput,
    SendResponseInput
)

__all__ = [
    # Agent
    'CustomerSuccessAgent',
    'AgentResponse',
    'CustomerMessage',
    'create_agent',
    # Tools
    'DatabaseManager',
    'TOOLS',
    'process_tool_call',
    'ToolResponse',
    'SearchKnowledgeBaseInput',
    'CreateTicketInput',
    'GetCustomerHistoryInput',
    'EscalateToHumanInput',
    'SendResponseInput'
]
