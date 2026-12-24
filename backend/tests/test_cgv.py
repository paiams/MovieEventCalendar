import unittest
from unittest.mock import patch

from requests.exceptions import HTTPError

from crawlers.cgv import (
    build_movie_events,
    extract_event_search_payload,
    get_cgv_coupons,
    normalize_start_date,
)


class CgvCrawlerTest(unittest.TestCase):
    @patch.dict("os.environ", {"CGV_WORKER_URL": "https://cgv.example.workers.dev"})
    @patch("requests.Session.get")
    def test_uses_only_official_search_even_with_legacy_worker_url(self, get):
        response = get.return_value
        response.json.return_value = {
            "data": {"evntInfo": {"evntLst": [{
                "evntNo": "101",
                "evntNm": "[테스트] 스피드 쿠폰",
                "evntStartDt": "20261020140000",
            }]}}
        }

        events = get_cgv_coupons()
        self.assertEqual(["cgv-101"], [event.id for event in events])
        self.assertEqual("2026-10-20 14:00:00", events[0].startDate)
        self.assertEqual(
            [
                "https://cgv.co.kr/api/v1/common/timeline/more/itgrSrch/searchItgrSrchAll",
            ],
            [request.args[0] for request in get.call_args_list],
        )
        self.assertEqual({"coCd": "A420", "swrd": "쿠폰"}, get.call_args.kwargs["params"])

        response.json.return_value = {"data": {}}
        with self.assertRaisesRegex(RuntimeError, "evntLst"):
            get_cgv_coupons()

        response.json.return_value = {"data": {"evntInfo": {"evntLst": []}}}
        self.assertEqual([], get_cgv_coupons())

    @patch.dict("os.environ", {"CGV_WORKER_URL": "https://cgv.example.workers.dev"})
    @patch("requests.Session.get")
    def test_official_denial_stops_without_switching_routes(self, get):
        get.return_value.raise_for_status.side_effect = HTTPError("403 Forbidden")
        with self.assertRaisesRegex(HTTPError, "403 Forbidden"):
            get_cgv_coupons()
        get.assert_called_once_with(
            "https://cgv.co.kr/api/v1/common/timeline/more/itgrSrch/searchItgrSrchAll",
            params={"coCd": "A420", "swrd": "쿠폰"}, timeout=(5, 20), allow_redirects=False
        )

    @patch.dict("os.environ", {"CGV_WORKER_URL": ""})
    @patch("crawlers.cgv.create_retry_session")
    def test_direct_access_requires_only_one_request(self, create_session):
        session = create_session.return_value.__enter__.return_value
        session.get.return_value.json.return_value = {
            "data": {"evntInfo": {"evntLst": []}}
        }

        self.assertEqual([], get_cgv_coupons())
        self.assertEqual(1, session.get.call_count)
        self.assertEqual(
            "https://cgv.co.kr/api/v1/common/timeline/more/itgrSrch/searchItgrSrchAll", session.get.call_args_list[0].args[0]
        )

    def test_extracts_event_list_and_distinguishes_empty_result(self):
        payload = {
            "statusCode": 0,
            "data": {
                "evntInfo": {
                    "totalCnt": 1,
                    "evntLst": [
                        {
                            "evntNo": "100",
                            "evntNm": "[테스트] 스피드 쿠폰",
                        }
                    ],
                }
            },
        }

        events = extract_event_search_payload(payload)
        self.assertEqual(["100"], [event["evntNo"] for event in events])

        self.assertEqual(
            [],
            extract_event_search_payload({"data": {"evntInfo": {"evntLst": []}}}),
        )
        self.assertIsNone(extract_event_search_payload({"data": {}}))

    def test_builds_only_movie_coupon_events_and_deduplicates(self):
        raw_events = [
            {
                "evntNo": "101",
                "evntNm": "[산양들] 서프라이즈 쿠폰",
                "evntStartDt": "20260727",
                "mduBanrPhyscFilePathnm": "/cgvpomscontent/ips/evnt/2026/0724/",
                "mduBanrPhyscFnm": "/banner.jpg",
            },
            {
                "evntNo": "102",
                "evntNm": "[호프] 스피드 쿠폰",
                "evntStartDt": "2026-07-24",
            },
            {
                "evntNo": "101",
                "evntNm": "[산양들] 서프라이즈 쿠폰",
                "evntStartDt": "20260727",
            },
            {
                "evntNo": "103",
                "evntNm": "내 차 보험료 조회하고 영화 할인쿠폰 받기",
                "evntStartDt": "20260101",
            },
        ]

        events = build_movie_events(raw_events)

        self.assertEqual(["cgv-101", "cgv-102"], [event.id for event in events])
        self.assertEqual(["산양들", "호프"], [event.title for event in events])
        self.assertEqual(
            ["서프라이즈쿠폰", "스피드쿠폰"],
            [event.category for event in events],
        )
        self.assertEqual("2026-07-27 00:00:00", events[0].startDate)
        self.assertEqual(
            "https://cdn.cgv.co.kr/cgvpomscontent/ips/evnt/2026/0724/banner.jpg",
            events[0].imageUrl,
        )

    def test_date_only_is_not_explicit_midnight(self):
        from check_direct import verify
        values = ['20260727', '2026.07.27', '2026-07-27', '20260727000000', '2026-07-27 00:00:00']
        for i, value in enumerate(values):
            with self.subTest(value=value):
                events = build_movie_events([dict(evntNo='1', evntNm='스피드 쿠폰', evntStartDt=value)])
                self.assertIs(events[0].timeUnknown, i < 3)
                expected = ' date-only' if i < 3 else 'T00:00:00'
                self.assertIn('2026-07-27' + expected, verify('CGV', 'CGV', 'cgv-1', events))

    def test_normalizes_supported_date_formats(self):
        self.assertEqual(
            "2026-07-29 14:00:00",
            normalize_start_date("20260729140000"),
        )
        self.assertEqual(
            "2026-07-29 00:00:00",
            normalize_start_date("2026.07.29"),
        )
        self.assertEqual("", normalize_start_date("not-a-date"))


if __name__ == "__main__":
    unittest.main()