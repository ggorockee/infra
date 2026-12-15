"""실행: python3 -m unittest discover -s charts/helm/prod/app-metrics-exporter/tests"""

import sys
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "files"))
import exporter  # noqa: E402

PUB = "pub-8516861197467665"
LINE = f"google.com, {PUB}, DIRECT, f08c47fec0942fa0\n"


class RetryDelayTest(unittest.TestCase):
    def test_success_waits_full_interval(self):
        self.assertEqual(exporter.next_delay(3600, 0), 3600)

    def test_failure_retries_soon_then_backs_off(self):
        self.assertEqual([exporter.next_delay(3600, n) for n in range(1, 7)], [120, 240, 480, 960, 1920, 3600])

    def test_never_longer_than_interval(self):
        self.assertEqual(exporter.next_delay(600, 3), 480)
        self.assertEqual(exporter.next_delay(600, 4), 600)


class LoopTest(unittest.TestCase):
    def test_failed_source_is_retried_before_interval(self):
        calls = []
        now = [0.0]

        def flaky(app):
            calls.append(now[0])
            if len(calls) == 1:
                raise OSError("Try again")
            return []

        def fake_sleep(seconds):
            now[0] += seconds
            if now[0] > 4000:
                raise StopIteration

        original = (exporter.time.time, exporter.time.sleep)
        exporter.time.time, exporter.time.sleep = (lambda: now[0]), fake_sleep
        try:
            with self.assertRaises(StopIteration):
                exporter.loop(exporter.Collector(), [{"name": "앱", "x": 1}], [("ga4", "x", flaky)], 3600)
        finally:
            exporter.time.time, exporter.time.sleep = original
        self.assertEqual(calls[:3], [0.0, 120.0, 3720.0])


class VersionTest(unittest.TestCase):
    def test_orders_by_number_not_text(self):
        self.assertLess(exporter.version_number("2.9.0"), exporter.version_number("2.10.0"))

    def test_short_and_invalid(self):
        self.assertEqual(exporter.version_number("1.0"), exporter.version_number("1.0.0"))
        self.assertIsNone(exporter.version_number("(not set)"))
        self.assertIsNone(exporter.version_number(""))


class AdsCostKrwTest(unittest.TestCase):
    def samples(self, rows, today):
        out = exporter.ads_cost_samples("리뷰맵", rows, today)
        windows = {(l["window"], l["campaign"]): v for n, l, v in out if n == "app_ads_cost_krw"}
        daily = {l["date"]: v for n, l, v in out if n == "app_daily"}
        return windows, daily

    def test_sums_by_period_and_own_campaigns(self):
        rows = [
            (["20261128", "리뷰맵-안드로이드"], [1000.0]),
            (["20261128", "돌려받엔-iOS"], [500.0]),
            (["20261127", "리뷰맵-iOS"], [70.0]),
            (["20261127", "(not set)"], [3.0]),
            (["20261101", "리뷰맵-iOS"], [20.0]),
            (["20261031", "리뷰맵-안드로이드"], [5.0]),
        ]
        windows, daily = self.samples(rows, date(2026, 11, 28))
        self.assertEqual(windows[("today", "전체")], 1000)  # 다른 앱 캠페인은 합계에서 제외
        self.assertEqual(windows[("today", "돌려받엔-iOS")], 500)  # 캠페인별 값은 남김
        self.assertEqual(windows[("yesterday", "전체")], 70)
        self.assertNotIn(("yesterday", "(not set)"), windows)
        self.assertEqual(windows[("mtd", "전체")], 1090)
        self.assertEqual(windows[("mtd", "리뷰맵-iOS")], 90)
        self.assertEqual(windows[("last_month", "전체")], 5)
        self.assertEqual(len(daily), 28)
        self.assertEqual(daily["2026-11-28"], 1000)
        self.assertEqual(daily["2026-11-26"], 0)

    def test_no_rows_is_zero(self):
        windows, daily = self.samples([], date(2027, 1, 1))
        self.assertEqual(set(windows.values()), {0})
        self.assertEqual({w for w, _ in windows}, {"today", "yesterday", "mtd", "last_month"})
        self.assertEqual(sum(daily.values()), 0)

    def test_periods_cross_year(self):
        p = exporter.ads_cost_periods(date(2027, 1, 1))
        self.assertEqual(p["last_month"], (date(2026, 12, 1), date(2026, 12, 31)))
        self.assertEqual(p["yesterday"][0], date(2026, 12, 31))


