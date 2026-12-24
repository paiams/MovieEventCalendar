import io
import os
import sys
import unittest
from contextlib import redirect_stdout, redirect_stderr
from pathlib import Path
from unittest.mock import patch

from crawlers.models import MovieEvent


class DirectCheckTests(unittest.TestCase):
    def test_push_gate(self):
        workflow = (Path(__file__).resolve().parents[2] / '.github/workflows/direct-check.yml').read_text(encoding='utf-8')
        self.assertIn('branches: [fix/direct-coupons-check-1224]', workflow)
        self.assertIn("contains(github.event.head_commit.message, '[live-coupons]')", workflow)
        self.assertIn('python -u check_direct.py', workflow)
        self.assertNotIn('RUN_DIRECT_COUPON_CHECK', workflow)
        self.assertNotIn('continue-on-error', workflow)
        self.assertNotIn('secrets.', workflow)


class CollectorTests(unittest.TestCase):
    def setUp(self):
        self.assertTrue(Path(__file__).resolve().parents[1].joinpath('check_direct.py').exists(), 'missing standalone checker')
        import check_direct
        self.check = check_direct.main
        env = patch.dict(os.environ, {
            'GITHUB_ACTIONS': 'true', 'GITHUB_REPOSITORY': 'paiams/MovieEventCalendar',
            'GITHUB_REF': 'refs/heads/fix/direct-coupons-check-1224', 'GITHUB_EVENT_NAME': 'push',
            'RUNNER_ENVIRONMENT': 'github-hosted', 'MEGA_WORKER_URL': '',
        })
        env.start()
        self.addCleanup(env.stop)
        self.rows = {}
        for name, target, event_id, theater in [
            ('CGV', 'cgv.get_cgv_coupons', 'cgv-101', 'CGV'),
            ('LOTTE', 'lottecinema.get_lottecinema_moviesadagu', 'lotte-22-33', 'LOTTECINEMA'),
            ('CINEQ', 'cineq.crawl', 'cineq-44', 'CINEQ'),
            ('MEGABOX', 'megabox.get_megabox_zero_tickets', 'mega-55', 'MEGABOX'),
        ]:
            date_only = name == 'CINEQ'
            row = MovieEvent(event_id, theater, 'private title', '2026-12-25 ' +
                             ('00:00:00' if date_only else '14:00:00'), '', timeUnknown=date_only)
            patcher = patch('crawlers.' + target)
            mock = patcher.start()
            self.addCleanup(patcher.stop)
            mock.return_value = [dict(row.to_dict(), kind='coupon') if date_only else row]
            self.rows[name] = mock

    def run_check(self, expected):
        stream = io.StringIO()
        with redirect_stdout(stream), redirect_stderr(stream):
            self.assertEqual(expected, self.check())
        return stream.getvalue()

    def test_wrong_context_never_collects(self):
        for key in ('GITHUB_ACTIONS', 'GITHUB_REPOSITORY', 'GITHUB_REF', 'GITHUB_EVENT_NAME', 'RUNNER_ENVIRONMENT'):
            with self.subTest(key=key), patch.dict(os.environ, {key: 'wrong'}):
                self.run_check(1)
                for mock in self.rows.values():
                    mock.assert_not_called()

    def test_three_sources_and_cgv_unavailable(self):
        output = self.run_check(1)
        self.rows.pop('CGV').assert_not_called()
        self.assertIn('CHECK CGV unavailable=robots-disallow', output)
        for name, mock in self.rows.items():
            self.assertIn(f'CHECK {name} rows=1 unique=1', output)
            row = mock.return_value[0]
            self.assertIn(row['id'] if isinstance(row, dict) else row.id, output)
        self.rows['MEGABOX'].assert_called_once_with(previous_events=(), cache_path=None)
        self.assertIn('cineq-44@2026-12-25 date-only', output)
        self.assertNotIn('00:00:00', output)
        self.assertNotIn('private title', output)

    def test_invalid_results_fail(self):
        good = self.rows['LOTTE'].return_value[0].to_dict()
        for rows in ([], [good, good], [good, dict(good, id='lotte-22-34', cached=True)],
                     [dict(good, from_cache=True)], [dict(good, title=' ')],
                     [dict(good, id='mega-1')], [dict(good, startDate='2026-02-30 10:00:00')]):
            with self.subTest(rows=rows):
                self.rows['LOTTE'].return_value = rows
                self.assertIn('CHECK LOTTE failure=', self.run_check(1))

    def test_worker_blocked(self):
        with patch.dict(os.environ, {'MEGA_WORKER_URL': 'https://invalid.example'}):
            self.assertIn('CHECK MEGABOX failure=', self.run_check(1))
            self.rows['MEGABOX'].assert_not_called()

    def test_partial_is_not_success(self):
        def partial(**kwargs):
            print('::warning::secret')
            return self.rows['MEGABOX'].return_value
        self.rows['MEGABOX'].side_effect = partial
        output = self.run_check(1)
        self.assertIn('CHECK MEGABOX failure=partial attempted=2 missing=1', output)
        self.assertIn('Unverified sources: CGV, MEGABOX', output)
        self.assertNotIn('secret', output)

    def test_cineq_requires_unknown_time(self):
        self.rows['CINEQ'].return_value[0]['timeUnknown'] = False
        self.assertIn('CHECK CINEQ failure=', self.run_check(1))

    def test_errors_do_not_leak_or_skip_remaining_sources(self):
        def fail():
            print('secret')
            print('secret', file=sys.stderr)
            raise ValueError('secret')
        self.rows['LOTTE'].side_effect = fail
        output = self.run_check(1)
        self.assertNotIn('secret', output)
        self.assertIn('CHECK MEGABOX rows=1', output)
