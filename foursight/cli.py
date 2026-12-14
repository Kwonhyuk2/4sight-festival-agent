import json

from .collectors import FestivalCollector, NewsCollector
from .database import Database
from .morning import run_morning_briefing
from .paths import default_input_path, get_data_dir
from .service import FestivalAgentService


def morning_main() -> None:
    config = json.loads(default_input_path().read_text(encoding="utf-8"))
    database = Database(get_data_dir() / "data" / "foursight.db")
    try:
        briefing = run_morning_briefing(
            FestivalAgentService(database),
            NewsCollector(),
            config["festivals"],
            config["request"],
            config["analogs"],
            festival_collector=FestivalCollector(),
        )
        print(json.dumps(briefing, ensure_ascii=False, indent=2))
    finally:
        database.close()
