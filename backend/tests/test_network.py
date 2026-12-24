import tempfile
import time
import unittest
from unittest.mock import Mock, patch
from pathlib import Path
from requests import Response
from crawlers.network import create_retry_session
from crawlers.megabox import get_megabox_zero_tickets
from tests.test_megabox import DETAIL_HTML, event_item


class NetworkTest(unittest.TestCase):
    @patch('requests.adapters.HTTPAdapter.send')
    def test_host_spacing(self, send):
        response = Response()
        response.status_code = 200
        response._content = b'ok'
        send.return_value = response
        with create_retry_session() as session:
            session.get('https://cinema.invalid/a')
            start = time.monotonic()
            session.get('https://cinema.invalid/b')
            self.assertGreaterEqual(time.monotonic() - start, 0.9)

    @patch('crawlers.megabox.create_retry_session')
    def test_cache_only_valid_details(self, factory):
        s = factory.return_value.__enter__.return_value
        s.post.return_value.text = '<div class="event-list">' + event_item('1') + '</div>'
        s.get.side_effect = [Mock(text='invalid'), Mock(text=DETAIL_HTML, status_code=200, headers={})]
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / 'details.sqlite'
            with self.assertRaises(RuntimeError):
                get_megabox_zero_tickets(cache_path=path)
            first = get_megabox_zero_tickets(cache_path=path)
            second = get_megabox_zero_tickets(cache_path=path)
            self.assertEqual(first[0].startDate, second[0].startDate)
            self.assertEqual(s.post.call_count, 3)
            self.assertEqual(s.get.call_count, 2)
    @patch('crawlers.megabox.create_retry_session')
    def test_list_connection_budget(self, factory):
        session = factory.return_value.__enter__.return_value
        session.post.return_value.text = '<div class="event-list"></div>'
        get_megabox_zero_tickets()
        self.assertEqual((30, 15), session.post.call_args.kwargs['timeout'])

    def test_no_replays(self):
        with create_retry_session() as session:
            self.assertEqual(0, session.get_adapter('https://example.org').max_retries.total)
