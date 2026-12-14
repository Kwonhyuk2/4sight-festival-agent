import csv
import io
import json
from datetime import timezone
from email.utils import parsedate_to_datetime
from typing import Any, Dict, List
from urllib.parse import quote, urlencode, urlparse
from urllib.request import Request, urlopen
from xml.etree import ElementTree

USER_AGENT = "4Sight-Festival-Agent/0.1 (educational project)"


class NewsCollector:
    DEFAULT_QUERIES = ("지역 축제", "문화 행사", "관광 축제")

    @staticmethod
    def parse_rss(payload: bytes) -> List[Dict[str, Any]]:
        root = ElementTree.fromstring(payload)
        results: List[Dict[str, Any]] = []
        for item in root.findall(".//item"):
            pub_date = (item.findtext("pubDate") or "").strip()
            try:
                published = parsedate_to_datetime(pub_date).isoformat()
            except (TypeError, ValueError):
                published = pub_date
            source_node = item.find("source")
            source = source_node.text.strip() if source_node is not None and source_node.text else "출처 미상"
            link = (item.findtext("link") or "").strip()
            if urlparse(link).scheme.lower() not in ("http", "https"):
                link = ""
            results.append(
                {
                    "title": (item.findtext("title") or "제목 없음").strip(),
                    "link": link,
                    "published_at": published,
                    "source": source,
                }
            )
        return results

    def collect(self, queries=None, limit: int = 20, timeout: int = 12) -> List[Dict[str, Any]]:
        records: List[Dict[str, Any]] = []
        seen = set()
        for query in queries or self.DEFAULT_QUERIES:
            url = f"https://news.google.com/rss/search?q={quote(query)}&hl=ko&gl=KR&ceid=KR:ko"
            request = Request(url, headers={"User-Agent": USER_AGENT})
            with urlopen(request, timeout=timeout) as response:
                items = self.parse_rss(response.read())
            for item in items:
                key = item["link"] or item["title"]
                if key not in seen:
                    seen.add(key)
                    records.append(item)
                if len(records) >= limit:
                    return records
        return records


class FestivalCollector:
    PUBLIC_DATASET_URL = "https://www.data.go.kr/data/15013104/standard.do"
    PUBLIC_API_URL = "https://www.data.go.kr/download/standard.json"
    PUBLIC_COLUMNS = (
        "FSTVL_NM", "OPAR", "FSTVL_START_DATE", "FSTVL_END_DATE", "FSTVL_CO",
        "MNNST_NM", "AUSPC_INSTT_NM", "SUPRT_INSTT_NM", "PHONE_NUMBER",
        "HOMEPAGE_URL", "RELATE_INFO", "RDNMADR", "LNMADR", "LATITUDE",
        "LONGITUDE", "REFERENCE_DATE",
    )
    JSON_MAP = {
        "FSTVL_NM": "name",
        "OPAR": "venue",
        "FSTVL_START_DATE": "start_date",
        "FSTVL_END_DATE": "end_date",
        "FSTVL_CO": "description",
        "AUSPC_INSTT_NM": "organizer",
        "PHONE_NUMBER": "phone",
        "HOMEPAGE_URL": "homepage",
        "RDNMADR": "address",
        "REFERENCE_DATE": "reference_date",
    }
    COLUMN_MAP = {
        "축제명": "name",
        "축제시작일자": "start_date",
        "축제종료일자": "end_date",
        "개최장소": "venue",
        "소재지도로명주소": "address",
        "소재지지번주소": "address",
        "축제내용": "description",
        "주최기관명": "organizer",
        "전화번호": "phone",
        "홈페이지주소": "homepage",
    }

    @classmethod
    def parse_public_json(cls, payload: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        rows: List[Dict[str, Any]] = []
        for raw in payload:
            normalized = {target: str(raw.get(source) or "").strip() for source, target in cls.JSON_MAP.items()}
            normalized["source_url"] = cls.PUBLIC_DATASET_URL
            normalized["source_type"] = "public_standard_json"
            if normalized.get("name"):
                rows.append(normalized)
        return rows

    def collect_public_standard(self, region: str = None, limit: int = 100, timeout: int = 20) -> List[Dict[str, Any]]:
        params = [
            ("publicDataPk", "15013104"),
            ("totalCount", "50000"),
            ("svcTableNm", "tn_pubr_public_cltur_fstvl_svc"),
            ("perPage", "50000"),
            ("page", "1"),
        ] + [("colNmList", column) for column in self.PUBLIC_COLUMNS]
        request = Request(f"{self.PUBLIC_API_URL}?{urlencode(params)}", headers={"User-Agent": USER_AGENT})
        with urlopen(request, timeout=timeout) as response:
            records = self.parse_public_json(json.loads(response.read().decode("utf-8")))
        if region:
            records = [
                row for row in records
                if region in " ".join((row.get("address", ""), row.get("venue", ""), row.get("organizer", "")))
            ]
        return records[:limit]

    @classmethod
    def parse_csv(cls, payload: bytes, source_url: str) -> List[Dict[str, Any]]:
        text = None
        for encoding in ("utf-8-sig", "cp949", "euc-kr"):
            try:
                text = payload.decode(encoding)
                break
            except UnicodeDecodeError:
                continue
        if text is None:
            raise ValueError("지원되는 한글 CSV 인코딩이 아닙니다.")
        rows: List[Dict[str, Any]] = []
        for raw in csv.DictReader(io.StringIO(text)):
            normalized = {target: (raw.get(source) or "").strip() for source, target in cls.COLUMN_MAP.items()}
            normalized["source_url"] = source_url
            normalized["source_type"] = "public_csv"
            if normalized.get("name"):
                rows.append(normalized)
        return rows

    def collect_csv(self, url: str, timeout: int = 20) -> List[Dict[str, Any]]:
        request = Request(url, headers={"User-Agent": USER_AGENT})
        with urlopen(request, timeout=timeout) as response:
            return self.parse_csv(response.read(), source_url=url)
