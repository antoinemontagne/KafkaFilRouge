FROM python:3.9-slim

COPY --from=ghcr.io/astral-sh/uv:latest /uv /bin/uv

WORKDIR /home

COPY consumer_offense/requirements.txt .
RUN uv pip install --system --no-cache -r requirements.txt

COPY consumer.py .
COPY consumer_offense/offense_inference.py .
COPY consumer_offense/model_offense_inference.pth.tar .

CMD ["python", "consumer.py"]
