from abc import ABC, abstractmethod

from app.models.event_schema import IngestEvent


class BaseConnector(ABC):

    @abstractmethod
    def fetch(self) -> list[dict]:
        """
        Pull raw data from the source.
        Subclasses must implement this method.
        """
        pass

    @abstractmethod
    def normalize(self, raw_data: dict) -> IngestEvent:
        """
        Takes a raw dict and returns a normalized IngestEvent.
        Subclasses must implement this method.
        """
        pass

    def run(self) -> list[IngestEvent]:
        """
        Calls fetch(), then calls normalize() on each item, 
        and returns the list of IngestEvent objects.
        """
        raw_items = self.fetch()
        return [self.normalize(item) for item in raw_items]
