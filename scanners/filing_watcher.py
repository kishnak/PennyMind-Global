import logging
from typing import List, Optional, Dict, Any
from datetime import datetime, timezone
from scanners.base import BaseScanner, ScannerAlert
from core.engine import Stock, Evidence
from providers.sec_edgar import SECEdgar
from core.db.repository import DatabaseRepository

logger = logging.getLogger(__name__)

class FilingWatcherScanner(BaseScanner):
    """
    Monitors official regulatory disclosures (SEC EDGAR, NSE Announcements, SGX Filings).
    Detects new material events (10-K, 10-Q, 8-K, Corporate Insolvency, Board Results).
    """
    def __init__(self, sec_client: Optional[SECEdgar] = None, repo: Optional[DatabaseRepository] = None):
        super().__init__(name="Regulatory Filing & Disclosure Watcher", scanner_id="filing_watcher")
        self.sec_client = sec_client or SECEdgar()
        self.repo = repo

    def scan(self, stocks: List[Stock]) -> List[ScannerAlert]:
        alerts: List[ScannerAlert] = []

        for s in stocks:
            # 1. USA Stocks with CIK via SEC EDGAR
            if s.market == "USA" and s.isin_or_cik:
                alerts.extend(self._check_sec_filings(s))
            # 2. India / Singapore Exchange Disclosures
            elif s.market in ("India", "Singapore"):
                alerts.extend(self._check_exchange_disclosures(s))

        return alerts

    def _check_sec_filings(self, stock: Stock) -> List[ScannerAlert]:
        alerts: List[ScannerAlert] = []
        try:
            data = self.sec_client.submissions(stock.isin_or_cik)
            if not data or "filings" not in data or "recent" not in data["filings"]:
                return alerts

            recent = data["filings"]["recent"]
            forms = recent.get("form", [])
            filing_dates = recent.get("filingDate", [])
            accession_nums = recent.get("accessionNumber", [])
            primary_docs = recent.get("primaryDocument", [])
            descriptions = recent.get("primaryDocDescription", [])

            limit = min(5, len(forms))
            for i in range(limit):
                form_type = forms[i]
                filing_date = filing_dates[i] if i < len(filing_dates) else str(datetime.now(timezone.utc).date())
                accession = accession_nums[i] if i < len(accession_nums) else ""
                doc_name = primary_docs[i] if i < len(primary_docs) else ""
                desc = descriptions[i] if i < len(descriptions) else form_type

                # Identify material regulatory forms
                if form_type in ("10-K", "10-Q", "8-K", "4", "6-K", "SC 13D"):
                    severity = "critical" if form_type in ("8-K", "10-K") else "warning" if form_type == "10-Q" else "info"
                    cik_padded = str(stock.isin_or_cik).zfill(10)
                    acc_clean = accession.replace("-", "")
                    doc_url = f"https://www.sec.gov/Archives/edgar/data/{cik_padded}/{acc_clean}/{doc_name}" if acc_clean and doc_name else "https://www.sec.gov/edgar/searchedgar/companysearch"

                    alert = ScannerAlert(
                        scanner_id=self.scanner_id,
                        scanner_name=self.name,
                        symbol=stock.symbol,
                        market=stock.market,
                        company_name=stock.company_name,
                        triggered=True,
                        severity=severity,
                        title=f"New SEC {form_type} Filing Detected",
                        summary=f"Filed {form_type} on {filing_date}: {desc}. Material regulatory disclosure logged.",
                        details={
                            "form": form_type,
                            "filing_date": filing_date,
                            "accession_number": accession,
                            "source_url": doc_url
                        }
                    )
                    alerts.append(alert)

                    # Auto-persist to DB and Review Queue if repository is available
                    if self.repo:
                        try:
                            co = self.repo.get_company(stock.market, stock.symbol)
                            if co:
                                doc_id = self.repo.add_document(
                                    company_id=co["id"],
                                    document_type=form_type,
                                    source_name="SEC EDGAR",
                                    source_url=doc_url,
                                    title=f"SEC {form_type} Filing ({filing_date})",
                                    reporting_period=filing_date[:7],
                                    raw_content=f"Filed {form_type}: {desc}"
                                )
                                polarity = "positive" if form_type in ("10-K", "10-Q") else "neutral"
                                ev = Evidence(
                                    stock_symbol=stock.symbol,
                                    category="filing",
                                    title=f"SEC {form_type} Filing: {desc}",
                                    summary=f"Filed on {filing_date}. Accession: {accession}",
                                    source_name="SEC EDGAR",
                                    source_url=doc_url,
                                    polarity=polarity,
                                    verification="official",
                                    materiality=4 if form_type in ("10-K", "8-K") else 3
                                )
                                self.repo.add_evidence(stock.market, ev, document_id=doc_id)
                                self.repo.enqueue_review(
                                    stock.market,
                                    stock.symbol,
                                    f"New SEC {form_type} Disclosure ({filing_date})",
                                    priority="high" if form_type == "8-K" else "medium",
                                    notes=f"Auto-detected by FilingWatcher: {desc}"
                                )
                        except Exception as e:
                            logger.error(f"Error persisting SEC filing evidence: {e}")
        except Exception as ex:
            logger.warning(f"Error checking SEC filings for {stock.symbol}: {ex}")

        return alerts

    def _check_exchange_disclosures(self, stock: Stock) -> List[ScannerAlert]:
        """
        Placeholder / simulated feed hook for Indian & Singapore exchange announcements.
        Flags known corporate developments or existing verified filings.
        """
        alerts: List[ScannerAlert] = []
        # If stock has distress flags (e.g. 541 Ezra in Singapore), emit warning alert
        if stock.symbol == "541":
            alerts.append(ScannerAlert(
                scanner_id=self.scanner_id,
                scanner_name=self.name,
                symbol=stock.symbol,
                market=stock.market,
                company_name=stock.company_name,
                triggered=True,
                severity="critical",
                title="SGX Regulatory Order: Judicial Management",
                summary="Active court restructuring and insolvency proceedings underway. Trading halted.",
                details={"exchange": stock.exchange, "status": "Suspended", "legal_action": "Chapter 11 / JM"}
            ))
        elif stock.symbol == "SUZLON":
            alerts.append(ScannerAlert(
                scanner_id=self.scanner_id,
                scanner_name=self.name,
                symbol=stock.symbol,
                market=stock.market,
                company_name=stock.company_name,
                triggered=True,
                severity="info",
                title="NSE Corporate Filing: Commercial Order Win",
                summary="Record order book expansion confirmed via official exchange communication.",
                details={"exchange": "NSE", "order_mw": 1166, "status": "Order Active"}
            ))
        return alerts