class AdsWindowUsdTest(unittest.TestCase):
    def test_slices_daily_rows_into_windows_excluding_today_and_other_apps(self):
        today = date(2026, 11, 30)
        rows = [
            (["20261130", "리뷰맵-안드로이드"], [2.5, 12.0, 96.0]),   # 오늘은 제외
            (["20261129", "리뷰맵-안드로이드"], [3.8, 23.0, 164.0]),  # 1d, 7d, 28d
            (["20261128", "리뷰맵-안드로이드"], [7.9, 30.0, 182.0]),  # 7d, 28d
            (["20261120", "리뷰맵-안드로이드"], [1.2, 5.0, 40.0]),    # prev7d, 28d
            (["20261110", "리뷰맵-안드로이드"], [0.5, 2.0, 20.0]),    # 28d only
            (["20261129", "돌려받엔-iOS"], [9.0, 9.0, 90.0]),        # 다른 앱 제외
            (["20261129", "(not set)"], [4.0, 4.0, 40.0]),           # (not set) 제외
        ]
        out = exporter.ads_window_samples("리뷰맵", rows, today)
        got = {(n, l["window"], l["campaign"]): v for n, l, v in out}
        self.assertAlmostEqual(got[("app_ads_cost", "1d", "전체")], 3.8)
        self.assertAlmostEqual(got[("app_ads_cost", "7d", "전체")], 11.7)
        self.assertEqual(got[("app_ads_clicks", "7d", "전체")], 53.0)
        self.assertEqual(got[("app_ads_impressions", "7d", "리뷰맵-안드로이드")], 346.0)
        self.assertAlmostEqual(got[("app_ads_cost", "prev7d", "전체")], 1.2)
        self.assertAlmostEqual(got[("app_ads_cost", "28d", "전체")], 13.4)
        self.assertNotIn(("app_ads_cost", "7d", "돌려받엔-iOS"), got)

    def test_empty_rows_produce_zero_totals(self):
        out = exporter.ads_window_samples("리뷰맵", [], date(2026, 11, 30))
        got = {(n, l["window"], l["campaign"]): v for n, l, v in out}
        for window in ("1d", "7d", "prev7d", "28d"):
            self.assertEqual(got[("app_ads_cost", window, "전체")], 0.0)
            self.assertEqual(got[("app_ads_clicks", window, "전체")], 0.0)
            self.assertEqual(got[("app_ads_impressions", window, "전체")], 0.0)


