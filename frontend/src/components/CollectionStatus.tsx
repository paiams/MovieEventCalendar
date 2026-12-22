import { useEffect, useState } from 'react';
import { THEATER_LABELS, type MovieEvent } from '../types';
import { theaterStatus } from '../status';

const theaters = Object.keys(THEATER_LABELS) as MovieEvent['theater'][];
const colors: Record<string, string> = {
  정상: 'text-emerald-300', 실패: 'text-red-300', 지연: 'text-amber-300', '상태 없음': 'text-gray-400',
};

export default function CollectionStatus({ now }: { now: number }) {
  const [data, setData] = useState<unknown>();

  useEffect(() => {
    const controller = new AbortController();
    fetch(`${import.meta.env.BASE_URL}data/status.json`, { signal: controller.signal })
      .then((response) => response.ok ? response.json() : null)
      .then(setData)
      .catch(() => { if (!controller.signal.aborted) setData(null); });
    return () => controller.abort();
  }, []);

  const rows = theaters.map(theater => ({ theater, ...theaterStatus(data, theater, now) }));
  const summary = Object.keys(colors).map(label => {
    const count = rows.filter(row => row.label === label).length;
    return count > 0 && <span key={label} className={colors[label]}>{label} {count}</span>;
  });

  return (
    <details className="group border-b border-white/10 text-sm text-gray-300">
      <summary className="flex min-h-11 cursor-pointer list-none items-center gap-2 text-xs hover:text-white sm:text-sm">
        <span className="mr-auto font-medium">수집 상태 (KST)</span>
        {data === undefined ? '확인 중…' : summary}
        <span aria-hidden="true" className="group-open:rotate-180">▼</span>
      </summary>
      <ul className="grid gap-2 pb-3 lg:grid-cols-3">
        {rows.map(({ theater, label, lastSuccess }) => (
          <li key={theater} className="grid grid-cols-[1fr_auto] items-center gap-x-2 gap-y-1 rounded-lg bg-white/5 px-3 py-2 min-[380px]:grid-cols-[1fr_auto_auto] lg:grid-cols-[1fr_auto]">
            <strong>{THEATER_LABELS[theater]}</strong>
            <span className={colors[label]}>{data === undefined ? '확인 중…' : label}</span>
            <span className="col-span-full text-xs text-gray-300 tabular-nums min-[380px]:col-span-1 lg:col-span-full">마지막 성공 {lastSuccess ?? '기록 없음'}</span>
          </li>
        ))}
      </ul>
      <p className="pb-3 text-xs break-keep text-gray-400">마지막 확인 또는 성공 후 4시간부터 지연으로 표시합니다.</p>
    </details>
  );
}
