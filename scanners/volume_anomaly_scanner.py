from typing import List, Optional, Dict
from scanners.base import BaseScanner, ScannerAlert
from core.engine import Stock

class VolumeAnomalyScanner(BaseScanner):
    def __init__(self, spike_multiplier: float = 3.0, freeze_multiplier: float = 0.15):
        super().__init__(name="Volume & Liquidity Anomaly Scanner", scanner_id="volume_anomaly")
        self.spike_multiplier = spike_multiplier
        self.freeze_multiplier = freeze_multiplier

    def scan(
        self,
        stocks: List[Stock],
        current_traded_values: Optional[Dict[str, float]] = None
    ) -> List[ScannerAlert]:
        """
        Scan stocks for volume surges, sudden liquidity spikes, or volume freezes.
        If current_traded_values map is provided, compares against avg_daily_value.
        """
        alerts: List[ScannerAlert] = []
        current_traded_values = current_traded_values or {}

        for s in stocks:
            key = f"{s.market}:{s.symbol}"
            avg_val = s.avg_daily_value

            if avg_val is None or avg_val <= 0:
                alerts.append(ScannerAlert(
                    scanner_id=self.scanner_id,
                    scanner_name=self.name,
                    symbol=s.symbol,
                    market=s.market,
                    company_name=s.company_name,
                    triggered=True,
                    severity="warning",
                    title="Liquidity Data Missing",
                    summary="Average daily traded value unavailable. Position exit risk cannot be verified.",
                    details={"avg_daily_value": None}
                ))
                continue

            # Check if there is an observed active traded value for today
            curr_val = current_traded_values.get(key)
            if curr_val is not None:
                ratio = curr_val / avg_val
                if ratio >= 5.0:
                    alerts.append(ScannerAlert(
                        scanner_id=self.scanner_id,
                        scanner_name=self.name,
                        symbol=s.symbol,
                        market=s.market,
                        company_name=s.company_name,
                        triggered=True,
                        severity="critical",
                        title=f"Extreme Volume Surge ({ratio:.1f}x)",
                        summary=f"Traded value surged to {s.currency} {curr_val:,.0f} vs normal {s.currency} {avg_val:,.0f} ({ratio:.1f}x average). Potential breakout or major unannounced catalyst.",
                        details={"current_traded_value": curr_val, "avg_daily_value": avg_val, "ratio": round(ratio, 2)}
                    ))
                elif ratio >= self.spike_multiplier:
                    alerts.append(ScannerAlert(
                        scanner_id=self.scanner_id,
                        scanner_name=self.name,
                        symbol=s.symbol,
                        market=s.market,
                        company_name=s.company_name,
                        triggered=True,
                        severity="warning",
                        title=f"Unusual Volume Anomaly ({ratio:.1f}x)",
                        summary=f"Traded value is running at {ratio:.1f}x average ({s.currency} {curr_val:,.0f} vs {s.currency} {avg_val:,.0f}). Requires investigation for filings or news.",
                        details={"current_traded_value": curr_val, "avg_daily_value": avg_val, "ratio": round(ratio, 2)}
                    ))
                elif ratio <= self.freeze_multiplier:
                    alerts.append(ScannerAlert(
                        scanner_id=self.scanner_id,
                        scanner_name=self.name,
                        symbol=s.symbol,
                        market=s.market,
                        company_name=s.company_name,
                        triggered=True,
                        severity="info",
                        title="Liquidity Dry-up / Freeze",
                        summary=f"Traded volume collapsed to {ratio:.2f}x average. Microcap trading freeze detected.",
                        details={"current_traded_value": curr_val, "avg_daily_value": avg_val, "ratio": round(ratio, 2)}
                    ))
            else:
                # Baseline liquidity check: if average daily traded value is low
                min_threshold = {"India": 500000, "USA": 100000, "Singapore": 25000}.get(s.market, 50000)
                if avg_val < min_threshold:
                    alerts.append(ScannerAlert(
                        scanner_id=self.scanner_id,
                        scanner_name=self.name,
                        symbol=s.symbol,
                        market=s.market,
                        company_name=s.company_name,
                        triggered=True,
                        severity="warning",
                        title="Chronic Low Liquidity",
                        summary=f"Normal traded value of {s.currency} {avg_val:,.0f} is below safe threshold {s.currency} {min_threshold:,.0f}. Exit slippage risk high.",
                        details={"avg_daily_value": avg_val, "threshold": min_threshold}
                    ))

        return alerts
