from typing import Any, Dict, List, Sequence

from .personas import default_persona_definitions


PERSONA_KEYWORDS = {
    "boost": ("홍보", "관광", "공연", "유입", "방문", "대규모", "거리"),
    "buddy": ("무료", "지역", "시장", "효율", "소규모", "주민"),
    "lumi": ("체험", "참여", "문화", "예술", "공예", "창작", "가족"),
    "safe": ("안전", "실내", "운영", "교통", "예비", "관리"),
}


def _related_news_count(name: str, news: Sequence[Dict[str, Any]]) -> int:
    normalized_name = "".join(name.lower().split())
    count = 0
    for article in news:
        related = [str(item).strip() for item in article.get("related_festivals") or []]
        title = "".join(str(article.get("title") or "").lower().split())
        if name in related or (normalized_name and normalized_name in title):
            count += 1
    return count


def _completeness(festival: Dict[str, Any]) -> int:
    checks = (
        bool(festival.get("start_date") and festival.get("end_date")),
        bool(festival.get("venue") or festival.get("address")),
        bool(festival.get("organizer")),
        bool(festival.get("description")),
    )
    return sum(checks)


def rank_festival_recommendations(
    festivals: Sequence[Dict[str, Any]],
    news: Sequence[Dict[str, Any]],
    profile: Dict[str, Any],
) -> Dict[str, List[Dict[str, Any]]]:
    definitions = {item["id"]: item for item in default_persona_definitions()}
    ranking = profile.get("ranking") or []
    weights = {item["persona_id"]: 5 - int(item["rank"]) for item in ranking}
    if not weights:
        weights = {"boost": 4, "buddy": 3, "lumi": 2, "safe": 1}

    scored = []
    for source_index, festival in enumerate(festivals):
        text = " ".join(
            str(festival.get(key) or "").lower()
            for key in ("name", "description", "venue", "address", "organizer", "scale")
        )
        signals = {
            persona_id: sum(1 for keyword in keywords if keyword in text)
            for persona_id, keywords in PERSONA_KEYWORDS.items()
        }
        dominant_persona = max(
            weights,
            key=lambda persona_id: (signals.get(persona_id, 0) * weights[persona_id], weights[persona_id]),
        )
        completeness = _completeness(festival)
        related_news = _related_news_count(str(festival.get("name") or ""), news)
        weighted_fit = sum(signals.get(persona_id, 0) * weight for persona_id, weight in weights.items())
        score = completeness + related_news * 2 + weighted_fit
        scored.append(
            {
                "festival": dict(festival),
                "score": score,
                "persona_id": dominant_persona,
                "persona_title": definitions[dominant_persona]["title"],
                "related_news_count": related_news,
                "completeness": completeness,
                "keyword_signals": signals.get(dominant_persona, 0),
                "source_index": source_index,
            }
        )

    scored.sort(key=lambda item: (-item["score"], item["source_index"]))
    for index, item in enumerate(scored):
        item["rank"] = index + 1
        item["reason"] = (
            f"등록 정보 {item['completeness']}/4 · 관련 기사 {item['related_news_count']}건 · "
            f"{item['persona_title']} 관점 키워드 {item['keyword_signals']}개"
        )
    return {"recommended": scored[:4], "other_results": scored[4:]}
