import requests
from requests_ratelimiter import LimiterAdapter


def create_retry_session():
    # Let the next scheduled run retry; do not replay POSTs or denials.
    session = requests.Session()
    session.mount("https://", LimiterAdapter(per_second=1, per_host=True, max_retries=0))
    return session
