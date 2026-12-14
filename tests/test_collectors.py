import unittest

from foursight.collectors import FestivalCollector, NewsCollector


class CollectorTest(unittest.TestCase):
    def test_news_rss_keeps_source_link_and_publication_time(self):
        xml = """<?xml version='1.0' encoding='UTF-8'?>
        <rss><channel><item>
          <title><![CDATA[지역 겨울축제 안전관리 강화 - 지역신문]]></title>
          <link>https://example.test/article</link>
          <pubDate>Mon, 14 Dec 2026 06:00:00 +0900</pubDate>
          <source url='https://example.test'>지역신문</source>
        </item></channel></rss>""".encode("utf-8")

        items = NewsCollector.parse_rss(xml)

        self.assertEqual(items[0]["source"], "지역신문")
        self.assertEqual(items[0]["link"], "https://example.test/article")
        self.assertTrue(items[0]["published_at"].startswith("2026-12-14"))

    def test_news_rss_rejects_active_link_schemes(self):
        xml = b"<rss><channel><item><title>unsafe</title><link>javascript:alert(1)</link></item></channel></rss>"
        self.assertEqual(NewsCollector.parse_rss(xml)[0]["link"], "")

    def test_festival_csv_maps_public_standard_columns(self):
        csv_text = "축제명,개최장소,축제시작일자,축제종료일자,축제내용,주최기관명\n별빛축제,시민공원,2026-12-20,2026-12-22,야간 조명 체험,테스트시\n"

        rows = FestivalCollector.parse_csv(csv_text.encode("utf-8"), source_url="https://data.test/festivals.csv")

        self.assertEqual(rows[0]["name"], "별빛축제")
        self.assertEqual(rows[0]["venue"], "시민공원")
        self.assertEqual(rows[0]["source_url"], "https://data.test/festivals.csv")
    def test_public_standard_json_keeps_reference_date_and_source(self):
        payload = [
            {
                "FSTVL_NM": "장승포항송년불꽃축제",
                "OPAR": "장승포항 수변공원",
                "FSTVL_START_DATE": "2026-12-31",
                "FSTVL_END_DATE": "2026-12-31",
                "FSTVL_CO": "불꽃연출과 공연",
                "AUSPC_INSTT_NM": "거제시",
                "RDNMADR": "경상남도 거제시 장승로 146-12",
                "REFERENCE_DATE": "2026-09-30",
            }
        ]

        rows = FestivalCollector.parse_public_json(payload)

        self.assertEqual(rows[0]["name"], "장승포항송년불꽃축제")
        self.assertEqual(rows[0]["reference_date"], "2026-09-30")
        self.assertEqual(rows[0]["source_type"], "public_standard_json")
        self.assertIn("data.go.kr", rows[0]["source_url"])


if __name__ == "__main__":
    unittest.main()
