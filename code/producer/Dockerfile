FROM python:3.9-slim

COPY --from=ghcr.io/astral-sh/uv:latest /uv /bin/uv

WORKDIR /home

COPY code/producer/requirements.txt .
RUN uv pip install --system --no-cache -r requirements.txt

COPY data/data.csv .
COPY code/producer/producer.py .

CMD ["python", "producer.py"]
