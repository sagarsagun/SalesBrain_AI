import logging
import sys
from collections import Counter

from app.ingestion.connectors.json_connector import JSONProposalConnector
from app.preprocessing.cleaner import ProposalCleaner
from app.preprocessing.normalizer import ProposalNormalizer
from app.queue.redis_publisher import RedisPublisher

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)]
)
logger = logging.getLogger(__name__)


def run_ingestion_pipeline(file_path: str):
    logger.info(f"Starting pipeline for JSON source: {file_path}")

    # Step 1 — Ingest
    try:
        connector = JSONProposalConnector(file_path)
        raw_events = connector.run()
        logger.info(f"Successfully fetched {len(raw_events)} events from connector.")
    except Exception as e:
        logger.error(f"Failed to ingest from {file_path}: {e}")
        return

    cleaner = ProposalCleaner()
    normalizer = ProposalNormalizer()
    publisher = RedisPublisher()

    cleaned_events = []
    risk_counts = Counter()

    for event in raw_events:
        try:
            # Step 2 — Clean
            cleaned_event = cleaner.clean(event)

            # Step 3 — Normalize
            normalized_dict = normalizer.normalize(cleaned_event)
            cleaned_event.raw_payload["normalized"] = normalized_dict
            
            # Keep track of counts for the summary
            risk_flag = normalized_dict.get("risk_flag", "UNKNOWN")
            risk_counts[risk_flag] += 1
            
            cleaned_events.append(cleaned_event)
        except Exception as e:
            logger.error(f"Error processing and cleaning event {event.proposal_id}: {e}")

    # Step 4 — Publish
    published_count = publisher.publish_batch(cleaned_events)
    logger.info(f"Published {published_count} events to Redis channel 'salesbrain:events'")

    for event in cleaned_events:
        publisher.store_raw(event)
    logger.info(f"Stored {len(cleaned_events)} raw events in Redis.")

    # Step 5 — Print summary
    print("\n" + "=" * 50)
    print(" PIPELINE SUMMARY ")
    print("=" * 50)
    print(f"Total Ingested:  {len(raw_events)}")
    print(f"Total Cleaned:   {len(cleaned_events)}")
    print(f"Total Published: {published_count}")
    print("\nRisk Flag Distribution:")
    print(f"- HIGH:   {risk_counts.get('HIGH', 0)}")
    print(f"- MEDIUM: {risk_counts.get('MEDIUM', 0)}")
    print(f"- LOW:    {risk_counts.get('LOW', 0)}")
    print("=" * 50 + "\n")


if __name__ == "__main__":
    run_ingestion_pipeline("data/proposals/vector_chunks.json")
