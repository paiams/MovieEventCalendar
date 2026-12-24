import os
import re
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from sqlite3 import Error as SQLiteError

from requests_cache import CachedResponse, SQLiteCache

from bs4 import BeautifulSoup
from requests.exceptions import RequestException

from crawlers.models import MovieEvent
from crawlers.network import create_retry_session

LIST_TIMEOUT = (30, 15)
DETAIL_TIMEOUT = 5


def extract_event_items(html):
    soup = BeautifulSoup(html, "html.parser")
    event_list = soup.select_one(".event-list")
    if event_list is None:
        raise RuntimeError("목록 응답에서 event-list를 찾을 수 없습니다.")
    return event_list.select(".item")


def extract_start_date(html):
    soup = BeautifulSoup(html, "html.parser")
    for tag in soup.select("script, style"):
        tag.decompose()
    match = re.search(
        r"기간\s*(\d{4})\s*\.\s*(\d{1,2})\s*\.\s*(\d{1,2})"
        r"\s*\.?\s*(?:\([월화수목금토일]\)\s*)?(\d{1,2})\s*:\s*(\d{2})",
        soup.get_text(" ", strip=True),
    )
    if not match:
        raise ValueError("상세 페이지에서 시작 시간을 찾을 수 없습니다.")
    return datetime(*map(int, match.groups())).strftime("%Y-%m-%d %H:%M:%S")


@contextmanager
def detail_cache(path):
    cache = None
    if path:
        try:
            cache = SQLiteCache(str(path), serializer='json')
            cache.delete(expired=True, vacuum=False)
        except (OSError, SQLiteError) as exc:
            print(f'::warning::상세 캐시 초기화 실패: {exc}')
            if cache is not None:
                cache.close()
            cache = None
    try:
        yield cache
    finally:
        if cache is not None:
            cache.close()


def detail_start(session, cache, url, headers, listing):
    # Store only a validated timestamp, never response headers, cookies or HTML.
    key = f'{url}|{listing}'
    if cache is not None:
        try:
            hit = cache.get_response(key)
            if hit is not None and not hit.is_expired:
                value = hit.content.decode('ascii')
                datetime.strptime(value, '%Y-%m-%d %H:%M:%S')
                return value
        except (ValueError, SQLiteError, OSError) as exc:
            print(f'::warning::상세 캐시 읽기 실패: {exc}')
    if "Authorization" in headers:
        response = session.get(url, headers=headers, timeout=(5, 25), allow_redirects=False)
    else:
        response = session.get(url, headers=headers, timeout=DETAIL_TIMEOUT)
    response.raise_for_status()
    value = extract_start_date(response.text)
    if cache is not None and response.status_code == 200:
        policy = response.headers.get('Cache-Control', '').lower()
        if not any(token in policy for token in ('no-store', 'no-cache', 'private', 'max-age')):
            try:
                cache.responses[key] = CachedResponse(
                    content=value.encode('ascii'), status_code=200, url=url,
                    expires=datetime.now(timezone.utc) + timedelta(hours=6),
                )
            except (SQLiteError, OSError) as exc:
                print(f'::warning::상세 캐시 저장 실패: {exc}')
    return value


def get_megabox_zero_tickets(previous_events=(), cache_path=None):
    """메가박스 빵원티켓만 수집합니다."""
    url = "https://m.megabox.co.kr/on/oh/ohe/Event/eventMngDiv.do"

    payload = {
        "currentPage": "1",
        # shortcut: 100건 단일 요청, 동시 진행 이벤트가 이를 넘으면 페이지네이션한다.
        "recordCountPerPage": "100",
        "eventTitle": "빵원",
        "eventStatCd": "ONG",
        "orderReqCd": "ONGlist",
    }

    headers = {
        "User-Agent": "Mozilla/5.0 (Linux; Android 10; SM-G981B) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/80.0.3987.162 Mobile Safari/537.36"
    }

    results = []
    previous_by_id = {event.id: event for event in previous_events}
    failed_details = 0
    with create_retry_session() as session, detail_cache(cache_path) as cache:
        try:
            # 1. 목록 페이지 조회
            worker = os.getenv('MEGA_WORKER_URL', '').rstrip('/')
            seen = set()
            if worker:
                if not re.fullmatch(r'https://[a-z0-9-]+\.[a-z0-9-]+\.workers\.dev', worker):
                    raise ValueError('Invalid Worker origin')
                headers = {'Authorization': 'Bearer ' + os.environ['MEGA_KEY']}
                response = session.get(worker + '/list', headers=headers, timeout=LIST_TIMEOUT, allow_redirects=False)
            else:
                response = session.post(url, data=payload, headers=headers, timeout=LIST_TIMEOUT)
            response.raise_for_status()

            items = extract_event_items(response.text)

            for item in items:
                a_tag = item.find("a")
                title_tag = item.select_one(".title")
                if not a_tag or not title_tag:
                    continue

                onclick_text = a_tag.get("onclick", "")
                match = re.search(r"fn_eventDetail\('(\d+)'", onclick_text)
                event_id = match.group(1) if match else None
                if not event_id or event_id in seen:
                    continue

                raw_title = title_tag.text.strip()
                if '빵원티켓' not in raw_title or '굿즈' in raw_title:
                    continue
                seen.add(event_id)
                category = '빵원티켓'
                title_match = re.search(r"\[(.*?)\]", raw_title)
                clean_title = (
                    title_match.group(1).strip()
                    if title_match else raw_title
                )

                img_tag = item.select_one("img")
                img_url = img_tag.get("data-src", "") if img_tag else ""
                detail_url = f"https://megabox.co.kr/event/detail?eventNo={event_id}"

                # 2. 상세 페이지에서 정확한 시작 시간을 파싱합니다.
                try:
                    source = f'{worker}/detail/{event_id}' if worker else detail_url
                    start_date = detail_start(session, cache, source, headers, item.get_text(strip=True))
                except (RequestException, ValueError) as error:
                    if getattr(getattr(error, "response", None), "status_code", None) in (403, 429):
                        raise
                    failed_details += 1
                    previous = previous_by_id.get(f"mega-{event_id}")
                    if previous is not None:
                        results.append(previous)
                    action = "이전 데이터 유지" if previous is not None else "항목 건너뜀"
                    print(f"::warning::[Megabox] {event_id}: {error} ({action})")
                    continue

                results.append(
                    MovieEvent(
                        id=f"mega-{event_id}",
                        theater="MEGABOX",
                        title=clean_title,
                        startDate=start_date,
                        url=detail_url,
                        imageUrl=img_url,
                        category=category,
                    )
                )

            if failed_details and not results:
                raise RuntimeError("모든 빵원 이벤트 상세 조회에 실패했습니다.")

        except Exception as error:
            print(f"[Megabox] 빵원 이벤트 크롤링 중 오류 발생: {error}")
            raise RuntimeError("메가박스 크롤링에 실패했습니다.") from error

    return results