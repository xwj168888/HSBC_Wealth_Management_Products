FROM python:3.12-slim

LABEL maintainer="HSBC Structured Products"
LABEL description="汇丰中国结构性存款产品浏览系统"

WORKDIR /app

# Install dependencies
RUN pip install --no-cache-dir PyPDF2

# Copy application code
COPY server.py full_pipeline.py build_web.py extract_products.py parse_and_download.py /app/

# Create data directories
RUN mkdir -p /app/products /app/data

# Copy initial data files if they exist
COPY index.html products_data.json* /app/
COPY products/ /app/products/

# Expose web port
EXPOSE 8080

# Health check
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8080/api/status')" || exit 1

# Start the server
CMD ["python", "server.py", "8080"]
