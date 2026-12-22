import { useState, useMemo } from 'react';
import { THEATER_LABELS, type MovieEvent } from '../types';
import { eventDay, eventTime } from '../date';

interface CalendarViewProps {
  events: MovieEvent[];
  today: string;
}

const THEATER_COLORS = {
  CGV: 'bg-red-500/20 text-red-400 border-red-500/30',
  MEGABOX: 'bg-indigo-500/20 text-indigo-400 border-indigo-500/30',
  LOTTECINEMA: 'bg-pink-500/20 text-pink-400 border-pink-500/30',
};

const CalendarView = ({ events, today }: CalendarViewProps) => {
  // 선택하지 않은 상태에서는 KST 자정을 지나도 오늘을 따라간다.
  const [selection, setSelection] = useState<string | null>(null);
  const selected = selection ?? today;
  const [year, month, day] = selected.split('-').map(Number);
  const firstWeekday = new Date(Date.UTC(year, month - 1, 1)).getUTCDay();
  const totalDays = new Date(Date.UTC(year, month, 0)).getUTCDate();

  const eventsByDate = useMemo(() => {
    const grouped: Record<string, MovieEvent[]> = {};
    for (const event of events) {
      (grouped[eventDay(event)] ??= []).push(event);
    }
    return grouped;
  }, [events]);
  const selectedEvents = eventsByDate[selected] ?? [];

  function changeMonth(offset: number) {
    const first = new Date(Date.UTC(year, month - 1 + offset, 1)).toISOString().slice(0, 10);
    const monthKey = first.slice(0, 7);
    const firstEvent = events.find(event => eventDay(event).startsWith(monthKey));
    setSelection(firstEvent ? eventDay(firstEvent) : first);
  }

  return (
    <div className="rounded-2xl border border-white/10 bg-white/5 p-2 sm:p-6 backdrop-blur-xl">
      {/* 달력 헤더 */}
      <div className="mb-3 flex items-center justify-between gap-1 sm:mb-6">
        <h3 className="pl-1 text-base font-bold text-white sm:text-xl">{year}년 {month}월</h3>
        <div className="flex items-center gap-2">
          <button
            onClick={() => setSelection(null)}
            className="min-h-11 rounded-xl border border-white/10 bg-white/5 px-2 py-2 sm:px-4 text-sm font-medium text-gray-300 hover:bg-white/10 hover:text-white transition-all active:scale-95"
          >
            오늘
          </button>
          <div className="flex items-center gap-1 rounded-xl border border-white/10 bg-white/5 p-1">
            <button
              onClick={() => changeMonth(-1)}
              className="group flex min-h-11 min-w-11 items-center justify-center gap-1.5 rounded-lg px-2 py-1.5 sm:px-3 text-sm font-medium text-gray-400 hover:bg-white/10 hover:text-white transition-all"
              aria-label="이전 달"
            >
              <svg className="h-4 w-4 transition-transform group-hover:-translate-x-0.5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M15 19l-7-7 7-7" />
              </svg>
              <span className="hidden sm:inline">이전</span>
            </button>
            <div className="h-4 w-px bg-white/10" />
            <button
              onClick={() => changeMonth(1)}
              className="group flex min-h-11 min-w-11 items-center justify-center gap-1.5 rounded-lg px-2 py-1.5 sm:px-3 text-sm font-medium text-gray-400 hover:bg-white/10 hover:text-white transition-all"
              aria-label="다음 달"
            >
              <span className="hidden sm:inline">다음</span>
              <svg className="h-4 w-4 transition-transform group-hover:translate-x-0.5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 5l7 7-7 7" />
              </svg>
            </button>
          </div>
        </div>
      </div>

      <div className="grid grid-cols-7 gap-x-0.5 gap-y-1 text-center sm:gap-2">
        {['일', '월', '화', '수', '목', '금', '토'].map(label => (
          <div key={label} className="py-1 text-sm font-semibold text-gray-400">{label}</div>
        ))}
        {Array.from({ length: totalDays }, (_, index) => {
          const date = `${selected.slice(0, 8)}${String(index + 1).padStart(2, '0')}`;
          const dayEvents = eventsByDate[date] ?? [];
          const isToday = date === today;
          return (
            <div
              key={date}
              style={index === 0 ? { gridColumnStart: firstWeekday + 1 } : undefined}
              className={`flex min-w-0 flex-col rounded-lg border lg:h-[140px] lg:gap-1 lg:p-2 ${
                isToday ? 'border-purple-400 bg-purple-500/10' : 'border-white/5 bg-white/5'
              }`}
            >
              <button
                aria-label={`${month}월 ${index + 1}일 일정 ${dayEvents.length}건`}
                aria-current={isToday ? 'date' : undefined}
                aria-pressed={date === selected}
                onClick={() => setSelection(date)}
                className="flex min-h-11 flex-col items-center justify-center rounded-lg text-sm hover:bg-white/10 aria-pressed:bg-purple-500/40 lg:hidden"
              >
                {index + 1}
                {dayEvents.length > 0 && <span className="text-xs font-bold text-emerald-300">{dayEvents.length}건</span>}
              </button>
              <div className="hidden justify-between text-xs font-semibold text-gray-300 lg:flex">
                {index + 1}
                {dayEvents.length > 0 && <span>{dayEvents.length}건</span>}
              </div>
              <div className="custom-scrollbar hidden flex-1 flex-col gap-1 overflow-y-auto lg:flex">
                {dayEvents.map(event => (
                  <a
                    key={`${event.id}-${event.startDate}`}
                    href={event.url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className={`shrink-0 truncate rounded border px-1 py-0.5 text-left text-xs hover:brightness-125 ${THEATER_COLORS[event.theater]}`}
                    title={`${eventTime(event)} | ${THEATER_LABELS[event.theater]} | ${event.title}`}
                  >
                    {eventTime(event)} {event.title}
                  </a>
                ))}
              </div>
            </div>
          );
        })}
      </div>

      <section className="mt-4 px-1 pb-2 lg:hidden" aria-live="polite">
        <h3 className="mb-2 font-bold">{month}월 {day}일 일정</h3>
        {selectedEvents.length === 0 && <p className="text-sm text-gray-400">등록된 일정이 없습니다.</p>}
        {selectedEvents.map(event => (
          <a
            key={`${event.id}-${event.startDate}`}
            href={event.url}
            target="_blank"
            rel="noopener noreferrer"
            className="flex min-h-11 flex-wrap items-center gap-2 border-t border-white/10 py-2 text-sm hover:bg-white/5"
          >
            <span className="tabular-nums">{eventTime(event)}</span>
            <span className={`rounded border px-1 ${THEATER_COLORS[event.theater]}`}>{THEATER_LABELS[event.theater]}</span>
            <span className="min-w-24 flex-1 wrap-anywhere">{event.title} ↗</span>
          </a>
        ))}
      </section>
    </div>
  );
};

export default CalendarView;
