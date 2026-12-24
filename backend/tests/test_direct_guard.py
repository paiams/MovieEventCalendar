import io
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch

import requests

import check_direct
from crawlers import network, lottecinema


@patch.dict('os.environ', {
    'GITHUB_ACTIONS': 'true', 'GITHUB_REPOSITORY': 'paiams/MovieEventCalendar',
    'GITHUB_REF': 'refs/heads/fix/direct-coupons-check-1224', 'GITHUB_EVENT_NAME': 'push',
    'RUNNER_ENVIRONMENT': 'github-hosted', 'MEGA_WORKER_URL': '',
    'HTTPS_PROXY': 'https://proxy.invalid', 'NO_PROXY': '',
})
class DirectGuardTests(unittest.TestCase):
    def run_offline(self):
        output = io.StringIO()
        with redirect_stdout(output):
            self.assertEqual(check_direct.main(), 1)
        return output.getvalue()

    @patch('requests.adapters.HTTPAdapter.send')
    def test_no_redirects_or_environment_proxy(self, send):
        def redirect(request, **kwargs):
            response = requests.Response()
            response.status_code = 307 if request.method == 'POST' else 302
            response.headers['Location'] = 'https://unrelated.invalid/'
            response._content = b''
            response.url = request.url
            response.request = request
            return response
        send.side_effect = redirect
        output = self.run_offline()
        self.assertEqual(send.call_count, 3)
        for call in send.call_args_list:
            self.assertFalse(call.kwargs['proxies'])
            self.assertTrue(call.args[0].headers['User-Agent'].startswith('MovieEventCalendar/'))
        self.assertIn('http=302', output)
        self.assertIn('http=307', output)
        with network.create_retry_session() as normal:
            self.assertTrue(normal.trust_env)

    @patch('requests.adapters.HTTPAdapter.send')
    def test_unapproved_targets_blocked_before_transport(self, send):
        send.side_effect = RuntimeError('unexpected transport')
        def invalid():
            with network.create_retry_session() as session:
                for url in ('http://www.lottecinema.co.kr/', 'https://www.lottecinema.co.kr.invalid/',
                            'https://user@www.lottecinema.co.kr/', 'https://www.lottecinema.co.kr:444/',
                            'https://cgv.co.kr/', 'https://www.cineq.co.kr/'):
                    with self.assertRaises(requests.RequestException):
                        session.get(url)
            return []
        with patch.object(lottecinema, 'get_lottecinema_moviesadagu', invalid), \
             patch('crawlers.cineq.crawl', return_value=[]), \
             patch('crawlers.megabox.get_megabox_zero_tickets', return_value=[]):
            output = self.run_offline()
        send.assert_not_called()
        self.assertIn('CHECK LOTTE failure=ValueError', output)

    @patch('requests.adapters.HTTPAdapter.send')
    def test_lotte_multipart_identity(self, send):
        def respond(request, **kwargs):
            response = requests.Response()
            response.status_code = 200
            response._content = b'EventTemplateSpeedMulti?eventId=42'
            return response
        send.side_effect = respond
        with patch('crawlers.cineq.crawl', return_value=[]), \
             patch('crawlers.megabox.get_megabox_zero_tickets', return_value=[]):
            self.run_offline()
        self.assertEqual(send.call_count, 3)
        body = send.call_args.args[0].body
        self.assertIn(b'MovieEventCalendar/', body)
        self.assertNotIn(b'Mozilla', body)
