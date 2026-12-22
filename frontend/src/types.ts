export interface MovieEvent {
  id: string;
  theater: 'CGV' | 'MEGABOX' | 'LOTTECINEMA';
  title: string;
  startDate: string;
  url: string;
  imageUrl: string;
  category: string;
  timeUnknown?: boolean;
}

export type TheaterFilter = 'ALL' | 'CGV' | 'MEGABOX' | 'LOTTECINEMA';

export type SortMode = 'time' | 'today' | 'movie' | 'calendar';

export const THEATER_LABELS = {
  CGV: 'CGV',
  MEGABOX: '메가박스',
  LOTTECINEMA: '롯데시네마',
};