class AdsReportTest(unittest.TestCase):
    # 금액은 계산 확인용으로 지어낸 값 (공개 저장소에 실제 금액을 두지 않음)
    BUDGETS = {"리뷰맵-안드로이드": 1000, "돌려받엔-iOS": 600}
    ROWS = [
        (["20261128", "리뷰맵-안드로이드"], [2122.0, 20.0, 200.0]),
        (["20261127", "리뷰맵-안드로이드"], [40.0, 1.0, 10.0]),
        (["20261120", "리뷰맵-안드로이드"], [1100.0, 4.0, 100.0]),
        (["20261128", "(not set)"], [99.0, 0.0, 0.0]),
        (["20261001", "리뷰맵-안드로이드"], [7.0, 1.0, 13.0]),
    ]

    def report(self, rows=None, today=date(2026, 11, 29), budgets=None, stale=False, apps=("리뷰맵", "돌려받엔")):
        hidden = [
            s for app in apps
            for s in exporter.ads_cost_samples(app, self.ROWS if rows is None else rows, today)
            if s[0].startswith("_")
        ]
        out = exporter.ads_report_samples(hidden, self.BUDGETS if budgets is None else budgets, stale)

        def get(name, **labels):
            found = [(l, v) for n, l, v in out if n == name and all(l.get(k) == w for k, w in labels.items())]
            self.assertLessEqual(len(found), 1, (name, labels, found))
            return found[0] if found else (None, None)

        return out, get

    def test_day_and_cumulative_are_separate_and_deduplicated(self):
        _, get = self.report()  # 두 GA4 속성이 같은 캠페인을 보여줘도 한 번만 센다
        self.assertEqual(get("app_ads_daily_total_krw", date="2026-11-28")[1], 2122)
        self.assertEqual(get("app_ads_daily_mtd_krw", date="2026-11-28")[1], 3262)
        self.assertEqual(get("app_ads_daily_total_krw", date="2026-11-29")[1], 0)
        self.assertEqual(get("app_ads_daily_mtd_krw", date="2026-11-29")[1], 3262)
        self.assertEqual(get("app_ads_daily_mtd_krw", date="2026-10-31")[1], 7)  # 달마다 1일부터 다시
        out, _ = self.report()  # 오늘 칸 강조용 표시는 오늘 하나만
        self.assertEqual([(l, v) for n, l, v in out if n == "app_ads_today_info"],
                         [({"date": "2026-11-29", "dom": "29"}, 1)])
        self.assertEqual(get("app_ads_daily_clicks", date="2026-11-28")[1], 20)
        self.assertAlmostEqual(get("app_ads_daily_cpc_krw", date="2026-11-28")[1], 2122 / 20)

    def test_summary_values_carry_real_dates(self):
        _, get = self.report()
        labels, value = get("app_ads_summary_krw", item="yesterday")
        self.assertEqual((labels["period"], value), ("11-28 하루", 2122))
        labels, value = get("app_ads_summary_krw", item="mtd")
        self.assertEqual((labels["period"], value), ("11-01~11-29 합산 (29일)", 3262))
        self.assertEqual(get("app_ads_summary_krw", item="last7")[1], 2162)
        self.assertEqual(get("app_ads_summary_krw", item="prev7")[1], 1100)
        labels, value = get("app_ads_summary_krw", item="last_month_same")
        self.assertEqual((labels["period"], value), ("10-01~10-28 합산 (28일)", 7))
        self.assertEqual(get("app_ads_summary_krw", item="forecast_budget")[1], 3262 + 1600 * 2)
        self.assertAlmostEqual(get("app_ads_summary_krw", item="forecast_pace")[1], 3262 + 2162 / 7 * 2)

    def test_change_rate_only_when_base_is_large_enough(self):
        _, get = self.report()
        self.assertEqual(get("app_ads_summary_change_krw", item="yesterday_vs_day_before")[1], 2082)
        self.assertIsNone(get("app_ads_summary_ratio", item="yesterday_vs_day_before")[1])  # 그제 비용이 1,000원 미만
        self.assertAlmostEqual(get("app_ads_summary_ratio", item="last7_vs_prev7")[1], (2162 - 1100) / 1100)
        self.assertIsNone(get("app_ads_summary_ratio", item="mtd_vs_last_month")[1])
        self.assertIsNone(get("app_ads_daily_change_ratio", date="2026-11-28")[1])
        self.assertEqual(get("app_ads_daily_change_krw", date="2026-11-28")[1], 2082)
        # 오늘은 집계 중이라 비교·평균에 넣지 않음
        self.assertIsNone(get("app_ads_daily_change_krw", date="2026-11-29")[1])
        self.assertIsNone(get("app_ads_daily_sum7_krw", date="2026-11-29")[1])
        self.assertEqual(get("app_ads_daily_sum7_krw", date="2026-11-28")[1], 2162)

    def test_pace_curves_for_month_comparison(self):
        _, get = self.report()
        self.assertEqual(get("app_ads_pace_krw", dom="28", series="이번 달 누적")[1], 3262)
        self.assertIsNone(get("app_ads_pace_krw", dom="30", series="이번 달 누적")[1])  # 아직 오지 않은 날
        self.assertEqual(get("app_ads_pace_krw", dom="31", series="지난달 누적")[1], 7)
        self.assertEqual(get("app_ads_pace_krw", dom="30", series="지금 예산대로 쓰면")[1], 48000)

    def test_first_day_of_month_and_shorter_last_month(self):
        _, get = self.report(rows=[], today=date(2027, 1, 1))
        self.assertIsNone(get("app_ads_summary_krw", item="mtd_complete")[1])
        self.assertEqual(get("app_ads_summary_krw", item="mtd")[0]["period"], "01-01~01-01 합산 (1일)")
        _, get = self.report(rows=[], today=date(2027, 3, 31))
        self.assertEqual(get("app_ads_summary_krw", item="last_month_same")[0]["period"], "02-01~02-28 합산 (28일)")

    def test_campaign_values_and_unit_costs(self):
        _, get = self.report()
        campaign = "리뷰맵-안드로이드"
        self.assertEqual(get("app_ads_campaign_krw", campaign=campaign, item="yesterday")[1], 2122)
        self.assertAlmostEqual(get("app_ads_campaign_usage_ratio", campaign=campaign, item="yesterday")[1], 2.122)
        self.assertAlmostEqual(get("app_ads_campaign_cpm_krw", campaign=campaign, item="yesterday")[1], 2122 / 200 * 1000)
        self.assertAlmostEqual(get("app_ads_campaign_ctr_ratio", campaign=campaign, item="yesterday")[1], 20 / 200)
        self.assertEqual(get("app_ads_campaign_krw", campaign="돌려받엔-iOS", item="mtd")[1], 0)
        self.assertIsNone(get("app_ads_campaign_cpc_krw", campaign="돌려받엔-iOS", item="mtd")[1])

    def test_campaign_series_add_up_to_the_total(self):
        rows = self.ROWS + [(["20261128", "돌려받엔-iOS"], [300.0, 3.0, 30.0])]
        out, get = self.report(rows=rows)
        for name, total_name in (("app_ads_daily_campaign_krw", "app_ads_daily_total_krw"),
                                 ("app_ads_daily_campaign_mtd_krw", "app_ads_daily_mtd_krw"),
                                 ("app_ads_daily_campaign_sum7_krw", "app_ads_daily_sum7_krw"),
                                 ("app_ads_daily_campaign_change_krw", "app_ads_daily_change_krw"),
                                 ("app_ads_daily_campaign_clicks", "app_ads_daily_clicks")):
            parts = sum(v for n, l, v in out if n == name and l["date"] == "2026-11-28")
            self.assertEqual(parts, get(total_name, date="2026-11-28")[1], name)
        self.assertEqual(get("app_ads_daily_campaign_sum7_krw", date="2026-11-28", campaign="돌려받엔-iOS")[1], 300)
        self.assertEqual(
            get("app_ads_pace_campaign_krw", dom="28", month="이번 달", campaign="돌려받엔-iOS")[1], 300)
        self.assertEqual(get("app_ads_campaign_change_krw", campaign="돌려받엔-iOS", item="day")[1], 300)
        self.assertAlmostEqual(
            get("app_ads_campaign_share_ratio", campaign="돌려받엔-iOS", item="yesterday")[1], 300 / 2422)
        self.assertIsNone(get("app_ads_campaign_share_ratio", campaign="돌려받엔-iOS", item="today")[1])
        self.assertEqual(get("app_ads_campaign_krw", campaign="돌려받엔-iOS", item="budget_to_date")[1], 600 * 29)
        self.assertEqual(get("app_ads_summary_krw", item="budget_to_date")[1], 1600 * 29)
        for item, summary_item in (("forecast_pace", "forecast_pace"), ("forecast_budget", "forecast_budget"),
                                   ("last_month_same", "last_month_same")):
            parts = sum(v for n, l, v in out if n == "app_ads_campaign_krw" and l["item"] == item)
            self.assertAlmostEqual(parts, get("app_ads_summary_krw", item=summary_item)[1], msg=item)
        self.assertEqual(
            get("app_ads_campaign_change_krw", campaign="돌려받엔-iOS", item="month")[1], 300)
        self.assertAlmostEqual(
            get("app_ads_campaign_usage_ratio", campaign="돌려받엔-iOS", item="month_cap")[1], 300 / (30.4 * 600))
        self.assertIsNone(get("app_ads_summary_krw", item="avg7")[1])  # 평균은 보여주지 않음

    def test_verdicts_match_alert_thresholds(self):
        _, get = self.report()
        self.assertEqual(get("app_ads_verdict", campaign="리뷰맵-안드로이드")[1], 2)  # 어제 212%
        self.assertEqual(get("app_ads_verdict", campaign="돌려받엔-iOS")[1], 1)  # 게재 안 됨
        self.assertEqual(get("app_ads_verdict", campaign="계정 전체")[1], 0)
        self.assertEqual(exporter.ads_verdict(2201, 0, 1000, False, True)[0], 3)
        self.assertEqual(exporter.ads_verdict(2200, 0, 1000, False, True)[0], 2)
        self.assertEqual(exporter.ads_verdict(1500, 0, 1000, False, True)[0], 0)
        self.assertEqual(exporter.ads_verdict(1, 0, None, False, True)[0], 3)  # 예산에 없는 캠페인

    def test_stale_or_missing_budget_is_never_shown_as_normal(self):
        for kwargs in ({"stale": True}, {"budgets": {}}):
            out, _ = self.report(**kwargs)
            self.assertEqual({v for n, _, v in out if n == "app_ads_verdict"}, {4})

    def test_metrics_hide_raw_rows_and_survive_report_failure(self):
        collector = exporter.Collector()
        collector.run("ads_cost", {"name": "리뷰맵"},
                      lambda app: exporter.ads_cost_samples(app["name"], self.ROWS, date(2026, 11, 29)))
        text = collector.text()
        self.assertEqual([line for line in text.splitlines() if line.startswith(("_", "# HELP _", "# TYPE _"))], [])
        self.assertIn("app_ads_report_ok{} 1", text)
        self.assertIn('app_ads_summary_krw{item="yesterday",period="11-28 하루"} 2122.0', text)
        original, exporter.ads_report_samples = exporter.ads_report_samples, lambda *a: 1 / 0
        try:
            text = collector.text()
        finally:
            exporter.ads_report_samples = original
        self.assertIn("app_ads_report_ok{} 0", text)
        self.assertIn('app_ads_cost_krw{app="리뷰맵",campaign="전체",window="yesterday"}', text)


