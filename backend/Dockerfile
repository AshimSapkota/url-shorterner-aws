# Use an official slim Python image as base
# 'slim' means fewer pre-installed packages → smaller image → faster deploys
FROM python:3.11-slim

# Set working directory inside the container
WORKDIR /app

# Copy requirements first (before the rest of the code).
# Docker caches each layer. If requirements.txt hasn't changed,
# Docker reuses the cached pip install layer — much faster rebuilds.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Now copy all source code
COPY . .

# Expose port 8000 (the port uvicorn listens on)
EXPOSE 8000

# Start the FastAPI app with uvicorn
# --host 0.0.0.0 means accept connections from any IP (not just localhost)
# --port 8000 is the port inside the container
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
