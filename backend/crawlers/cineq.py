"""씨네Q 전체 이벤트 목록(https://www.cineq.co.kr/Event/List?eventSort=-1)."""

from datetime import datetime

from crawlers.network import create_retry_session

EVENT_URL = "https://www.cineq.co.kr/Event"
MAX_PAGES = 8  # 더보기 한 번에 12건. 종료 행사 뒤에도 진행 중인 행사가 섞인다.


def _classify(title):
    label = "".join(title.upper().split())
    if "굿즈" in label:
        return None
    if "무비0원딜" in label:
        return "coupon", "무비0원딜"
    if any(name in label for name in ("유플투쁠혜택", "알닷클럽혜택")):
        return "coupon", "제휴쿠폰"
    if "할인쿠폰" in label or "관람쿠폰" in label:
        return "coupon", "할인쿠폰"
    return None


def _listings(session):
    cursor = 0
    for _ in range(MAX_PAGES):
        response = session.post(
            f"{EVENT_URL}/MoreList", data={"eventId": cursor, "eventSort": -1},
            timeout=6, allow_redirects=False,
        )
        response.raise_for_status()
        rows = response.json()
        if not isinstance(rows, list) or any(
            not isinstance(row, dict)
            or not isinstance(row.get("EventId"), int)
            or row["EventId"] <= 0
            or row.get("Status") not in ("0", "1")
            or not isinstance(row.get("Title"), str)
            for row in rows
        ):
            raise RuntimeError("씨네Q 이벤트 목록 형식이 올바르지 않습니다.")
        if not rows:
            break
        next_cursor = rows[-1]["EventId"]
        if cursor and next_cursor >= cursor:
            break
        yield from rows
        cursor = next_cursor


def _period(duration):
    start_text, _, end_text = duration.partition("~")
    start = datetime.strptime(start_text.strip(), "%Y.%m.%d")
    end = datetime.strptime(end_text.strip(), "%Y.%m.%d") if end_text.strip() else None
    if end and end < start:
        raise ValueError("종료일이 시작일보다 빠릅니다.")
    # 목록의 기간은 국내 날짜만 제공한다. 자정은 직렬화용이며 발급 시각이 아니다.
    period = {"startDate": start.isoformat(" "), "timeUnknown": True}
    if end:
        period["endDate"] = end.date().isoformat()
    return period


def crawl() -> list[dict]:
    events = {}
    deals = set()
    invalid_period = False
    with create_retry_session() as session:
        for item in _listings(session):
            event_id = item["EventId"]
            if item["Status"] != "1" or event_id in events:
                continue
            title = item["Title"].strip()
            classification = _classify(title)
            if not classification:
                continue
            kind, category = classification
            # 동일 회차에 공지와 쿠폰 다운로드 글을 함께 게시하면 최신 글만 남긴다.
            if category == "무비0원딜":
                deal = (title, item["Duration"])
                if deal in deals:
                    continue
                deals.add(deal)
            try:
                period = _period(item["Duration"] or "")
            except ValueError as error:
                invalid_period = True
                print(f"::warning::[CINEQ] {event_id}: 기간 오류 ({error})")
                continue
            image = item.get("Thumb") or ""
            events[event_id] = {
                "id": f"cineq-{event_id}", "theater": "CINEQ", "title": title,
                "kind": kind, "category": category,
                **period,
                "url": f"{EVENT_URL}/Info?eventId={event_id}&eventSort=-1",
                "imageUrl": image if image.startswith("https://file.cineq.co.kr/") else "",
            }
    if invalid_period and not events:
        raise RuntimeError("씨네Q 이벤트 기간을 확인할 수 없습니다.")
    return list(events.values())