class AdsMoneySafetyTest(unittest.TestCase):
    REPORT = {"metadata": {"currencyCode": "KRW"}, "rowCount": 1,
              "rows": [{"dimensionValues": [{"value": "20260101"}, {"value": "a"}], "metricValues": [{"value": "10"}]}]}

    def test_accepts_requested_currency(self):
        self.assertEqual(exporter.report_rows(self.REPORT, "KRW", 10), [(["20260101", "a"], [10.0])])

    def test_wrong_currency_or_truncation_fails(self):
        with self.assertRaises(ValueError):
            exporter.report_rows(dict(self.REPORT, metadata={"currencyCode": "USD"}), "KRW", 10)
        with self.assertRaises(ValueError):
            exporter.report_rows(dict(self.REPORT, rowCount=11), "KRW", 10)

    def test_budget_values(self):
        out = exporter.budget_samples('{"앱-iOS": 100, "앱-안드로이드": 200}')
        self.assertEqual({l["campaign"]: v for _, l, v in out}, {"앱-iOS": 100, "앱-안드로이드": 200})
        for bad in ("{}", "[]", '{"a": 0}', '{"a": "100"}', '{"a": true}', "not json"):
            with self.assertRaises(ValueError, msg=bad):
                exporter.budget_samples(bad)

    def test_missing_budget_file_gives_no_metrics(self):
        self.assertEqual(exporter.collect_ads_budget({"adsBudget": "/nonexistent/budgets.json"}), [])


