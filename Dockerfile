FROM python:3.11-slim

WORKDIR /app
COPY requirements.txt .
RUN python -m pip install --no-cache-dir -r requirements.txt
COPY civicpulse/ ./civicpulse/
RUN mkdir /app/data && chown 10001:10001 /app/data
USER 10001:10001
CMD ["python", "-m", "civicpulse", "--input-dir", "/input"]
