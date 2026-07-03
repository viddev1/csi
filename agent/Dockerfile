FROM python:3.11-slim

# Piper needs libespeak-ng at runtime for phonemization.
RUN apt-get update && apt-get install -y --no-install-recommends \
    libespeak-ng1 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

EXPOSE 7860
CMD ["python", "bot.py", "--host", "0.0.0.0"]