class AdsTxtTest(unittest.TestCase):
    def test_valid(self):
        self.assertTrue(exporter.ads_txt_ok(200, "text/plain; charset=utf-8", LINE, PUB))

    def test_duplicated_content_type_is_rejected(self):
        self.assertFalse(exporter.ads_txt_ok(200, "text/plain,text/plain", LINE, PUB))

    def test_commented_or_other_publisher_is_rejected(self):
        self.assertFalse(exporter.ads_txt_ok(200, "text/plain", "# " + LINE, PUB))
        self.assertFalse(exporter.ads_txt_ok(200, "text/plain", LINE.replace("8516", "0000"), PUB))


class RemoteConfigTest(unittest.TestCase):
    def numbers(self, values):
        template = {"parameters": {k: {"defaultValue": {"value": v}} for k, v in values.items()}}
        samples = exporter.remote_config_samples("a", template, ["ios"])
        return {s[1]["kind"]: s[2] for s in samples if s[0] == "app_version_number"}

    def test_min_version_ignored_when_force_update_off(self):
        values = {"ios_min_version": "9.0.0", "ios_latest_version": "2.2.0", "ios_force_update": "false"}
        self.assertEqual(self.numbers(values)["rc_min"], 0)

    def test_min_version_used_without_force_flag(self):
        self.assertEqual(self.numbers({"ios_min_version": "1.1.0"})["rc_min"], 1_001_000)

    def test_groups_and_types(self):
        template = {"parameterGroups": {"ads": {"parameters": {
            "show": {"defaultValue": {"value": "true"}}, "gap": {"defaultValue": {"value": "3"}},
        }}}}
        values = {s[1]["key"]: s[2] for s in exporter.remote_config_samples("a", template, [])
                  if s[0] == "app_remote_config_value"}
        self.assertEqual(values, {"show": 1, "gap": 3.0})


