import unittest
from unittest.mock import Mock, patch

from crawlers.cineq import crawl


def row(event_id, title, duration="2026.11.30~2026.12.31", status="1"):
    return {
        "EventId": event_id, "Title": title, "Duration": duration, "Status": status,
        "Thumb": "https://file.cineq.co.kr/j.aspx?guid=image",
        "Link": f"Info?eventId={event_id}&eventSort=-1",
    }


def page(rows):
    response = Mock()
    response.json.return_value = rows
    return response


class CineqCrawlerTest(unittest.TestCase):
    def setUp(self):
        session = patch("crawlers.cineq.create_retry_session")
        self.post = session.start().return_value.__enter__.return_value.post
        self.addCleanup(session.stop)

    def test_coupon_uses_official_period_without_guessing_download_time(self):
        title = "무비0원딜! <암살자(들)>"
        self.post.side_effect = [page([row(8712, title)]), page([])]
        self.assertEqual(crawl(), [{
            "id": "cineq-8712", "theater": "CINEQ", "title": title,
            "kind": "coupon", "category": "무비0원딜",
            "startDate": "2026-11-30 00:00:00", "timeUnknown": True,
            "endDate": "2026-12-31",
            "url": "https://www.cineq.co.kr/Event/Info?eventId=8712&eventSort=-1",
            "imageUrl": "https://file.cineq.co.kr/j.aspx?guid=image",
        }])
        first = self.post.call_args_list[0]
        self.assertEqual(first.args, ("https://www.cineq.co.kr/Event/MoreList",))
        self.assertEqual(first.kwargs["data"], {"eventId": 0, "eventSort": -1})
        self.assertGreater(first.kwargs["timeout"], 0)

    def test_only_active_coupon_not_screenings_or_general_discounts(self):
        self.post.side_effect = [page([
            row(8888, "<고딩형사> 회원시사회"),
            row(8885, "<듄: 파트 3> 스페셜 포스터 증정 이벤트"),
            row(8884, "<베를린 천사의 시> 개봉 3주차 현장 증정 이벤트"),
            row(8882, "<러브 액츄얼리> 굿즈 패키지 증정 상영회"),
            row(8876, "SERIES TICKET 168 <러브 액츄얼리>"),
            row(8853, "[U+멤버십전용] 12월 유플투쁠 혜택"),
            row(8828, "SPECIAL TICKET 331"),
            row(8820, "[U+ 알뜰폰 멤버십전용] 12월 알닷클럽 혜택"),
            row(8647, "무비0원딜! <폭설> 2차", status="0"),
            row(8088, "[청라점] 조조 할인!"),
            row(8087, "관람 할인 쿠폰 증정"),
            row(8086, "<포스터> 무대인사"),
        ]), page([])]
        events = crawl()
        self.assertEqual([event["id"] for event in events],
                         ["cineq-8853", "cineq-8820", "cineq-8087"])

    def test_follows_last_id_past_finished_pages_and_deduplicates_deal_not_goods(self):
        deal = "무비0원딜! <암살자(들)>"
        self.post.side_effect = [
            page([row(8807, "현장 증정 이벤트", status="0")]),
            page([row(8712, deal), row(8683, deal)]),
            page([row(8683, deal), row(8682, "굿즈 패키지"), row(8681, "굿즈 패키지")]),
            page([]),
        ]
        self.assertEqual([e["id"] for e in crawl()], ["cineq-8712"])
        self.assertEqual([c.kwargs["data"]["eventId"] for c in self.post.call_args_list],
                         [0, 8807, 8683, 8681])

    def test_repeated_cursor_stops_early_and_long_feed_is_bounded(self):
        self.post.return_value = page([row(987, "관람쿠폰")])
        self.assertEqual(len(crawl()), 1)
        self.assertEqual(self.post.call_count, 2)
        self.post.reset_mock()
        self.post.side_effect = [page([row(i, "관람쿠폰")]) for i in range(20, 0, -1)]
        self.assertEqual(len(crawl()), 8)
        self.assertEqual(self.post.call_count, 8)

    def test_distinguishes_empty_feed_from_broken_or_denied_feed(self):
        self.post.return_value = page([])
        self.assertEqual(crawl(), [])
        for payload in ({}, None, [{"EventId": None}], [{"EventId": 2, "Status": "1"}]):
            with self.subTest(payload=payload), self.assertRaises(RuntimeError):
                self.post.return_value = page(payload)
                crawl()

    def test_keeps_open_period_ignores_invalid_dates_and_untrusted_image(self):
        valid = row(3, "관람쿠폰", "2026.12.23 ~ ")
        valid["Thumb"] = "javascript:bad()"
        self.post.side_effect = [page([
            row(5, "관람쿠폰", "2026.02.30~2026.03.01"),
            row(4, "관람쿠폰", "2026.12.10~2026.12.01"),
            valid,
        ]), page([])]
        event, = crawl()
        self.assertNotIn("endDate", event)
        self.assertEqual(event["startDate"], "2026-12-23 00:00:00")
        self.assertTrue(event["timeUnknown"])
        self.assertEqual(event["imageUrl"], "")

    def test_unusable_periods_do_not_erase_previous_feed_as_empty_success(self):
        self.post.side_effect = [page([row(8712, "무비0원딜! <암살자(들)>", "미정")]), page([])]
        with self.assertRaisesRegex(RuntimeError, "기간"):
            crawl()