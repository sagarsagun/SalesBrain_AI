import json
import logging
import os
from typing import List

import redis

from app.models.event_schema import IngestEvent

# Configure basic logger for the module
logger = logging.getLogger(__name__)


class RedisPublisher:
    def __init__(self):
        redis_url = os.getenv("REDIS_URL", "redis://localhost:6379")
        try:
            self.client = redis.Redis.from_url(redis_url, decode_responses=True)
        except Exception as e:
            logger.error(f"Failed to initialize Redis client: {e}")
            self.client = None

    def publish(self, event: IngestEvent, channel: str = "salesbrain:events") -> bool:
        """
        Serializes the IngestEvent to JSON and publishes to the Redis channel.
        """
        if not self.client:
            logger.error("Cannot publish: Redis client is not connected.")
            return False

        try:
            # event.to_dict() provides a JSON-ready dict, and default=str catches any fallbacks
            payload_json = json.dumps(event.to_dict(), default=str)
            self.client.publish(channel, payload_json)
            return True
        except Exception as e:
            logger.error(f"Error publishing event {event.event_id} to channel {channel}: {e}")
            return False

    def publish_batch(self, events: List[IngestEvent], channel: str = "salesbrain:events") -> int:
        """
        Publishes all events in the list, returns count of successfully published events.
        """
        success_count = 0
        for event in events:
            if self.publish(event, channel):
                success_count += 1
        return success_count

    def store_raw(self, event: IngestEvent) -> bool:
        """
        Stores the full event JSON in Redis as a hash under key 
        `salesbrain:raw:{event.proposal_id}` with a 7-day TTL (for replay/debugging).
        """
        if not self.client:
            logger.error("Cannot store raw event: Redis client is not connected.")
            return False

        if not event.proposal_id:
            logger.error(f"Cannot store raw event: Missing proposal_id for event {event.event_id}")
            return False

        try:
            key = f"salesbrain:raw:{event.proposal_id}"
            
            # Serialize the event
            payload_json = json.dumps(event.to_dict(), default=str)
            
            # Store in a hash under the 'data' field. 
            self.client.hset(key, "data", payload_json)
            
            # 7-day TTL in seconds (7 days * 24 hours * 60 minutes * 60 seconds)
            self.client.expire(key, 604800)
            
            return True
        except Exception as e:
            logger.error(f"Error storing raw event for proposal {event.proposal_id}: {e}")
            return False
