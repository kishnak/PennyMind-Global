from typing import List
from scanners.base import BaseScanner, ScannerAlert
from core.engine import Stock, config

class PriceCeilingScanner(BaseScanner):
    def __init__(self):
        super().__init__(name="Price Ceiling & Boundary Scanner", scanner_id="price_ceiling")

    def scan(self, stocks: List[Stock]) -> List[ScannerAlert]:
        cfg = config()
        alerts: List[ScannerAlert] = []

        for s in stocks:
            market_cfg = cfg["markets"].get(s.market, {})
            ceiling = market_cfg.get("price_ceiling", 10.0)

            # 1. Hard breach of ceiling
            if s.price >= ceiling:
                alerts.append(ScannerAlert(
                    scanner_id=self.scanner_id,
                    scanner_name=self.name,
                    symbol=s.symbol,
                    market=s.market,
                    company_name=s.company_name,
                    triggered=True,
                    severity="warning",
                    title="Exceeds Price Ceiling",
                    summary=f"Price {s.currency} {s.price:,.2f} exceeds ceiling of {ceiling} {s.currency}. Excluded from active penny universe.",
                    details={"price": s.price, "ceiling": ceiling, "ratio": round(s.price / ceiling, 2)}
                ))
            # 2. Near-graduation warning (Price is within 10% of ceiling)
            elif s.price >= (ceiling * 0.90):
                alerts.append(ScannerAlert(
                    scanner_id=self.scanner_id,
                    scanner_name=self.name,
                    symbol=s.symbol,
                    market=s.market,
                    company_name=s.company_name,
                    triggered=True,
                    severity="info",
                    title="Potential Universe Graduation",
                    summary=f"Price {s.currency} {s.price:,.2f} is within 10% of {ceiling} ceiling. Approaching mainboard/midcap graduation.",
                    details={"price": s.price, "ceiling": ceiling, "ratio": round(s.price / ceiling, 2)}
                ))
            # 3. Sub-penny / Extreme low price warning
            sub_penny_threshold = {"India": 1.0, "USA": 0.20, "Singapore": 0.02}.get(s.market, 0.10)
            if s.price < sub_penny_threshold:
                alerts.append(ScannerAlert(
                    scanner_id=self.scanner_id,
                    scanner_name=self.name,
                    symbol=s.symbol,
                    market=s.market,
                    company_name=s.company_name,
                    triggered=True,
                    severity="critical",
                    title="Sub-Penny / Severe Delisting Risk",
                    summary=f"Trading at ultra-low price {s.currency} {s.price:,.4f}. High risk of reverse stock splits or exchange compliance actions.",
                    details={"price": s.price, "sub_penny_threshold": sub_penny_threshold}
                ))

        return alerts
