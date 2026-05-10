# KafkaFilRouge

Real-time tweet analysis pipeline for **disinformation campaign detection**.

Tweets are enriched with sentiment and offense scores by BERT models and indexed into Elasticsearch. The goal is to track the *evolution* of these signals over time: a coordinated spike in offensive or negative content across many accounts is a strong indicator of a disinformation campaign. Visualisation and alerting are handled by Kibana.

> **Alerting** — threshold-based alerts (e.g. *average offense > 0.7 over the last 5 minutes*) are intentionally left to [Kibana's native alerting engine](https://www.elastic.co/guide/en/kibana/7.17/alerting-getting-started.html) (Stack Management → Rules and Connectors), which supports email, Slack, and webhook notifications out of the box.

## Architecture

```
CSV file
   │
   ▼
Producer ──► Kafka topic (my_stream) ──► Consumer Sentiment ──┐
                                    └──► Consumer Offense  ──┤
                                                              ▼
                                                         Aggregator
                                                              │
                                                              ▼
                                                      Elasticsearch
                                                              │
                                                              ▼
                                                           Kibana
```

Each consumer reads every tweet, runs inference independently, and publishes its result to a second Kafka topic. The aggregator waits for all consumer results for a given tweet, merges them, and indexes the final document.

![Kibana dashboard](pictures/dashboard_kibana.png)

## Prerequisites

- Docker and Docker Compose
- ~8 GB RAM, ~30 GB disk

## Quick start

```bash
# 1. Fix Elasticsearch data directory permissions (Linux / WSL2)


# 2. Start all services
make up          # or: docker-compose up -d --build

# 3. Open Kibana
# http://localhost:5601
```

| Command      | Description                          |
|--------------|--------------------------------------|
| `make up`    | Build images and start all services  |
| `make down`  | Stop and remove containers           |
| `make logs`  | Stream logs from all services        |
| `make clean` | Stop containers and remove volumes   |
| `make ps`    | Show container statuses              |

## Configuration

All settings live in `.env`:

| Variable                  | Description                             | Default                                        |
|---------------------------|-----------------------------------------|------------------------------------------------|
| `STREAM_TOPIC`            | Kafka topic for raw tweets              | `my_stream`                                    |
| `AGGREGATION_TOPIC`       | Kafka topic for enriched tweets         | `inner_topic`                                  |
| `KAFKA_BOOTSTRAP_SERVERS` | Kafka broker address                    | `kafka:29092`                                  |
| `CONSUMERS_LIST`          | Consumer names and output types         | `{"offense":"integer","sentiment":"integer"}`  |
| `INITIAL_FIELDS`          | CSV column mapping (1-indexed)          | `{"pseudo":5,"tweet":6}`                       |
| `TIMESTAMP_FIELD`         | CSV column index for Unix timestamp     | `2`                                            |

The default data source is `data/data.csv` ([Sentiment140](https://www.kaggle.com/datasets/kazanova/sentiment140), ~1.6 M tweets).

## From one machine to many

By default everything runs on a single host. Because the architecture is built on Kafka, distributing it across machines only requires updating a few addresses.

**Example: 3-machine setup**

| Machine | Services |
|---------|----------|
| A       | Zookeeper, Kafka |
| B       | Elasticsearch, Kibana |
| C       | Producer, consumers, Aggregator |

Steps:
1. On each machine, start only the relevant services:
   ```bash
   docker-compose up -d zookeeper kafka          # machine A
   docker-compose up -d elasticsearch kibana     # machine B
   docker-compose up -d producer consumer_sentiment consumer_offense aggregator  # machine C
   ```
2. On machine C, update `.env`:
   ```
   KAFKA_BOOTSTRAP_SERVERS=<machine-A-ip>:9092
   ```
3. In `docker-compose.yml`, set the aggregator's `ELK_HOST` env var to `<machine-B-ip>`.

**Horizontal scaling** (multiple instances of the same consumer) is already supported — uncomment the `deploy.replicas` block in `docker-compose.yml`.

## Adding a consumer

1. Create `code/consumer_<name>/` with:
   - `<name>_inference.py` exposing `load_model(path)` and `predict(model, text)`
   - `requirements.txt` and `Dockerfile` (copy from an existing consumer)
   - a model file
2. Add a service entry in `docker-compose.yml` (copy `consumer_sentiment` or `consumer_offense`).
3. Register the consumer in `CONSUMERS_LIST` in `.env`.
