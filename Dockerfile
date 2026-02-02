FROM python:3.11-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY *.py .

ENV PYTHONUNBUFFERED=1

VOLUME ["/app/config", "/data"]

CMD ["python", "main.py", "--config", "/app/config/config.ini", "--watch"]
