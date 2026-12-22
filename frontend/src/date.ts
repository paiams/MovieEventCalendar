import type { MovieEvent } from './types';

// 수집기의 startDate는 오프셋 없는 KST 'YYYY-MM-DD HH:mm:ss'다.
export const parseEventDate = (value: string) =>
  new Date(`${value.replace(' ', 'T')}+09:00`);

export const eventStartTime = (event: MovieEvent) =>
  parseEventDate(event.startDate).getTime();

export const eventDay = (event: MovieEvent) => event.startDate.slice(0, 10);
export const eventTime = (event: MovieEvent) =>
  event.timeUnknown ? '시간 미확인' : event.startDate.slice(11, 16);

export function kstTimestamp(time: number) {
  return new Date(time + 9 * 60 * 60 * 1000).toISOString().slice(0, 16).replace('T', ' ');
}

export const kstDay = (time: number) => kstTimestamp(time).slice(0, 10);

export function formatEventDate(event: MovieEvent) {
  const day = new Date(eventDay(event));
  const weekday = '일월화수목금토'[day.getUTCDay()];
  return `${day.getUTCMonth() + 1}/${day.getUTCDate()}(${weekday}) ${eventTime(event)}`;
}

export function isPast(event: MovieEvent, now: number) {
  return event.timeUnknown ? eventDay(event) < kstDay(now) : eventStartTime(event) <= now;
}

export function countdown(event: MovieEvent, now: number) {
  if (event.timeUnknown) return null;
  const seconds = Math.ceil((eventStartTime(event) - now) / 1000);
  if (!(seconds > 0)) return null;

  const days = Math.floor(seconds / 86400);
  const hours = Math.floor(seconds / 3600) % 24;
  const minutes = Math.floor(seconds / 60) % 60;
  return [
    days && `${days}일`,
    seconds >= 3600 && `${hours}시간`,
    seconds >= 60 && `${minutes}분`,
    `${seconds % 60}초 후`,
  ].filter(Boolean).join(' ');
}
