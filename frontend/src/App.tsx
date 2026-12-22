import { useState, useEffect, useMemo, useRef } from 'react';
import EventCard from './components/EventCard';
import TheaterFilter from './components/TheaterFilter';
import type { MovieEvent, TheaterFilter as TheaterFilterType, SortMode } from './types';
import CalendarView from './components/CalendarView';
import CollectionStatus from './components/CollectionStatus';
import { eventDay, eventStartTime, isPast, kstDay } from './date';

const SORT_OPTIONS: { value: SortMode; label: string }[] = [
  { value: 'time', label: '시간순' },
  { value: 'today', label: '오늘 일정' },
  { value: 'movie', label: '영화별' },
  { value: 'calendar', label: '달력' },
];

function App() {
  const [events, setEvents] = useState<MovieEvent[]>([]);
  const [filter, setFilter] = useState<TheaterFilterType>('ALL');
  const [sortMode, setSortMode] = useState<SortMode>('time');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [now, setNow] = useState(Date.now);
  const today = kstDay(now);
  const navigationStart = useRef<HTMLDivElement>(null);
  const [icsCopied, setIcsCopied] = useState(false);

  // 정초에 맞추고, 백그라운드 탭에서 돌아올 때에도 실제 시각으로 동기화한다.
  useEffect(() => {
    let timer: number;
    function tick() {
      window.clearTimeout(timer);
      const time = Date.now();
      setNow(time);
      timer = window.setTimeout(tick, 1000 - time % 1000);
    }
    timer = window.setTimeout(tick, 1000 - Date.now() % 1000);
    document.addEventListener('visibilitychange', tick);
    return () => {
      window.clearTimeout(timer);
      document.removeEventListener('visibilitychange', tick);
    };
  }, []);

  useEffect(() => {
    fetch(`${import.meta.env.BASE_URL}data/events.json`)
      .then((res) => {
        if (!res.ok) throw new Error('데이터를 불러올 수 없습니다.');
        return res.json();
      })
      .then((data: MovieEvent[]) => {
        setEvents(data);
      })
      .catch((err) => {
        setError(err.message);
      })
      .finally(() => setLoading(false));
  }, []);

  const counts = useMemo(() => {
    const c: Record<TheaterFilterType, number> = { ALL: events.length, CGV: 0, MEGABOX: 0, LOTTECINEMA: 0 };
    events.forEach((e) => c[e.theater]++);
    return c;
  }, [events]);

  const filtered = useMemo(() => {
    if (filter === 'ALL') return events;
    return events.filter((e) => e.theater === filter);
  }, [events, filter]);

  const timeline = useMemo(() => {
    const events = sortMode === 'today' ? filtered.filter(e => eventDay(e) === today) : [...filtered];
    // 날짜만 확인된 일정은 자정 대신 같은 날 시각이 확정된 일정 뒤에 배치한다.
    return events.sort((a, b) =>
      eventDay(a).localeCompare(eventDay(b)) ||
      Number(!!a.timeUnknown) - Number(!!b.timeUnknown) ||
      eventStartTime(a) - eventStartTime(b),
    );
  }, [filtered, sortMode, today]);

  const upcoming: MovieEvent[] = [];
  const past: MovieEvent[] = [];
  for (const event of timeline) {
    if (isPast(event, now)) past.push(event);
    else upcoming.push(event);
  }
  past.reverse();

  function showListStart() {
    const anchor = navigationStart.current;
    if (anchor && anchor.getBoundingClientRect().top < 0) anchor.scrollIntoView();
  }

  // 영화별 그룹핑
  const groupedByMovie = useMemo(() => {
    const groups = new Map<string, MovieEvent[]>();
    filtered.forEach((e) => {
      const list = groups.get(e.title) || [];
      list.push(e);
      groups.set(e.title, list);
    });
    // 그룹 내 이벤트를 최신순으로 정렬하고, 그룹 간 정렬도 가장 최신 이벤트 기준으로 내림차순 정렬
    return Array.from(groups.entries())
      .map(([title, events]) => {
        const sortedEvents = [...events].sort((a, b) => eventStartTime(b) - eventStartTime(a));
        return [title, sortedEvents] as [string, MovieEvent[]];
      })
      .sort(([, a], [, b]) => {
        return eventStartTime(b[0]) - eventStartTime(a[0]);
      });
  }, [filtered]);

  // ICS 구독 URL (현재 호스트 기준)
  const icsUrl = `${window.location.origin}${import.meta.env.BASE_URL}data/events.ics`;

  const handleCopyIcs = async () => {
    try {
      await navigator.clipboard.writeText(icsUrl);
      setIcsCopied(true);
      setTimeout(() => setIcsCopied(false), 2000);
    } catch {
      // fallback
      const input = document.createElement('input');
      input.value = icsUrl;
      document.body.appendChild(input);
      input.select();
      document.execCommand('copy');
      document.body.removeChild(input);
      setIcsCopied(true);
      setTimeout(() => setIcsCopied(false), 2000);
    }
  };

  return (
    <div className="min-h-screen bg-gray-950 text-white">
      {/* 배경 효과 */}
      <div className="fixed inset-0 -z-10">
        <div className="absolute top-0 left-1/4 h-96 w-96 rounded-full bg-purple-500/5 blur-3xl" />
        <div className="absolute bottom-0 right-1/4 h-96 w-96 rounded-full bg-sky-500/5 blur-3xl" />
        <div className="absolute top-1/2 left-1/2 h-96 w-96 -translate-x-1/2 -translate-y-1/2 rounded-full bg-red-500/5 blur-3xl" />
      </div>

      {/* 헤더 */}
      <header className="border-b border-white/5 backdrop-blur-xl">
        <div className="mx-auto max-w-6xl px-4 pt-3 sm:px-6 sm:pt-6 lg:px-8">
          <div className="flex flex-col gap-2 md:flex-row md:items-center md:justify-between">
            <div className="flex flex-col gap-1">
              <h1 className="text-xl font-extrabold tracking-tight sm:text-3xl">
                <span className="bg-gradient-to-r from-red-400 via-purple-400 to-sky-400 bg-clip-text text-transparent">
                  🎬 MovieEventCalendar
                </span>
              </h1>
              <p className="hidden text-sm text-gray-400 sm:block">
                CGV · 메가박스 · 롯데시네마 선착순 할인 이벤트 한눈에
              </p>
            </div>

            {/* ICS 구독 버튼 */}
            <div className="grid grid-cols-[auto_1fr] gap-2 sm:flex sm:items-center">
              <button
                onClick={handleCopyIcs}
                className="inline-flex min-h-11 items-center justify-center gap-1 whitespace-nowrap rounded-xl border border-white/10 bg-white/5 px-2 py-2 sm:gap-2 sm:px-4 text-sm font-medium text-gray-300 transition-all hover:bg-white/10 hover:text-white active:scale-95"
              >
                <svg className="h-4 w-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
                  <path strokeLinecap="round" strokeLinejoin="round" d="M8 7V3m8 4V3m-9 8h10M5 21h14a2 2 0 002-2V7a2 2 0 00-2-2H5a2 2 0 00-2 2v12a2 2 0 002 2z" />
                </svg>
                {icsCopied ? '✓ 복사됨!' : '구독 URL 복사'}
              </button>
              <a
                href="https://calendar.google.com/calendar/u/0/r/settings/addbyurl"
                target="_blank"
                rel="noopener noreferrer"
                className="inline-flex min-h-11 items-center justify-center gap-1 whitespace-nowrap rounded-xl border border-white/10 bg-white/5 px-2 py-2 sm:gap-2 sm:px-4 text-sm font-medium text-gray-300 transition-all hover:bg-white/10 hover:text-white active:scale-95"
                title="Google 캘린더에 등록"
              >
                <svg className="h-4 w-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
                  <path strokeLinecap="round" strokeLinejoin="round" d="M8 7V3m8 4V3m-9 8h10M5 21h14a2 2 0 002-2V7a2 2 0 00-2-2H5a2 2 0 00-2 2v12a2 2 0 002 2z" />
                </svg>
                Google 캘린더 등록
              </a>
            </div>
          </div>
          <CollectionStatus now={now} />
        </div>
      </header>

      {/* 메인 */}
      <main className="mx-auto max-w-6xl px-4 pb-8 sm:px-6 sm:pt-4 lg:px-8">
        {loading ? (
          <div className="flex flex-col items-center justify-center gap-3 py-32">
            <div className="h-8 w-8 animate-spin rounded-full border-2 border-gray-700 border-t-purple-400" />
            <p className="text-sm text-gray-500">이벤트 정보를 불러오는 중...</p>
          </div>
        ) : error ? (
          <div className="flex flex-col items-center justify-center gap-3 py-32">
            <span className="text-4xl">⚠️</span>
            <p className="text-sm text-gray-400">{error}</p>
          </div>
        ) : (
          <>
            <div ref={navigationStart} />
            <nav aria-label="일정 탐색" className="sticky top-0 z-10 mb-1 flex flex-col gap-1 bg-gray-950 py-1.5 sm:static sm:mb-6 sm:gap-3 lg:flex-row lg:items-center lg:justify-between">
              <TheaterFilter current={filter} onChange={value => { setFilter(value); showListStart(); }} counts={counts} />
              <div role="group" aria-label="보기 방식" className="grid grid-cols-[1fr_1.25fr_1fr_1fr] gap-1 rounded-xl border border-white/10 bg-white/5 p-1 sm:flex sm:w-fit">
                {SORT_OPTIONS.map((option) => (
                  <button
                    key={option.value}
                    aria-pressed={sortMode === option.value}
                    onClick={() => { setSortMode(option.value); showListStart(); }}
                    className={`min-h-11 whitespace-nowrap rounded-lg text-sm font-medium transition-colors sm:px-4 ${
                      sortMode === option.value
                        ? 'bg-white/15 text-white'
                        : 'text-gray-400 hover:text-white'
                    }`}
                  >
                    {option.label}
                  </button>
                ))}
              </div>
            </nav>

            {sortMode === 'today' && (
              <h2 className="mb-3 text-lg font-bold">
                오늘 일정 <span className="text-sm font-normal text-gray-400">{today} · KST · {timeline.length}건</span>
              </h2>
            )}
            {(sortMode === 'time' || sortMode === 'today') && [
              { title: '다가오는 이벤트', items: upcoming },
              { title: '지난 이벤트', items: past },
            ].map(({ title, items }) => items.length > 0 && (
              <section key={title} className="mb-10">
                <h2 className="mb-3 flex items-center gap-2 text-lg font-bold sm:mb-5">
                  <span className={`h-2 w-2 rounded-full ${items === upcoming ? 'bg-emerald-400' : 'bg-gray-500'}`} />
                  {title}
                  <span className="text-sm font-normal text-gray-400">({items.length})</span>
                </h2>
                <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
                  {items.map(event => (
                    <EventCard key={`${event.id}-${event.startDate}`} event={event} now={now} />
                  ))}
                </div>
              </section>
            ))}

            {/* 영화별 정렬 */}
            {sortMode === 'movie' && (
              <div className="space-y-10">
                {groupedByMovie.map(([title, movieEvents]) => (
                  <section key={title}>
                    <h2 className="mb-5 flex items-center gap-2 text-lg font-bold text-white">
                      🎬 {title}
                      <span className="text-sm font-normal text-gray-500">({movieEvents.length})</span>
                    </h2>
                    <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
                      {movieEvents.map((event) => (
                        <EventCard key={`${event.id}-${event.startDate}`} event={event} now={now} />
                      ))}
                    </div>
                  </section>
                ))}
              </div>
            )}

            {/* 달력 뷰 */}
            {sortMode === 'calendar' && (
              <CalendarView events={timeline} today={today} />
            )}

            {/* 데이터 없음 */}
            {timeline.length === 0 && (
              <div className="flex flex-col items-center justify-center gap-3 py-32">
                <span className="text-4xl">🔍</span>
                <p className="text-sm text-gray-400">
                  {sortMode === 'today' ? '오늘은 해당하는 일정이 없습니다.' : '해당 극장의 이벤트가 없습니다.'}
                </p>
              </div>
            )}
          </>
        )}
      </main>

      {/* 푸터 */}
      <footer className="border-t border-white/5 py-8">
        <p className="text-center text-xs text-gray-400">
          이벤트 정보는 각 극장 공식 사이트를 기반으로 자동 수집됩니다.
        </p>
      </footer>
    </div>
  );
}

export default App;
