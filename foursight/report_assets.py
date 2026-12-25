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


def report_asset_path(filename: str) -> Path:
    """Resolve report assets in source installs and PyInstaller bundles."""
    bundle_root = getattr(sys, "_MEIPASS", None)
    if bundle_root:
        return Path(bundle_root) / "foursight" / "resources" / "report" / filename
    return Path(__file__).resolve().parent / "resources" / "report" / filename
