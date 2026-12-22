FROM python:3.11-slim

WORKDIR /app
COPY requirements.txt .
RUN python -m pip install --no-cache-dir -r requirements.txt
COPY civicpulse/ ./civicpulse/
COPY sql/ ./sql/
COPY dashboard/ ./dashboard/
COPY .streamlit/ ./.streamlit/
RUN mkdir /app/data && chown 10001:10001 /app/data
USER 10001:10001
EXPOSE 8501
CMD ["python", "-m", "civicpulse", "rebuild", "--input-dir", "/input"]
