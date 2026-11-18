import os, requests
class SECEdgar:
    """Official SEC filing/companyfacts client; stock must have a mapped CIK."""
    def __init__(self):
        self.base=os.getenv("SEC_BASE_URL","https://data.sec.gov")
        self.headers={"User-Agent":os.getenv("SEC_USER_AGENT","PennyMindResearch contact@example.com")}
    def submissions(self,cik):
        cik=str(cik).zfill(10)
        r=requests.get(f"{self.base}/submissions/CIK{cik}.json",headers=self.headers,timeout=20)
        r.raise_for_status()
        return r.json()
    def companyfacts(self,cik):
        cik=str(cik).zfill(10)
        r=requests.get(f"{self.base}/api/xbrl/companyfacts/CIK{cik}.json",headers=self.headers,timeout=20)
        r.raise_for_status()
        return r.json()
