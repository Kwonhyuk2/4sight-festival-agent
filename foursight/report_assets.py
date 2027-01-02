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


def festival_reference_photo(name):
    """Match curated photos of the same festival, not similar-looking events."""
    normalized = re.sub(r"[\s·-]+", "", str(name or ""))
    normalized = re.sub(r"^(?:19|20)\d{2}년?", "", normalized)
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
