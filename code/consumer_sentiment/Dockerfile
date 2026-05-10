FROM python:3.9-slim

COPY --from=ghcr.io/astral-sh/uv:latest /uv /bin/uv

WORKDIR /home

COPY consumer_sentiment/requirements.txt .
RUN uv pip install --system --no-cache -r requirements.txt

COPY consumer.py .
COPY consumer_sentiment/sentiment_inference.py .
COPY consumer_sentiment/model_sentiment_inference.pth .

CMD ["python", "consumer.py"]
