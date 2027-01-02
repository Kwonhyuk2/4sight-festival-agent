import re
import sys
from pathlib import Path


REPORT_IMAGES = (
    {
        "filename": "andong-mask-festival.jpg",
        "label": "안동 탈춤축제·하회마을",
        "reference": "전통 체험·공연 구성",
        "photographer": "Robert",
        "license": "CC BY 3.0",
        "source": "https://commons.wikimedia.org/wiki/File:Andong_Mask_Dance_Festival_2006-01.jpg",
    },
    {
        "filename": "jinju-lantern-festival.jpg",
        "label": "진주 남강 유등축제",
        "reference": "야간 조명·관람 동선",
        "photographer": "Asfreeas",
        "license": "CC BY-SA 3.0",
        "source": "https://commons.wikimedia.org/wiki/File:Jinju_namgang_lantern_festival_castle_Beacon_lantern.jpg",
    },
    {
        "filename": "seoul-lantern-festival.jpg",
        "label": "서울 빛초롱축제 2014",
        "reference": "도심 수변형 전시·혼잡 분산",
        "photographer": "travel oriented",
        "license": "CC BY-SA 2.0",
        "source": "https://commons.wikimedia.org/wiki/File:Seoul_Lantern_Festival_2014.jpg",
    },
)


CALENDAR_EDITION_IMAGES = {
    ("평창송어축제", "2027-01-08"): {
        "filename": "calendar-pyeongchang-trout-2026.jpg", "label": "평창송어축제",
        "kind": "2026 현장 사진 · 참고", "photographer": "평창군 제공 · 뉴시스 보도",
        "source": "https://www.newsis.com/view/NISX20260109_0003471572",
    },
    ("홍천강꽁꽁축제", "2027-01-08"): {
        "filename": "calendar-hongcheon-frozen-2026.jpg", "label": "홍천강 꽁꽁축제",
        "kind": "2026 현장 사진 · 참고", "photographer": "신미식 · 홍천문화재단 사진공모전",
        "source": "https://www.hccf.or.kr/Home/H40000/H40500/H40504/boardView?board_key=2305&page=1",
    },
    ("얼음나라화천산천어축제", "2027-01-09"): {
        "filename": "calendar-hwacheon-sancheoneo-2026.jpg", "label": "얼음나라화천 산천어축제",
        "kind": "2026 현장 사진 · 참고", "photographer": "김진환 · 뉴스1",
        "source": "https://www.news1.kr/society/general-society/6035053",
    },
    ("어천절대제전", "2026-05-01"): {
        "filename": "calendar-eocheonjeol-2026.jpg", "label": "2026 어천절 대제전",
        "kind": "현장 사진", "photographer": "고향신문 보도",
        "source": "https://m.ghcyy.kr/view.php?idx=20142",
    },
    ("s1472어린이주간", "2026-05-06"): {
        "filename": "calendar-s1472-2026.jpg", "label": "2026 S1472 어린이주간",
        "kind": "공식 포스터", "photographer": "관악문화재단", "align_top": True,
        "source": "https://gfac.or.kr/site/main/performance/FESTIVAL/view/310",
    },
    ("관악책빵축제", "2026-05-09"): {
        "filename": "calendar-bookbread-2026.jpg", "label": "2026 관악 책빵축제",
        "kind": "현장 사진", "photographer": "관악문화재단",
        "source": "https://gfac.or.kr/site/main/content/festival_spring01_2026?tab=01&tab2=01",
    },
    ("dfesta대학로거리공연축제", "2026-05-16"): {
        "filename": "calendar-dfesta-2026.jpg", "label": "2026 D.FESTA 거리공연축제",
        "kind": "공식 포스터", "photographer": "한국소극장협회", "fit": True,
        "source": "https://www.d-festa.com/",
    },
}
# The public calendar also lists the May 9 main program as the start.
CALENDAR_EDITION_IMAGES[("s1472어린이주간", "2026-05-09")] = CALENDAR_EDITION_IMAGES[
    ("s1472어린이주간", "2026-05-06")
]


def festival_reference_photo(name, start_date=None):
    """Match curated photos of the same festival, not similar-looking events."""
    normalized = re.sub(r"[\s·-]+", "", str(name or ""))
    normalized = re.sub(r"^(?:19|20)\d{2}년?", "", normalized)
    edition = CALENDAR_EDITION_IMAGES.get((normalized.casefold().replace(".", ""), str(start_date or "")))
    if edition and report_asset_path(edition["filename"]).is_file():
        return edition
    index = {
        "안동탈춤축제": 0, "안동국제탈춤페스티벌": 0,
        "진주남강유등축제": 1, "서울빛초롱축제": 2,
    }.get(normalized)
    if index is not None:
        asset = REPORT_IMAGES[index]
        if report_asset_path(asset["filename"]).is_file():
            return asset
    return None


def report_asset_path(filename: str) -> Path:
    """Resolve report assets in source installs and PyInstaller bundles."""
    bundle_root = getattr(sys, "_MEIPASS", None)
    if bundle_root:
        return Path(bundle_root) / "foursight" / "resources" / "report" / filename
    return Path(__file__).resolve().parent / "resources" / "report" / filename
