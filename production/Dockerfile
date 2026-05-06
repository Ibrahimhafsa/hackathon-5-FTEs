# TechCorp Customer Success FTE - Production Docker Image
# Multi-stage build for optimized image size

# ============================================================================
# STAGE 1: Builder
# ============================================================================
FROM python:3.11-slim as builder

WORKDIR /build

# Install build dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements and install dependencies
COPY requirements.txt .
RUN pip install --user --no-cache-dir -r requirements.txt

# ============================================================================
# STAGE 2: Runtime
# ============================================================================
FROM python:3.11-slim

# Metadata
LABEL maintainer="TechCorp Engineering"
LABEL version="2.5.0"
LABEL description="TechCorp Customer Success 24/7 AI Employee"

WORKDIR /app

# Create non-root user
RUN groupadd -r techcorp && useradd -r -g techcorp techcorp

# Install runtime dependencies only (no build tools)
RUN apt-get update && apt-get install -y --no-install-recommends \
    postgresql-client \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Copy Python dependencies from builder
COPY --from=builder /root/.local /home/techcorp/.local

# Copy application code
COPY --chown=techcorp:techcorp . .

# Set environment variables
ENV PATH=/home/techcorp/.local/bin:$PATH \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONPATH=/app

# Change to non-root user
USER techcorp

# Expose ports
EXPOSE 8000 9090

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=15s --retries=3 \
  CMD curl -f http://localhost:8000/health || exit 1

# Default entrypoint (runs API)
ENTRYPOINT ["python"]
CMD ["-m", "uvicorn", "api.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "4"]
