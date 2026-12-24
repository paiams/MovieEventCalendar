"""Read-only check of fresh collector output, independent of publication and history."""

import os
import re
from contextlib import redirect_stderr, redirect_stdout
from datetime import datetime
from io import StringIO

from crawlers import cineq, lottecinema, megabox
from crawlers.network import direct_source


EXPECTED_ENV = {
    'GITHUB_ACTIONS': 'true',
    'GITHUB_REPOSITORY': 'paiams/MovieEventCalendar',
    'GITHUB_REF': 'refs/heads/fix/direct-coupons-check-1224',
    'GITHUB_EVENT_NAME': 'push',
    'RUNNER_ENVIRONMENT': 'github-hosted',
}


def verify(name, theater, pattern, rows):
    seen = set()
    samples = []

    for event in rows:
        row = event if isinstance(event, dict) else event.to_dict()
        if any(row.get(key) for key in ('cached', 'from_cache', 'fromCache', 'isCached', 'fallback', 'stale')):
            raise ValueError('cached')
        event_id = row['id']
        if row['theater'] != theater or not re.fullmatch(pattern, event_id) or event_id in seen:
            raise ValueError('invalid or duplicate ID')
        if not row['title'].strip() or row.get('kind', 'coupon') != 'coupon':
            raise ValueError('invalid coupon')
        date_only = row.get('timeUnknown', False)
        if not isinstance(date_only, bool) or (name != 'CGV' and date_only != (name == 'CINEQ')):
            raise ValueError('unexpected time precision')
        start = datetime.strptime(row['startDate'], '%Y-%m-%d %H:%M:%S')
        stamp = start.date().isoformat() + ' date-only' if date_only else start.isoformat()
        seen.add(event_id)
        if len(samples) < 3:
            samples.append(f'{event_id}@{stamp}')
    if not seen:
        raise ValueError('empty')
    return f'CHECK {name} rows={len(seen)} unique={len(seen)} samples={",".join(samples)}'


def direct_megabox():
    if os.getenv('MEGA_WORKER_URL'):
        raise ValueError('direct requests only')
    return megabox.get_megabox_zero_tickets(previous_events=(), cache_path=None)


def main():
    if any(os.getenv(key) != value for key, value in EXPECTED_ENV.items()):
        print('Direct check blocked outside the approved Actions push')
        return 1
    print('CHECK CGV unavailable=robots-disallow')
    sources = [
        ('LOTTE', 'LOTTECINEMA', r'lotte-[0-9]+-[0-9]+', lottecinema.get_lottecinema_moviesadagu),
        ('CINEQ', 'CINEQ', r'cineq-[0-9]+', cineq.crawl),
        ('MEGABOX', 'MEGABOX', r'mega-[0-9]+', direct_megabox),
    ]
    failed = ['CGV']
    for name, theater, pattern, collect in sources:
        try:
            # Collector diagnostics and exception messages may contain request URLs.
            diagnostics = StringIO()
            with direct_source(name), redirect_stdout(diagnostics), redirect_stderr(diagnostics):
                rows = collect()
                summary = verify(name, theater, pattern, rows)
            # With caches off, each CINEQ/Megabox warning represents a skipped row.
            missing = sum(line.startswith('::warning::') for line in diagnostics.getvalue().splitlines())
            if missing:
                print(f'CHECK {name} failure=partial attempted={len(rows) + missing} missing={missing}')
                failed.append(name)
                continue
            print(summary)
        except Exception as exc:
            cause = exc.__cause__ or exc
            status = getattr(getattr(cause, 'response', None), 'status_code', None)
            code = status if isinstance(status, int) else '-'
            print(f'CHECK {name} failure={type(cause).__name__} http={code}')
            failed.append(name)
    if failed:
        print('Unverified sources: ' + ', '.join(failed))
        return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
