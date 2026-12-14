from typing import Any, Dict, List
from xml.etree.ElementTree import ParseError

from .service import FestivalAgentService

COLLECTION_ERRORS = (OSError, TimeoutError, ValueError, ParseError)


def _collect_with_retry(operation, attempts: int = 2):
    last_error = None
    for _ in range(attempts):
        try:
            return operation()
        except COLLECTION_ERRORS as error:
            last_error = error
    raise last_error


def run_morning_briefing(
    service: FestivalAgentService,
    news_collector,
    festivals: List[Dict[str, Any]],
    request: Dict[str, Any],
    analogs: List[Dict[str, Any]],
    festival_collector=None,
):
    source_errors = {}
    try:
        news = _collect_with_retry(news_collector.collect)
    except COLLECTION_ERRORS as error:
        news = []
        source_errors["news"] = {"type": type(error).__name__, "message": str(error)}
    if festival_collector is not None:
        try:
            festivals = _collect_with_retry(
                lambda: festival_collector.collect_public_standard(region=request.get("region"), limit=100)
            )
        except COLLECTION_ERRORS as error:
            source_errors["festivals"] = {"type": type(error).__name__, "message": str(error)}
    return service.create_briefing(
        news=news,
        festivals=festivals,
        request=request,
        analogs=analogs,
        source_errors=source_errors,
    )