class AdmobTest(unittest.TestCase):
    def test_dates_end_yesterday_and_do_not_overlap(self):
        today = exporter.datetime(2026, 12, 3).date()
        self.assertEqual(exporter.admob_dates("7d", today), {
            "startDate": {"year": 2026, "month": 11, "day": 26}, "endDate": {"year": 2026, "month": 12, "day": 2}})
        self.assertEqual(exporter.admob_dates("prev7d", today)["endDate"], {"year": 2026, "month": 11, "day": 25})
        self.assertEqual(exporter.admob_dates("today", today), {
            "startDate": {"year": 2026, "month": 12, "day": 3}, "endDate": {"year": 2026, "month": 12, "day": 3}})
        self.assertEqual(exporter.admob_dates("all", today)["startDate"], {"year": 2025, "month": 1, "day": 1})
        self.assertEqual(exporter.admob_dates("all", today)["endDate"], {"year": 2026, "month": 12, "day": 3})

    def test_rows_to_samples(self):
        rows = [{
            "dimensionValues": {"APP": {"value": "a~1"}, "AD_UNIT": {"value": "a/1", "displayLabel": "배너"}},
            "metricValues": {"AD_REQUESTS": {"integerValue": "12"}, "ESTIMATED_EARNINGS": {"microsValue": "80000"}},
        }, {"dimensionValues": {"APP": {"value": "unknown"}}, "metricValues": {}}]
        samples = {s[0]: s for s in exporter.admob_samples(rows, {"a~1": ("리뷰맵", "ios")}, "7d")}
        self.assertEqual(samples["app_admob_requests"][1]["ad_unit"], "배너")
        self.assertEqual(samples["app_admob_requests"][2], 12)
        self.assertAlmostEqual(samples["app_admob_earnings_usd"][2], 0.08)
        self.assertEqual(samples["app_admob_impressions"][2], 0)


