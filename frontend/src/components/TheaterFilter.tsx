import { THEATER_LABELS, type TheaterFilter as TheaterFilterType } from '../types';

const FILTERS: { value: TheaterFilterType; label: string; color: string; activeColor: string }[] = [
  { value: 'ALL', label: '전체', color: 'text-gray-400 hover:text-white', activeColor: 'bg-white/15 text-white' },
  { value: 'CGV', label: THEATER_LABELS.CGV, color: 'text-gray-400 hover:text-red-400', activeColor: 'bg-red-500/20 text-red-300 border-red-500/30' },
  { value: 'MEGABOX', label: THEATER_LABELS.MEGABOX, color: 'text-gray-400 hover:text-purple-400', activeColor: 'bg-purple-500/20 text-purple-300 border-purple-500/30' },
  { value: 'LOTTECINEMA', label: THEATER_LABELS.LOTTECINEMA, color: 'text-gray-400 hover:text-sky-400', activeColor: 'bg-sky-500/20 text-sky-300 border-sky-500/30' },
];

interface TheaterFilterProps {
  current: TheaterFilterType;
  onChange: (filter: TheaterFilterType) => void;
  counts: Record<TheaterFilterType, number>;
}

export default function TheaterFilter({ current, onChange, counts }: TheaterFilterProps) {
  return (
    <div role="group" aria-label="영화관 선택" className="grid grid-cols-[3fr_3fr_4fr_5fr] gap-1 sm:flex sm:gap-2">
      {FILTERS.map((f) => (
        <button
          key={f.value}
          aria-pressed={current === f.value}
          onClick={() => onChange(f.value)}
          className={`inline-flex min-h-11 flex-col items-center justify-center whitespace-nowrap rounded-xl border border-transparent py-1 text-sm sm:flex-row sm:gap-1.5 sm:rounded-full sm:px-4 sm:py-2 font-medium transition-all duration-200 active:scale-95 ${
            current === f.value ? f.activeColor + ' border' : f.color + ' hover:bg-white/5'
          }`}
        >
          {f.label}
          <span className={`text-xs ${current === f.value ? 'opacity-80' : 'text-gray-400'}`}>
            {counts[f.value]}
          </span>
        </button>
      ))}
    </div>
  );
}
