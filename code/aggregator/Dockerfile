FROM python:3.9-slim

COPY --from=ghcr.io/astral-sh/uv:latest /uv /bin/uv

WORKDIR /home

COPY code/aggregator/requirements.txt .
RUN uv pip install --system --no-cache -r requirements.txt

COPY code/aggregator/aggregation.py .

CMD ["python", "aggregation.py"]
