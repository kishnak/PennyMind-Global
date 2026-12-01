import os
import requests
import logging
from typing import Optional, Dict, Any

logger = logging.getLogger(__name__)

class SECEdgar:
    """Official SEC filing/companyfacts client; stock must have a mapped CIK."""
    def __init__(self):
        self.base = os.getenv("SEC_BASE_URL", "https://data.sec.gov")
        self.headers = {
            "User-Agent": os.getenv("SEC_USER_AGENT", "PennyMindResearch contact@example.com"),
            "Accept-Encoding": "gzip, deflate"
        }

    def submissions(self, cik: str | int) -> Optional[Dict[str, Any]]:
        """Fetch recent filing submissions for a CIK."""
        cik_str = str(cik).zfill(10)
        url = f"{self.base}/submissions/CIK{cik_str}.json"
        try:
            r = requests.get(url, headers=self.headers, timeout=10)
            if r.status_code == 200:
                return r.json()
            logger.warning(f"SEC EDGAR returned status {r.status_code} for CIK {cik_str}")
            return None
        except Exception as e:
            logger.warning(f"Failed to fetch SEC submissions for CIK {cik_str}: {e}")
            return None

    def companyfacts(self, cik: str | int) -> Optional[Dict[str, Any]]:
        """Fetch structured XBRL company facts for a CIK."""
        cik_str = str(cik).zfill(10)
        url = f"{self.base}/api/xbrl/companyfacts/CIK{cik_str}.json"
        try:
            r = requests.get(url, headers=self.headers, timeout=10)
            if r.status_code == 200:
                return r.json()
            logger.warning(f"SEC EDGAR facts returned status {r.status_code} for CIK {cik_str}")
            return None
        except Exception as e:
            logger.warning(f"Failed to fetch SEC company facts for CIK {cik_str}: {e}")
            return None
