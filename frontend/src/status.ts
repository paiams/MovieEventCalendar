import { kstTimestamp } from './date.ts';
import type { MovieEvent } from './types';

// 2시간 주기의 수집이 두 번 누락되면 지연으로 본다.
const STALE_AFTER = 4 * 60 * 60 * 1000;

function timestamp(value: unknown) {
  if (typeof value !== 'string' || !/(?:Z|[+-]\d{2}:?\d{2})$/.test(value)) return null;
  const time = Date.parse(value);
  return Number.isFinite(time) ? time : null;
}

export function theaterStatus(data: unknown, theater: MovieEvent['theater'], now: number) {
  const missing = { label: '상태 없음', lastSuccess: null };
  if (!data || typeof data !== 'object' || !('checkedAt' in data) || !('theaters' in data)) return missing;
  const checked = timestamp(data.checkedAt);
  if (checked === null || !data.theaters || typeof data.theaters !== 'object') return missing;

  const entry = (data.theaters as Record<string, unknown>)[theater];
  if (!entry || typeof entry !== 'object' || !('ok' in entry) || typeof entry.ok !== 'boolean') return missing;
  const success = 'lastSuccessAt' in entry ? timestamp(entry.lastSuccessAt) : null;
  const lastSuccess = success === null ? null : kstTimestamp(success);
  if (!entry.ok) return { label: '실패', lastSuccess };
  if (success === null) return missing;
  const delayed = now - Math.min(checked, success) >= STALE_AFTER;
  return { label: delayed ? '지연' : '정상', lastSuccess };
}
