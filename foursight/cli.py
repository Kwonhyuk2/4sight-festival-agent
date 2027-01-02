import json

from .app import Runtime
from .paths import get_data_dir


def morning_main() -> None:
    runtime = Runtime(get_data_dir() / "data" / "foursight.db")
    try:
        briefing = runtime.run_morning()
        print(json.dumps(briefing, ensure_ascii=False, indent=2))
    finally:
        runtime.database.close()
