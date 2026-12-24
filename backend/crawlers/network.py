import json
from contextlib import contextmanager
from contextvars import ContextVar
from urllib.parse import urlsplit

import requests
from requests_ratelimiter import LimiterAdapter


_HOSTS = {
    'LOTTE': {'www.lottecinema.co.kr'},
    'MEGABOX': {'m.megabox.co.kr', 'megabox.co.kr'},
    'CINEQ': {'www.cineq.co.kr'},
}
_AGENT = 'MovieEventCalendar/1.0 (+https://github.com/paiams/MovieEventCalendar)'
_source = ContextVar('direct_source', default=None)


@contextmanager
def direct_source(name):
    """Restrict sessions created by this synchronous verification collector only."""
    if name not in _HOSTS:
        raise ValueError('unsupported direct source')
    token = _source.set(name)
    try:
        yield
    finally:
        _source.reset(token)


class _DirectSession(requests.Session):
    def __init__(self, name):
        super().__init__()
        self.trust_env = False
        self.source = name

    def prepare_request(self, request):
        # Lotte also embeds its browser UA in multipart JSON. Replace it before encoding.
        if self.source == 'LOTTE' and request.files:
            _, data = request.files['paramList']
            payload = json.loads(data)
            payload['osVersion'] = _AGENT
            request.files = {'paramList': (None, json.dumps(payload))}
        return super().prepare_request(request)

    def get_redirect_target(self, resp):
        # Even with redirects off, requests normally prepares Response.next.
        return None

    def send(self, request, **kwargs):
        target = urlsplit(request.url)
        if (target.scheme != 'https' or target.netloc not in _HOSTS[self.source]
                or 'Host' in request.headers or kwargs.get('proxies')):
            raise requests.exceptions.InvalidURL('not a direct official request')
        request.headers['User-Agent'] = _AGENT
        kwargs.update(allow_redirects=False, proxies={}, verify=True)
        response = super().send(request, **kwargs)
        if response.status_code != 200:
            response.close()
            raise requests.HTTPError('unexpected official response', response=response)
        return response


def create_retry_session():
    # Let the next scheduled run retry; do not replay POSTs or denials.
    source = _source.get()
    session = _DirectSession(source) if source is not None else requests.Session()
    session.mount("https://", LimiterAdapter(per_second=1, per_host=True, max_retries=0))
    return session
