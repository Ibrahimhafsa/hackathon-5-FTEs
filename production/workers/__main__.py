"""
Worker module entry point.

Allows running with: python -m workers
"""

import asyncio
from .message_processor import main

if __name__ == "__main__":
    asyncio.run(main())
