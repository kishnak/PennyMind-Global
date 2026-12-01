from typing import List, Dict, Optional, Any
from core.engine import Stock
from core.db.repository import DatabaseRepository, get_repo
from scanners.base import ScannerAlert, BaseScanner
from scanners.price_ceiling_scanner import PriceCeilingScanner
from scanners.volume_anomaly_scanner import VolumeAnomalyScanner
from scanners.filing_watcher import FilingWatcherScanner

class ScannerOrchestrator:
    def __init__(self, repo: Optional[DatabaseRepository] = None):
        self.repo = repo or get_repo()
        self.price_scanner = PriceCeilingScanner()
        self.volume_scanner = VolumeAnomalyScanner()
        self.filing_scanner = FilingWatcherScanner(repo=self.repo)
        self.scanners: List[BaseScanner] = [
            self.price_scanner,
            self.volume_scanner,
            self.filing_scanner
        ]

    def run_all(
        self,
        stocks: Optional[List[Stock]] = None,
        current_traded_values: Optional[Dict[str, float]] = None,
        auto_enqueue_review: bool = True
    ) -> Dict[str, Any]:
        """
        Execute all scanners against the target stock universe.
        Optionally enqueue critical and warning alerts into the review queue.
        """
        if stocks is None:
            raw_companies = self.repo.list_companies()
            stocks = [
                Stock(**{
                    k: v for k, v in c.items() if k in Stock.model_fields and v is not None
                }) for c in raw_companies
            ]

        all_alerts: List[ScannerAlert] = []

        # 1. Price ceiling scanner
        all_alerts.extend(self.price_scanner.scan(stocks))

        # 2. Volume anomaly scanner
        all_alerts.extend(self.volume_scanner.scan(stocks, current_traded_values=current_traded_values))

        # 3. Regulatory filing watcher
        all_alerts.extend(self.filing_scanner.scan(stocks))

        # Auto-enqueue high priority alerts into review queue
        enqueued_count = 0
        if auto_enqueue_review and self.repo:
            for alert in all_alerts:
                if alert.severity in ("critical", "warning"):
                    priority_map = {"critical": "critical", "warning": "high", "info": "medium"}
                    try:
                        self.repo.enqueue_review(
                            market=alert.market,
                            symbol=alert.symbol,
                            trigger_reason=f"[{alert.scanner_name}] {alert.title}",
                            priority=priority_map.get(alert.severity, "medium"),
                            notes=alert.summary
                        )
                        enqueued_count += 1
                    except Exception:
                        pass

        # Summary metrics
        critical_count = sum(1 for a in all_alerts if a.severity == "critical")
        warning_count = sum(1 for a in all_alerts if a.severity == "warning")
        info_count = sum(1 for a in all_alerts if a.severity == "info")

        return {
            "total_scanned": len(stocks),
            "alerts_count": len(all_alerts),
            "critical_count": critical_count,
            "warning_count": warning_count,
            "info_count": info_count,
            "enqueued_for_review": enqueued_count,
            "alerts": [a.model_dump(mode="json") for a in all_alerts]
        }