class Phase1Test(unittest.TestCase):
    def test_outdated_ratio(self):
        rows = [("2.2.0", 6), ("2.1.1", 2), ("2.3.0", 2)]
        self.assertAlmostEqual(exporter.outdated_ratio(rows, 2_002_000), 0.2)
        self.assertIsNone(exporter.outdated_ratio(rows, None))
        self.assertIsNone(exporter.outdated_ratio([], 2_002_000))

    def test_unknown_version_counts_as_old(self):
        self.assertEqual(exporter.outdated_ratio([("(not set)", 1)], 1), 1)

    def test_store_stage(self):
        app = {"released": ["ios"], "stage": {"android": "testing"}}
        self.assertEqual(exporter.store_stage(app, "ios", True), 3)
        self.assertEqual(exporter.store_stage(app, "ios", False), -1)
        self.assertEqual(exporter.store_stage(app, "android", False), 1)
        self.assertEqual(exporter.store_stage({}, "android", False), 0)

    def test_remember_reference(self):
        exporter.REFERENCE.clear()
        exporter.remember([("app_version_number", {"app": "a", "platform": "ios", "kind": "store"}, 5),
                           ("app_version_number", {"app": "a", "platform": "ios", "kind": "seen"}, 9)])
        self.assertEqual(exporter.REFERENCE, {("a", "ios"): {"store": 5}})

    def test_admob_daily(self):
        rows = [{"dimensionValues": {"DATE": {"value": "20261125"}, "APP": {"value": "x"}},
                 "metricValues": {"IMPRESSIONS": {"integerValue": "3"}, "ESTIMATED_EARNINGS": {"microsValue": "20000"}}}]
        s = exporter.admob_daily_samples(rows, {"x": ("리뷰맵", "ios")})
        self.assertEqual(s[0][1]["date"], "2026-11-25")
        self.assertEqual(s[0][2], 3)
        self.assertAlmostEqual(s[1][2], 0.02)


class RetentionTest(unittest.TestCase):
    def test_groups_by_source_and_day(self):
        rows = [
            (["d8", "0000", "Android", "google / cpc"], [4, 4]),
            (["d8", "0001", "Android", "google / cpc"], [2, 4]),
            (["d9", "0000", "Android", "google-play / organic"], [10, 10]),
            (["d9", "0007", "Android", "google-play / organic"], [1, 10]),
            (["d9", "0000", "web", "(direct) / (none)"], [5, 5]),
        ]
        s = {(m, l["source"], l.get("day")): v for m, l, v in exporter.retention_samples("a", ["android"], rows)}
        self.assertEqual(s[("app_retention_cohort_users", "ads", None)], 4)
        self.assertEqual(s[("app_retention_ratio", "ads", "1")], 0.5)
        self.assertEqual(s[("app_retention_ratio", "ads", "7")], 0)
        self.assertEqual(s[("app_retention_ratio", "other", "7")], 0.1)
        self.assertNotIn(("app_retention_cohort_users", "web", None), s)


class CountryFilterTest(unittest.TestCase):
    def test_filter_shapes(self):
        self.assertIsNone(exporter.ga4_filter())
        only = exporter.ga4_filter(countries=["South Korea"])
        self.assertEqual(only["filter"]["fieldName"], "country")
        both = exporter.ga4_filter(["first_open"], ["South Korea", "Japan"])
        names = [e["filter"]["fieldName"] for e in both["andGroup"]["expressions"]]
        self.assertEqual(names, ["eventName", "country"])

    def test_user_metrics_filtered_but_money_is_not(self):
        calls = []

        def fake_report(prop, dims, metrics, window, event_filter=None, currency=None, countries=None):
            calls.append((tuple(metrics), countries))
            return []

        old_report, old_cohort = exporter.ga4_report, exporter.ga4_cohort_rows
        cohort_countries = []
        exporter.ga4_report = fake_report
        exporter.ga4_cohort_rows = lambda prop, today, countries=None: cohort_countries.append(countries) or []
        try:
            exporter.collect_ga4({"name": "a", "ga4Property": "1", "platforms": ["android"],
                                  "googleAds": True, "countries": ["South Korea"]})
        finally:
            exporter.ga4_report, exporter.ga4_cohort_rows = old_report, old_cohort
        by_metric = {}
        for metrics, countries in calls:
            by_metric.setdefault(metrics[0], set()).add(tuple(countries or ()))
        for user_metric in ("activeUsers", "eventCount"):
            self.assertEqual(by_metric[user_metric], {("South Korea",)})
        for money_metric in ("publisherAdImpressions", "advertiserAdCost", "newUsers"):
            self.assertEqual(by_metric[money_metric], {()})
        self.assertEqual(cohort_countries, [["South Korea"]])


