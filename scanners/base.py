from abc import ABC, abstractmethod
from typing import List, Dict, Any, Literal
from datetime import datetime, timezone
from pydantic import BaseModel, Field
from core.engine import Stock

class ScannerAlert(BaseModel):
    scanner_id: str
    scanner_name: str
    symbol: str
    market: str
    company_name: str
    triggered: bool
    severity: Literal["info", "warning", "critical"]
    title: str
    summary: str
    details: Dict[str, Any] = Field(default_factory=dict)
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class BaseScanner(ABC):
    def __init__(self, name: str, scanner_id: str):
        self.name = name
        self.scanner_id = scanner_id

    @abstractmethod
    def scan(self, stocks: List[Stock]) -> List[ScannerAlert]:
        """Scan a list of stocks and return detected alerts."""
        pass
