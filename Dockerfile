# Medical Assistant MVP - Docker Image
# Provides a reproducible environment for data ingestion

FROM python:3.12-slim

# Set working directory
WORKDIR /app

# Set environment variables
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

# Install system dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    tesseract-ocr \
    tesseract-ocr-fin \
    tesseract-ocr-eng \
    libgl1-mesa-glx \
    libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements first for better caching
COPY pyproject.toml .
COPY requirements.txt .

# Install Python dependencies
RUN pip install --upgrade pip && \
    pip install -e ".[dev,ocr]"

# Copy application code
COPY . .

# Create data directories
RUN mkdir -p data/raw data/processed data/drop data/failed \
    data/document_store data/vector_store data/logs

# Set permissions
RUN chmod -R 755 /app

# Volume for data persistence
VOLUME ["/app/data"]

# Default command
CMD ["medical-assistant", "--help"]

# Expose port for future API
EXPOSE 8000
