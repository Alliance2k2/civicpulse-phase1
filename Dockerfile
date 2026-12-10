FROM python:3.11-slim

WORKDIR /app
COPY requirements.txt .
RUN python -m pip install --no-cache-dir -r requirements.txt
COPY civicpulse/ ./civicpulse/
USER 10001:10001
CMD ["python", "-m", "civicpulse"]
