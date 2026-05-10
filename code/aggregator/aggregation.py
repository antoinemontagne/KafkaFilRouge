from confluent_kafka import Consumer, KafkaError, Message
import json
import os
import logging
from elasticsearch import Elasticsearch
from datetime import datetime
import time
import socket


ELK_INDEX_NAME = os.getenv('ELK_INDEX_NAME')
CONSUMERS = json.loads(os.getenv('CONSUMERS_LIST'))
INITIAL_FIELDS = json.loads(os.getenv('INITIAL_FIELDS')).keys()

KAFKA_BOOTSTRAP_SERVERS = os.getenv('KAFKA_BOOTSTRAP_SERVERS')
KAFKA_AGGREGATION_TOPIC = os.getenv('KAFKA_AGGREGATION_TOPIC')


def compute_date(timestamp: str) -> datetime:
    """Convert a Unix timestamp string to a datetime object."""
    return datetime.fromtimestamp(int(timestamp))


def define_index_properties() -> dict[str, str]:
    """Build the Elasticsearch index mapping from the configured fields and consumers."""
    properties: dict[str, str] = {'timestamp': 'date'}
    for field in INITIAL_FIELDS:
        properties[field] = 'text'
    for consumer, typ in CONSUMERS.items():
        properties[consumer] = typ
    return properties


def msg_process(client: Elasticsearch, msg: Message, dico: dict) -> None:
    """Accumulate partial consumer results; index the document when all consumers have replied."""
    val = json.loads(msg.value().decode('utf-8'))

    if val['timestamp'] not in dico:
        dico[val['timestamp']] = {k: v for k, v in val.items() if k != 'timestamp'}
    else:
        if len(dico[val['timestamp']]) == len(INITIAL_FIELDS) + len(CONSUMERS) - 1:
            final_json = dico.pop(val['timestamp'])
            for key in val:
                if key not in INITIAL_FIELDS and key != 'timestamp':
                    final_json[key] = val[key]
            final_json['timestamp'] = compute_date(val['timestamp'])
            import_data_into_elk(client, final_json)
        else:
            for key in val:
                if key not in INITIAL_FIELDS and key != 'timestamp':
                    dico[val['timestamp']][key] = val[key]


def import_data_into_elk(client: Elasticsearch, data: dict) -> None:
    """Index a fully enriched tweet document into Elasticsearch."""
    logging.debug(f'##data: {data}')
    response = client.index(index=ELK_INDEX_NAME, body=data, id=data['timestamp'])
    if response['result'] == 'created':
        logging.debug(f"Document indexed with timestamp: {data['timestamp']}")
    else:
        logging.debug(f"Failed to index document with timestamp: {data['timestamp']}")


def main() -> None:
    """Connect to Elasticsearch and Kafka, then aggregate and index enriched tweets."""
    elasticsearch_host = 'elasticsearch'

    try:
        elasticsearch_ip = socket.gethostbyname(elasticsearch_host)
        logging.debug(f"Elasticsearch IP address: {elasticsearch_ip}")
    except socket.gaierror:
        logging.debug(f"Failed to resolve Elasticsearch hostname: {elasticsearch_host}")

    client = Elasticsearch(hosts=["http://" + elasticsearch_ip + ":9200"])

    response = None
    while response is None:
        try:
            response = client.cluster.health()
            logging.debug(f"CLUSTER RESPONSE HEALTH: {response}")
        except Exception as e:
            logging.error(f"Error connecting to Elasticsearch, retrying: {e}")
            time.sleep(1)
    logging.debug("Connected to Elasticsearch successfully.")

    settings = {
        "settings": {"number_of_shards": 1, "number_of_replicas": 0},
        "mappings": {"properties": define_index_properties()},
    }

    try:
        response = client.indices.create(index=ELK_INDEX_NAME, body=settings, ignore=400)
        logging.debug(f"INDEX CREATED: {response}")
    except Exception as e:
        logging.error(f"Error creating the index: {e}")

    try:
        response = client.delete_by_query(index=ELK_INDEX_NAME, body={"query": {"match_all": {}}})
        logging.debug(f"DELETE RESPONSE: {response}")
    except Exception as e:
        logging.warning(f"Could not purge existing documents (index may still be initializing): {e}")

    c = Consumer({
        'bootstrap.servers': KAFKA_BOOTSTRAP_SERVERS,
        'group.id': 'group',
        'auto.offset.reset': 'earliest',
    })
    c.subscribe([KAFKA_AGGREGATION_TOPIC])

    dico: dict = {}

    try:
        while True:
            msg = c.poll(1.0)
            if msg is None:
                continue
            if msg.error():
                if msg.error().code() == KafkaError._PARTITION_EOF:
                    logging.debug(f'End of partition reached: {msg.topic()}[{msg.partition()}]')
                else:
                    logging.debug(f'Error while consuming message: {msg.error()}')
            else:
                msg_process(client, msg, dico)
    except KeyboardInterrupt:
        pass
    finally:
        c.close()


if __name__ == "__main__":
    logging.basicConfig(filename='logs_aggregation.log', encoding='utf-8', level=logging.DEBUG)

    logging.debug(f"ELK index name : {ELK_INDEX_NAME}")
    logging.debug(f"Liste des consumers : {CONSUMERS}")
    logging.debug(f"Liste des champs initiaux : {INITIAL_FIELDS}")
    logging.debug(f"Kafka bootstrap servers : {KAFKA_BOOTSTRAP_SERVERS}")
    logging.debug(f"Kafka aggregation TOPIC: {KAFKA_AGGREGATION_TOPIC}")

    main()