class RenderTest(unittest.TestCase):
    def test_escapes_labels(self):
        self.assertIn('v="a\\"b\\\\c\\n"', exporter.render([("m", {"v": 'a"b\\c\n'}, 1)]))


class CollectorTest(unittest.TestCase):
    def test_failure_keeps_previous_values(self):
        collector, app = exporter.Collector(), {"name": "a"}
        collector.run("s", app, lambda _: [("m", {}, 7)])

        def fail(_):
            raise RuntimeError("boom")

        collector.run("s", app, fail)
        text = collector.text()
        self.assertIn("m{} 7", text)
        self.assertIn('app_metrics_collect_ok{app="a",source="s"} 0', text)



class DailyLatestTest(unittest.TestCase):
    def test_latest_date_per_metric(self):
        public = [
            ("app_daily", {"date": "2026-11-27", "metric": "new_users", "series": "a"}, 3),
            ("app_daily", {"date": "2026-11-28", "metric": "new_users", "series": "b"}, 0),
            ("app_daily", {"date": "2026-11-26", "metric": "ad_impressions", "series": "a"}, 5),
            ("app_users", {"date": "2026-11-29"}, 1),
        ]
        self.assertEqual(exporter.daily_latest_samples(public), [
            ("app_daily_latest_info", {"metric": "ad_impressions", "date": "2026-11-26"}, 1),
            ("app_daily_latest_info", {"metric": "new_users", "date": "2026-11-28"}, 1),
        ])



class GcpCreditTest(unittest.TestCase):
    NOTE = {
        "budgetDisplayName": "gcp-free-credit",
        "costAmount": 300.5,
        "costIntervalStart": "2026-11-09T08:00:00Z",
        "budgetAmount": 1000,
        "budgetAmountType": "SPECIFIED_AMOUNT",
        "currencyCode": "KRW",
    }

    def message(self, note, published):
        import base64
        import json
        return {"ackId": published, "message": {"data": base64.b64encode(json.dumps(note).encode()).decode(), "publishTime": published}}

    def test_remaining_is_budget_minus_spent(self):
        values = {name: value for name, _, value in exporter.credit_samples(self.NOTE, 1.0)}
        self.assertEqual(values["gcp_credit_total_krw"], 1000)
        self.assertAlmostEqual(values["gcp_credit_remaining_krw"], 1000 - 300.5)
        self.assertEqual(values["gcp_credit_notification_timestamp_seconds"], 1.0)

    def test_net_ratio_scales_spent(self):
        values = {name: value for name, _, value in exporter.credit_samples(self.NOTE, 1.0, 0.5)}
        self.assertEqual(values["gcp_credit_gross_krw"], 300.5)
        self.assertAlmostEqual(values["gcp_credit_used_krw"], 150.25)
        self.assertAlmostEqual(values["gcp_credit_remaining_krw"], 1000 - 150.25)
        with self.assertRaises(ValueError):
            exporter.credit_samples(self.NOTE, 1.0, 0)

    def test_remaining_never_negative(self):
        values = {name: value for name, _, value in exporter.credit_samples({**self.NOTE, "costAmount": 5000}, 1.0)}
        self.assertEqual(values["gcp_credit_remaining_krw"], 0)

    def test_picks_latest_published(self):
        old = self.message({**self.NOTE, "costAmount": 1}, "2026-12-14T10:00:00.123Z")
        new = self.message({**self.NOTE, "costAmount": 2}, "2026-12-14T11:00:00Z")
        note, _ = exporter.latest_budget_note([new, old])
        self.assertEqual(note["costAmount"], 2)
        self.assertIsNone(exporter.latest_budget_note([]))

if __name__ == "__main__":
    unittest.main()
