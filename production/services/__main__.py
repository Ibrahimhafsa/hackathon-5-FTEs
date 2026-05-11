"""
Services module entry point.

Allows running with:
- python -m services.email_delivery
- python -m services.whatsapp_delivery
"""

import asyncio
from .email_delivery import main

if __name__ == "__main__":
    asyncio.run(main())
