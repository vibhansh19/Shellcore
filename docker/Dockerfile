# ShellCore Multi-Stage Dockerfile
# Builds optimized images for NANO, LITE, and FULL profiles

# ============================================================================
# Base Stage - Common setup
# ============================================================================
FROM python:3.12-slim AS base

# Set environment
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

# Install runtime dependencies only
RUN apt-get update && apt-get install -y --no-install-recommends \
    libsqlite3-0 \
    && rm -rf /var/lib/apt/lists/*

# Create app directory
WORKDIR /app

# ============================================================================
# NANO Build Stage
# ============================================================================
FROM base AS nano-build

# Copy requirements
COPY requirements.nano.txt .

# Install NANO dependencies (no build tools needed for wheels)
RUN pip install --no-cache-dir -r requirements.nano.txt

# Pre-compile Python bytecode for faster startup
RUN python -m compileall /usr/local/lib/python3.12/site-packages 2>/dev/null || true

# ============================================================================
# LITE Build Stage
# ============================================================================
FROM base AS lite-build

# Install build dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements
COPY requirements.lite.txt .

# Install LITE dependencies
RUN pip install --no-cache-dir -r requirements.lite.txt

# Pre-compile Python bytecode
RUN python -m compileall /usr/local/lib/python3.12/site-packages 2>/dev/null || true

# Remove build dependencies
RUN apt-get purge -y gcc && apt-get autoremove -y && rm -rf /var/lib/apt/lists/*

# ============================================================================
# FULL Build Stage
# ============================================================================
FROM base AS full-build

# Install build dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    g++ \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements
COPY requirements.full.txt .

# Install FULL dependencies
RUN pip install --no-cache-dir -r requirements.full.txt

# Pre-compile Python bytecode
RUN python -m compileall /usr/local/lib/python3.12/site-packages 2>/dev/null || true

# Remove build dependencies
RUN apt-get purge -y gcc g++ && apt-get autoremove -y && rm -rf /var/lib/apt/lists/*

# ============================================================================
# NANO Final Stage (~115 MB)
# ============================================================================
FROM base AS nano

# Copy installed packages from build stage
COPY --from=nano-build /usr/local/lib/python3.12/site-packages /usr/local/lib/python3.12/site-packages
COPY --from=nano-build /usr/local/bin /usr/local/bin

# Set profile
ENV PROFILE=nano

# Copy application code
COPY src/ ./src/
COPY config.example.yaml ./

# Pre-compile application bytecode
RUN python -m compileall src/

# Create data directory
RUN mkdir -p /app/data

# Health check
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/api/health')" || exit 1

# Run
WORKDIR /app/src
CMD ["python", "-c", "from main import main; main()"]

# ============================================================================
# LITE Final Stage (~185 MB)
# ============================================================================
FROM base AS lite

# Copy installed packages from build stage
COPY --from=lite-build /usr/local/lib/python3.12/site-packages /usr/local/lib/python3.12/site-packages
COPY --from=lite-build /usr/local/bin /usr/local/bin

# Set profile
ENV PROFILE=lite

# Copy application code
COPY src/ ./src/
COPY config.example.yaml ./

# Pre-compile application bytecode
RUN python -m compileall src/

# Create data directory
RUN mkdir -p /app/data

# Health check
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/api/health')" || exit 1

# Run
WORKDIR /app/src
CMD ["python", "-c", "from main import main; main()"]

# ============================================================================
# FULL Final Stage (~350 MB)
# ============================================================================
FROM base AS full

# Install additional runtime dependencies for FULL
RUN apt-get update && apt-get install -y --no-install-recommends \
    libgomp1 \
    && rm -rf /var/lib/apt/lists/*

# Copy installed packages from build stage
COPY --from=full-build /usr/local/lib/python3.12/site-packages /usr/local/lib/python3.12/site-packages
COPY --from=full-build /usr/local/bin /usr/local/bin

# Set profile
ENV PROFILE=full

# Copy application code
COPY src/ ./src/
COPY config.example.yaml ./

# Pre-compile application bytecode
RUN python -m compileall src/

# Create data directory
RUN mkdir -p /app/data

# Health check
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/api/health')" || exit 1

# Run
WORKDIR /app/src
CMD ["python", "-c", "from main import main; main()"]
