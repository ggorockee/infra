"""앱 지표 수집기: GA4, Firebase Remote Config, 스토어, app-ads.txt → Prometheus.

표준 라이브러리만 사용한다(이미지 빌드 없이 ConfigMap으로 마운트).
인증은 GKE Workload Identity 메타데이터 토큰이며 키 파일을 쓰지 않는다.
설명 문서: claudedocs/3-모니터링/3.3-앱-광고-스토어-광고비-모니터링.md
"""

import base64
import json
import os
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

TOKEN_URL = (
    "http://metadata.google.internal/computeMetadata/v1/instance/service-accounts/default/token"
    "?scopes=https://www.googleapis.com/auth/analytics.readonly,"
    "https://www.googleapis.com/auth/cloud-platform"
)
# GA4 기간: 이름 → (시작, 끝). 오늘은 집계 중이라 항상 어제까지만 본다.
WINDOWS = {
    "1d": ("yesterday", "yesterday"),
    "7d": ("7daysAgo", "yesterday"),
    "prev7d": ("14daysAgo", "8daysAgo"),
    "28d": ("28daysAgo", "yesterday"),
}
EVENTS = [
    "first_open", "app_remove", "app_exception", "ad_impression", "ad_click",
    "app_open_ad_loaded", "app_open_ad_shown", "app_open_ad_load_failed", "app_open_ad_show_failed",
    "native_ad_loaded", "native_ad_load_failed", "banner_ad_load_failed",
]
USER_AGENT = "Mozilla/5.0 (compatible; app-metrics-exporter)"

HELP = {
    "app_active_users": "GA4 활성 사용자 수",
    "app_new_users": "GA4 신규 사용자 수",
    "app_sessions": "GA4 세션 수",
    "app_session_seconds": "GA4 평균 세션 시간(초)",
    "app_crash_free_users_ratio": "GA4 비정상 종료를 겪지 않은 사용자 비율",
    "app_crash_affected_users": "GA4 비정상 종료를 겪은 사용자 수",
    "app_version_users": "GA4 앱 버전별 활성 사용자 수 (최근 7일)",
    "app_events": "GA4 이벤트 수",
    "app_ad_impressions": "AdMob 광고 노출 수 (GA4 연동)",
    "app_ad_clicks": "AdMob 광고 클릭 수 (GA4 연동)",
    "app_ad_revenue_usd": "AdMob 예상 광고 수입 (USD, GA4 연동)",
    "app_ads_cost": "Google Ads 비용 (USD, GA4 연동)",
    "app_ads_clicks": "Google Ads 클릭 수 (GA4 연동)",
    "app_ads_impressions": "Google Ads 노출 수 (GA4 연동)",
    "app_ads_new_users": "첫 유입이 유료 광고(Paid/Google Ads)인 신규 사용자 수",
    "app_ads_cost_krw": "Google Ads 비용 (원, 부가세 별도, GA4 연동). window: today(집계 중)·yesterday·mtd(이번 달)·last_month",
    "app_ads_daily_budget_krw": "캠페인 하루 예산 (원). Git 밖 Secret 에 사람이 적은 값, 비용 이상 알림의 기준",
    "app_ads_daily_total_krw": "계정 광고비: date 그날 하루에 쓴 금액 (원, 누적 아님)",
    "app_ads_daily_campaign_krw": "캠페인 광고비: date 그날 하루에 쓴 금액 (원)",
    "app_ads_daily_mtd_krw": "계정 광고비 누적: 그 달 1일부터 date 까지 합산 (원)",
    "app_ads_daily_sum7_krw": "date 까지 최근 7일 광고비 합산 (원, 끝난 날만)",
    "app_ads_daily_campaign_sum7_krw": "캠페인별 date 까지 최근 7일 합산 (원, 끝난 날만)",
    "app_ads_daily_campaign_mtd_krw": "캠페인별 그 달 1일부터 date 까지 누적 (원)",
    "app_ads_daily_campaign_change_krw": "캠페인별 전날 대비 하루 광고비 증감액 (원, 끝난 날만)",
    "app_ads_daily_campaign_clicks": "캠페인별 클릭 수 (그날 하루)",
    "app_ads_daily_campaign_impressions": "캠페인별 노출 수 (그날 하루)",
    "app_ads_daily_campaign_cpc_krw": "캠페인별 클릭당 비용 (원, 그날 하루, 클릭이 있을 때만)",
    "app_ads_pace_campaign_krw": "캠페인별 날짜(dom)별 누적 광고비 (month: 이번 달·지난달)",
    "app_ads_campaign_change_krw": "캠페인별 기간 비교 증감액 (item day: 어제−그제, 7d: 최근 7일−그 전 7일, month: 지난달 같은 기간 대비)",
    "app_ads_campaign_share_ratio": "계정 합계에서 캠페인이 차지하는 비중 (합계가 0이면 없음)",
    "app_ads_daily_change_krw": "전날 대비 하루 광고비 증감액 (원, 끝난 날만)",
    "app_ads_daily_change_ratio": "전날 대비 하루 광고비 등락률 (전날이 1,000원 이상일 때만)",
    "app_ads_daily_clicks": "계정 광고 클릭 수 (그날 하루)",
    "app_ads_daily_impressions": "계정 광고 노출 수 (그날 하루)",
    "app_ads_daily_cpc_krw": "클릭당 비용 (원, 그날 하루, 클릭이 있을 때만)",
    "app_daily_latest_info": "일별 값(app_daily)의 metric 마다 값이 있는 가장 최근 날짜 표시. 값은 항상 1",
    "app_ads_today_info": "광고비 보고서의 오늘(한국 시간) 날짜 표시. 값은 항상 1, date·dom 라벨이 오늘",
    "app_ads_pace_krw": "날짜(dom)별 누적 광고비 비교: 이번 달·지난달·지금 예산대로 쓸 때",
    "app_ads_summary_krw": "계정 광고비 요약 (원). item 이 항목, period 가 실제 날짜",
    "app_ads_summary_change_krw": "기간 비교 증감액 (원). period 가 비교한 날짜",
    "app_ads_summary_ratio": "기간 비교 등락률(비교 대상 1,000원 이상일 때만)과 월 상한 사용률",
    "app_ads_campaign_krw": "캠페인별 광고비와 하루 예산 (원). item 이 기간",
    "app_ads_campaign_usage_ratio": "캠페인 광고비 ÷ 하루 예산",
    "app_ads_campaign_clicks": "캠페인 광고 클릭 수",
    "app_ads_campaign_impressions": "캠페인 광고 노출 수",
    "app_ads_campaign_cpc_krw": "캠페인 클릭당 비용 (원)",
    "app_ads_campaign_cpm_krw": "캠페인 노출 1,000회당 비용 (원)",
    "app_ads_campaign_ctr_ratio": "캠페인 클릭률 (클릭 ÷ 노출)",
    "app_ads_verdict": "광고비 판정 (0 정상, 1 확인, 2 주의, 3 즉시 조치, 4 자료 확인). 비용 기준이며 성과는 보지 않음",
    "app_ads_report_ok": "광고비 보고서 지표 계산 성공 여부",
    "app_remote_config_version": "Remote Config 템플릿 버전 번호",
    "app_remote_config_updated_timestamp_seconds": "Remote Config 마지막 변경 시각",
    "app_remote_config_value": "Remote Config 값 (참/거짓은 1/0, 숫자는 그대로)",
    "app_remote_config_info": "Remote Config 문자열 값 (값은 항상 1)",
    "app_version_number": "버전을 숫자로 바꾼 값 (x*1000000+y*1000+z)",
    "app_version_info": "버전 문자열 (값은 항상 1)",
    "app_store_listed": "스토어에 앱이 공개되어 있으면 1",
    "app_store_expected": "스토어에 공개되어 있어야 하는 앱이면 1",
    "app_store_rating": "App Store 평점",
    "app_store_rating_count": "App Store 평점 수",
    "app_ads_txt_ok": "app-ads.txt가 200, text/plain, 게시자 줄 포함이면 1",
    "app_daily": "일별 값 (최근 28일, date 라벨 YYYY-MM-DD, metric 라벨로 구분)",
    "app_store_stage": "스토어 단계 (3 공개, 2 심사 중, 1 테스트 중, 0 미출시, -1 공개여야 하는데 안 보임)",
    "app_outdated_users_ratio": "최근 7일 사용자 중 최신 버전(스토어 또는 Remote Config latest)보다 낮은 버전 비율",
    "app_known_issue": "이미 원인을 아는 알림 (값은 항상 1, note 라벨에 설명)",
    "app_admob_approval": "AdMob 앱 승인 상태 (3 준비됨, 2 검토 중, 1 조치 필요, 0 알 수 없음)",
    "app_admob_requests": "AdMob 광고 요청 수",
    "app_admob_matched": "AdMob 매칭된 요청 수",
    "app_admob_impressions": "AdMob 노출 수",
    "app_admob_clicks": "AdMob 클릭 수",
    "app_admob_earnings_usd": "AdMob 예상 수입 (USD). window: 1d·7d·prev7d·28d(어제까지), today(오늘, 집계 중), all(AdMob 기록 전체 누적)",
    "app_admob_period_info": "AdMob 기간 window의 실제 날짜 (start·end 라벨, 값은 항상 1). 대시보드 이름에 날짜를 붙일 때 쓴다",
    "gcp_credit_total_krw": "GCP 무료 크레딧 총액 (원, 결제 예산 금액)",
    "gcp_credit_gross_krw": "크레딧 기간 시작부터 쓴 GCP 비용 총액 (원, 모든 크레딧 차감 전, 결제 예산 알림 그대로)",
    "gcp_credit_net_ratio": "총액 중 무료 체험 크레딧이 내는 비율 (설정값, 콘솔 예산 지출 ÷ 총액)",
    "gcp_credit_used_krw": "무료 체험 크레딧 사용액 추정 (원, 총액 × net_ratio)",
    "gcp_credit_remaining_krw": "남은 GCP 무료 크레딧 (원, 총액 − 쓴 비용, 대략값)",
    "gcp_credit_start_timestamp_seconds": "크레딧 기간 시작 시각",
    "gcp_credit_notification_timestamp_seconds": "마지막 결제 예산 알림 발행 시각",
    "app_metrics_collect_ok": "마지막 수집 성공 여부",
    "app_metrics_last_success_timestamp_seconds": "마지막 수집 성공 시각",
}


def version_number(text):
    """'2.10.1' → 2010001. 숫자 세 자리 형식이 아니면 None."""
    match = re.fullmatch(r"(\d+)(?:\.(\d+))?(?:\.(\d+))?", (text or "").strip())
    if not match:
        return None
    major, minor, patch = (int(part or 0) for part in match.groups())
    return major * 1_000_000 + minor * 1_000 + patch


def escape(value):
    return str(value).replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")


def render(samples):
    """[(이름, 라벨 dict, 값)] → Prometheus 텍스트."""
    lines, seen = [], set()
    for name, labels, value in sorted(samples, key=lambda s: (s[0], sorted(s[1].items()))):
        if name not in seen:
            seen.add(name)
            lines.append(f"# HELP {name} {HELP.get(name, name)}")
            lines.append(f"# TYPE {name} gauge")
        text = ",".join(f'{key}="{escape(val)}"' for key, val in sorted(labels.items()))
        lines.append(f"{name}{{{text}}} {value}")
    return "\n".join(lines) + "\n"


def fetch(url, body=None, headers=None, timeout=30):
    request = urllib.request.Request(
        url,
        data=json.dumps(body).encode() if body is not None else None,
        headers={"User-Agent": USER_AGENT, **(headers or {})},
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return response.status, response.headers, response.read()


# 수집원끼리 공유하는 최신 버전 기준값 {(앱, 플랫폼): {"store": n, "rc_latest": n}}
REFERENCE = {}
STAGES = {"released": 3, "review": 2, "testing": 1, "none": 0}


def remember(samples):
    """버전 표본을 REFERENCE에 기록한다 (구버전 비율 계산용)."""
    for name, labels, value in samples:
        if name == "app_version_number" and labels.get("kind") in ("store", "rc_latest"):
            REFERENCE.setdefault((labels["app"], labels["platform"]), {})[labels["kind"]] = value
    return samples


def outdated_ratio(rows, reference):
    """[(버전 문자열, 사용자 수)] 중 기준보다 낮은 버전 사용자 비율. 계산할 수 없으면 None."""
    total = sum(users for _, users in rows)
    if not reference or total <= 0:
        return None
    old = sum(users for version, users in rows if (version_number(version) or 0) < reference)
    return old / total


def daily_label(text):
    """GA4 date(YYYYMMDD) → YYYY-MM-DD"""
    return f"{text[:4]}-{text[4:6]}-{text[6:8]}"


class Token:
    def __init__(self):
        self.value, self.expires = "", 0.0

    def header(self):
        if time.time() > self.expires - 120:
            _, _, raw = fetch(TOKEN_URL, headers={"Metadata-Flavor": "Google"})
            data = json.loads(raw)
            self.value = data["access_token"]
            self.expires = time.time() + data["expires_in"]
        return {"Authorization": "Bearer " + self.value, "Content-Type": "application/json"}


TOKEN = Token()


def ga4_filter(event_filter=None, countries=None):
    """GA4 dimensionFilter. countries가 있으면 그 나라 사용자만 센다.

    Play 출시 전 보고서 같은 자동 테스트 기기(미국·국가 없음, 업로드 날 몰림)가 신규 사용자로 잡혀
    잔존율이 0이 되던 문제(2026-12-01) 때문에 사용자 지표는 실제 사용자가 있는 나라로 한정한다.
    """
    parts = []
    if event_filter:
        parts.append({"filter": {"fieldName": "eventName", "inListFilter": {"values": list(event_filter)}}})
    if countries:
        parts.append({"filter": {"fieldName": "country", "inListFilter": {"values": list(countries)}}})
    if not parts:
        return None
    return parts[0] if len(parts) == 1 else {"andGroup": {"expressions": parts}}


def ga4_report(prop, dims, metrics, window, event_filter=None, currency=None, countries=None):
    """window: WINDOWS 이름 또는 (시작일, 종료일)."""
    start, end = WINDOWS[window] if isinstance(window, str) else window
    body = {
        "dateRanges": [{"startDate": start, "endDate": end}],
        "dimensions": [{"name": d} for d in dims],
        "metrics": [{"name": m} for m in metrics],
        "limit": 250 if isinstance(window, str) else 1000,
    }
    if currency:
        body["currencyCode"] = currency
    dim_filter = ga4_filter(event_filter, countries)
    if dim_filter:
        body["dimensionFilter"] = dim_filter
    _, _, raw = fetch(
        f"https://analyticsdata.googleapis.com/v1beta/properties/{prop}:runReport", body, TOKEN.header()
    )
    return report_rows(json.loads(raw), currency, body["limit"])


def report_rows(report, currency, limit):
    """runReport 응답 → [(차원 값, 지표 값)]. 금액을 요청했으면 통화와 잘림을 확인한다.

    틀린 금액을 보여주느니 실패로 처리한다 (수집 실패 알림이 울림).
    """
    if currency:
        got = report.get("metadata", {}).get("currencyCode")
        if got != currency:
            raise ValueError(f"GA4 통화가 {currency}가 아님: {got}")
        if report.get("rowCount", 0) > limit:
            raise ValueError(f"GA4 행이 잘림: {report['rowCount']} > {limit}")
    return [
        (
            [d["value"] for d in row.get("dimensionValues", [])],
            [float(m["value"]) for m in row["metricValues"]],
        )
        for row in report.get("rows", [])
    ]


ADS_DAILY_DAYS = 28
# 광고비는 "첫 유입 캠페인" 기준으로만 나온다. sessionGoogleAdsCampaignName 은 앱 캠페인에서 행이 없어
# 비용이 0으로 보였다 (2026-11-28, 결제 화면과 대조해 확인)
ADS_CAMPAIGN_DIMENSION = "firstUserGoogleAdsCampaignName"


def own_campaign(app_name, campaign):
    """이 앱의 캠페인인지. 같은 Google Ads 계정을 연결한 GA4 속성에는 다른 앱 캠페인도 나온다.
    캠페인 이름은 "<앱 이름>-<플랫폼>" 규칙."""
    return campaign.startswith(app_name)


# 광고비 보고서: 비교 대상(이전 값)이 이보다 작으면 등락률이 크게 튀어 판단을 흐리므로 내지 않는다
ADS_COMPARE_MIN_WON = 1000
ADS_STALE_SECONDS = 3600
# 판정 기준은 Ads* 알림 기준과 같아야 한다 (kube-prometheus-stack override)
ADS_WARN_RATIO, ADS_CRITICAL_RATIO, ADS_MONTH_DAYS, ADS_VAT = 1.5, 2.2, 30.4, 1.1
ADS_ACCOUNT = "계정 전체"
ADS_VERDICT_ACTIONS = {
    0: "그대로 두기",
    1: "Google Ads에서 게재 상태·예산·입찰 확인",
    2: "예산 낮추기 또는 일시중지 검토, 내일 다시 확인",
    3: "지금 Google Ads에서 일시중지 검토",
    4: "Google Ads 화면에서 직접 확인",
}


def ads_cost_periods(today):
    """원화 광고비를 합칠 기간: 이름 → (첫날, 끝날)."""
    first = today.replace(day=1)
    last_month_end = first - timedelta(days=1)
    return {
        "today": (today, today),
        "yesterday": (today - timedelta(days=1), today - timedelta(days=1)),
        "mtd": (first, today),
        "last_month": (last_month_end.replace(day=1), last_month_end),
    }


def ads_cost_samples(name, rows, today, first=None):
    """GA4 [date, 캠페인] × [광고비(원), 클릭, 노출] 행 → 기간별·캠페인별 합계와 최근 28일 일별 값.

    이름이 _ 로 시작하는 표본은 계정 전체 보고서(ads_report_samples)의 재료이며 노출하지 않는다.
    first 는 행을 조회한 첫날이다.

    캠페인별 값은 보이는 캠페인 전부(계정 합계는 대시보드에서 캠페인 중복을 제거해 더함),
    "전체"와 일별 값은 이 앱의 캠페인만 합친다. 광고비가 없으면 GA4는 행을 주지 않으므로 0으로 채운다.
    """
    spent = [
        (datetime.strptime(day, "%Y%m%d").date(), campaign, vals[0])
        for (day, campaign), vals in rows
        if campaign != "(not set)"
    ]
    own = [(day, cost) for day, campaign, cost in spent if own_campaign(name, campaign)]
    out = []
    for window, (start, end) in ads_cost_periods(today).items():
        by_campaign = {}
        for day, campaign, cost in spent:
            if start <= day <= end:
                by_campaign[campaign] = by_campaign.get(campaign, 0) + cost
        for campaign, cost in by_campaign.items():
            out.append(("app_ads_cost_krw", {"app": name, "window": window, "campaign": campaign}, cost))
        out.append(("app_ads_cost_krw", {"app": name, "window": window, "campaign": "전체"},
                    sum(cost for day, cost in own if start <= day <= end)))
    for back in range(ADS_DAILY_DAYS):
        day = today - timedelta(days=back)
        labels = {"app": name, "date": day.isoformat(), "metric": "ads_cost_krw", "series": name}
        out.append(("app_daily", labels, sum(cost for d, cost in own if d == day)))
    first = first or ads_report_start(today)
    out.append(("_ads_range", {"app": name, "today": today.isoformat(), "first": first.isoformat()}, 1))
    for (day, campaign), vals in rows:
        if campaign != "(not set)":
            values = (list(vals) + [0.0, 0.0])[:3]
            labels = {"app": name, "date": daily_label(day), "campaign": campaign}
            out.append(("_ads_day", labels, tuple(values)))
    return out


def ads_report_start(today):
    """보고서 조회 첫날: 지난달 1일 (지난달 전체 비교와 최근 28일을 모두 덮음)."""
    return min(ads_cost_periods(today)["last_month"][0], today - timedelta(days=ADS_DAILY_DAYS - 1))


def ads_window_periods(today):
    """GA4 요약 창(1d·7d·prev7d·28d)에 대응하는 실제 날짜 구간(어제까지)."""
    return {
        "1d": (today - timedelta(days=1), today - timedelta(days=1)),
        "7d": (today - timedelta(days=7), today - timedelta(days=1)),
        "prev7d": (today - timedelta(days=14), today - timedelta(days=8)),
        "28d": (today - timedelta(days=28), today - timedelta(days=1)),
    }


def ads_window_samples(name, rows, today):
    """GA4 [date, 캠페인] × [광고비(USD), 클릭, 노출] 행 → 창별(1d·7d·prev7d·28d) 지표.

    firstUserGoogleAdsCampaignName 차원을 짧은 기간(yesterday·7daysAgo)으로 조회하면 해당 기간에
    광고 유입 신규 사용자가 0명일 때 GA4가 광고비 행까지 빈 결과로 돌려준다(2026-11-30 확인).
    따라서 넓은 구간(ads_report_start~today)을 날짜별로 한 번에 받아 창별로 직접 합산한다.
    """
    parsed = [
        (datetime.strptime(day, "%Y%m%d").date(), campaign, (list(vals) + [0.0, 0.0])[:3])
        for (day, campaign), vals in rows
        if own_campaign(name, campaign)
    ]
    out = []
    for window, (start, end) in ads_window_periods(today).items():
        by_campaign = {}
        for day, campaign, vals in parsed:
            if start <= day <= end:
                old = by_campaign.get(campaign, [0.0, 0.0, 0.0])
                by_campaign[campaign] = [a + b for a, b in zip(old, vals)]
        total = [0.0, 0.0, 0.0]
        for campaign, vals in sorted(by_campaign.items()):
            total = [a + b for a, b in zip(total, vals)]
            labels = {"app": name, "window": window, "campaign": campaign}
            out += [
                ("app_ads_cost", labels, vals[0]),
                ("app_ads_clicks", labels, vals[1]),
                ("app_ads_impressions", labels, vals[2]),
            ]
        labels = {"app": name, "window": window, "campaign": "전체"}
        out += [
            ("app_ads_cost", labels, total[0]),
            ("app_ads_clicks", labels, total[1]),
            ("app_ads_impressions", labels, total[2]),
        ]
    return out


def collect_ads_cost(app):
    """원화 광고비. 다른 GA4 지표와 따로, 더 자주 모은다 (비용 이상을 빨리 알아야 함)."""
    today = datetime.now(KST).date()
    start = ads_report_start(today)
    rows = ga4_report(
        app["ga4Property"], ["date", ADS_CAMPAIGN_DIMENSION],
        ["advertiserAdCost", "advertiserAdClicks", "advertiserAdImpressions"],
        (start.isoformat(), today.isoformat()), currency="KRW",
    )
    return ads_cost_samples(app["name"], rows, today, start)


def budget_samples(text):
    """{"캠페인 이름": 하루 예산(원)} JSON → 지표. 형식이 틀리면 예외 (수집 실패 알림)."""
    budgets = json.loads(text)
    if not isinstance(budgets, dict) or not budgets:
        raise ValueError("예산은 {캠페인: 원} 객체여야 함")
    out = []
    for campaign, won in budgets.items():
        if isinstance(won, bool) or not isinstance(won, (int, float)) or won <= 0:
            raise ValueError(f"{campaign}: 하루 예산은 0보다 큰 수여야 함")
        out.append(("app_ads_daily_budget_krw", {"campaign": campaign}, won))
    return out


def collect_ads_budget(account):
    path = account["adsBudget"]
    if not os.path.exists(path):
        return []  # Secret 이 없으면 지표를 내지 않음 → AdsBudgetNotConfigured 알림
    with open(path, encoding="utf-8") as file:
        return budget_samples(file.read())


def ads_day_text(day):
    return f"{day:%m-%d} 하루"


def ads_range_text(start, end):
    """합산 기간은 하루뿐이어도 "합산"으로 적어 하루치와 구분한다."""
    return f"{start:%m-%d}~{end:%m-%d} 합산 ({(end - start).days + 1}일)"


def ads_verdict(today_cost, yesterday_cost, budget, stale, has_budgets):
    """캠페인 하나의 (단계, 이유). 비용만 본다."""
    if stale:
        return 4, "광고비 수집이 실패했거나 1시간 넘게 멈춤"
    if not has_budgets:
        return 4, "예산 기준이 없어 판정할 수 없음"
    if budget is None:
        if today_cost > 0 or yesterday_cost > 0:
            return 3, "예산 목록에 없는 캠페인에서 비용 발생"
        return 0, "최근 이틀 비용 없음"
    today_ratio, yesterday_ratio = today_cost / budget, yesterday_cost / budget
    if today_ratio > ADS_CRITICAL_RATIO:
        return 3, f"오늘 하루 예산의 {today_ratio:.0%} 사용"
    if today_ratio > ADS_WARN_RATIO:
        return 2, f"오늘 하루 예산의 {today_ratio:.0%} 사용"
    if yesterday_ratio > ADS_WARN_RATIO:
        return 2, f"어제 하루 예산의 {yesterday_ratio:.0%} 사용"
    if today_cost == 0 and yesterday_cost == 0:
        return 1, "어제·오늘 비용 0 (광고가 나가지 않음)"
    return 0, f"예산 범위 안 (어제 {yesterday_ratio:.0%})"


def ads_report_samples(hidden, budgets, stale):
    """계정 전체 광고비 보고서 지표.

    hidden: ads_cost_samples 의 _ads_range·_ads_day 표본(앱마다). 같은 Google Ads 계정을 여러 GA4
    속성이 보여주므로 (날짜, 캠페인)은 가장 큰 값 하나만 센다. budgets: {캠페인: 하루 예산(원)}.
    등락률·평균은 끝난 날만 비교한다 (오늘은 집계 중이라 낮게 보임).
    """
    ranges = [labels for name, labels, _ in hidden if name == "_ads_range"]
    if not ranges:
        return []
    latest = max(ranges, key=lambda labels: labels["today"])
    today, first = date.fromisoformat(latest["today"]), date.fromisoformat(latest["first"])
    cells = {}
    for name, labels, values in hidden:
        if name == "_ads_day":
            key = (date.fromisoformat(labels["date"]), labels["campaign"])
            old = cells.get(key, (0.0, 0.0, 0.0))
            cells[key] = tuple(max(a, b) for a, b in zip(old, values))
    campaigns = sorted({c for (_, c), v in cells.items() if v[0] > 0} | set(budgets))

    by_day = {}
    for (day, campaign), values in cells.items():
        by_day.setdefault(day, {})[campaign] = values

    def total(start, end, index=0, campaign=None):
        result = 0
        day = start
        while day <= end:
            found = by_day.get(day, {})
            if campaign is None:
                result += sum(values[index] for values in found.values())
            elif campaign in found:
                result += found[campaign][index]
            day += timedelta(days=1)
        return result

    out = []
    one = timedelta(days=1)
    month_first = today.replace(day=1)
    month_end = (month_first + timedelta(days=32)).replace(day=1) - one
    last_month_end = month_first - one
    last_month_first = last_month_end.replace(day=1)
    yesterday = today - one
    budget_sum = sum(budgets.values())

    # 날짜별: 하루치와 누적
    day = first
    while day <= today:
        labels = {"date": day.isoformat(), "day": f"{day:%m-%d}"}
        cost, clicks = total(day, day), total(day, day, 1)
        out += [
            ("app_ads_daily_total_krw", labels, cost),
            ("app_ads_daily_mtd_krw", labels, total(day.replace(day=1), day)),
            ("app_ads_daily_clicks", labels, clicks),
            ("app_ads_daily_impressions", labels, total(day, day, 2)),
        ]
        for c in campaigns:
            by = {**labels, "campaign": c}
            c_cost, c_clicks = total(day, day, 0, c), total(day, day, 1, c)
            out += [
                ("app_ads_daily_campaign_krw", by, c_cost),
                ("app_ads_daily_campaign_mtd_krw", by, total(day.replace(day=1), day, 0, c)),
                ("app_ads_daily_campaign_clicks", by, c_clicks),
                ("app_ads_daily_campaign_impressions", by, total(day, day, 2, c)),
            ]
            if c_clicks > 0:
                out.append(("app_ads_daily_campaign_cpc_krw", by, c_cost / c_clicks))
            if first < day < today:
                out.append(("app_ads_daily_campaign_change_krw", by, c_cost - total(day - one, day - one, 0, c)))
            if day < today and (day - first).days >= 6:
                out.append(("app_ads_daily_campaign_sum7_krw", by, total(day - 6 * one, day, 0, c)))
        if clicks > 0:
            out.append(("app_ads_daily_cpc_krw", labels, cost / clicks))
        if first < day < today:
            before = total(day - one, day - one)
            out.append(("app_ads_daily_change_krw", labels, cost - before))
            if before >= ADS_COMPARE_MIN_WON:
                out.append(("app_ads_daily_change_ratio", labels, (cost - before) / before))
        if day < today and (day - first).days >= 6:
            out.append(("app_ads_daily_sum7_krw", labels, total(day - 6 * one, day)))
        day += one

    # 대시보드가 날짜 차트·표에서 오늘 칸을 강조할 때 쓰는 표시 (값 1, 오늘 날짜 하나만)
    out.append(("app_ads_today_info", {"date": today.isoformat(), "dom": f"{today.day:02d}"}, 1))

    # 날짜(일)별 누적 곡선: 이번 달·지난달·지금 예산대로
    for series, start, end in (("이번 달 누적", month_first, today), ("지난달 누적", last_month_first, last_month_end)):
        for offset in range((end - start).days + 1):
            day = start + timedelta(days=offset)
            dom = f"{day.day:02d}"
            out.append(("app_ads_pace_krw", {"dom": dom, "series": series}, total(start, day)))
            month = series.removesuffix(" 누적")
            out += [("app_ads_pace_campaign_krw", {"dom": dom, "campaign": c, "month": month},
                     total(start, day, 0, c)) for c in campaigns]
    if budgets:
        for number in range(1, month_end.day + 1):
            labels = {"dom": f"{number:02d}", "series": "지금 예산대로 쓰면"}
            out.append(("app_ads_pace_krw", labels, budget_sum * number))

    # 요약
    def summary(item, value, period):
        out.append(("app_ads_summary_krw", {"item": item, "period": period}, value))

    last7 = (today - 7 * one, yesterday)
    prev7 = (today - 14 * one, today - 8 * one)
    mtd = total(month_first, today)
    per_day = total(*last7) / 7  # 월말 예상 계산에만 사용
    summary("today", total(today, today), ads_day_text(today))
    summary("yesterday", total(yesterday, yesterday), ads_day_text(yesterday))
    summary("day_before", total(today - 2 * one, today - 2 * one), ads_day_text(today - 2 * one))
    summary("last7", total(*last7), ads_range_text(*last7))
    summary("prev7", total(*prev7), ads_range_text(*prev7))
    summary("mtd", mtd, ads_range_text(month_first, today))
    summary("billing", mtd * ADS_VAT, ads_range_text(month_first, today))
    summary("last_month", total(last_month_first, last_month_end), ads_range_text(last_month_first, last_month_end))
    done = total(month_first, yesterday) if today > month_first else 0
    remaining = (month_end - today).days + 1
    end_text = f"{month_end:%m-%d} 월말까지 합산"
    summary("forecast_pace", max(mtd, done + per_day * remaining), end_text)
    if budgets:
        summary("forecast_budget", max(mtd, done + budget_sum * remaining), end_text)
        summary("monthly_cap", ADS_MONTH_DAYS * budget_sum, "월 상한 (하루 예산 합 × 30.4)")
        summary("budget_total", budget_sum, "지금 하루 예산 합")
        summary("budget_to_date", budget_sum * today.day, f"{ads_range_text(month_first, today)} · 지금 예산대로")
        out.append(("app_ads_summary_ratio", {"item": "month_cap_usage", "period": ads_range_text(month_first, today)},
                    mtd / (ADS_MONTH_DAYS * budget_sum)))

    # 기간 비교
    comparisons = [
        ("yesterday_vs_day_before", (yesterday, yesterday), (today - 2 * one, today - 2 * one)),
        ("last7_vs_prev7", last7, prev7),
    ]
    if today > month_first:
        same_end = min(last_month_first + timedelta(days=yesterday.day - 1), last_month_end)
        comparisons.append(("mtd_vs_last_month", (month_first, yesterday), (last_month_first, same_end)))
        summary("mtd_complete", done, ads_range_text(month_first, yesterday))
        summary("last_month_same", total(last_month_first, same_end), ads_range_text(last_month_first, same_end))

    def span(start, end):
        return f"{start:%m-%d}" if start == end else f"{start:%m-%d}~{end:%m-%d}"

    for item, now_range, base_range in comparisons:
        current, base = total(*now_range), total(*base_range)
        labels = {"item": item, "period": f"{span(*now_range)} vs {span(*base_range)}"}
        out.append(("app_ads_summary_change_krw", labels, current - base))
        if base >= ADS_COMPARE_MIN_WON:
            out.append(("app_ads_summary_ratio", labels, (current - base) / base))

    # 캠페인별
    windows = {
        "today": (today, today),
        "yesterday": (yesterday, yesterday),
        "day_before": (today - 2 * one, today - 2 * one),
        "last7": last7,
        "prev7": prev7,
        "mtd": (month_first, today),
        "last_month": (last_month_first, last_month_end),
    }
    for campaign in campaigns:
        budget = budgets.get(campaign)
        for item, (start, end) in windows.items():
            labels = {"campaign": campaign, "item": item}
            cost = total(start, end, 0, campaign)
            clicks, shown = total(start, end, 1, campaign), total(start, end, 2, campaign)
            out += [
                ("app_ads_campaign_krw", labels, cost),
                ("app_ads_campaign_clicks", labels, clicks),
                ("app_ads_campaign_impressions", labels, shown),
            ]
            if clicks > 0:
                out.append(("app_ads_campaign_cpc_krw", labels, cost / clicks))
            if shown > 0:
                out.append(("app_ads_campaign_cpm_krw", labels, cost / shown * 1000))
                out.append(("app_ads_campaign_ctr_ratio", labels, clicks / shown))
            if budget and item in ("today", "yesterday"):
                out.append(("app_ads_campaign_usage_ratio", labels, cost / budget))
        if budget:
            out.append(("app_ads_campaign_krw", {"campaign": campaign, "item": "budget"}, budget))
            out.append(("app_ads_campaign_krw", {"campaign": campaign, "item": "budget_to_date"},
                        budget * today.day))
        for item, now_range, base_range in (("day", windows["yesterday"], windows["day_before"]),
                                            ("7d", last7, prev7)):
            difference = total(*now_range, 0, campaign) - total(*base_range, 0, campaign)
            out.append(("app_ads_campaign_change_krw", {"campaign": campaign, "item": item}, difference))
        done_here = total(month_first, yesterday, 0, campaign) if today > month_first else 0
        spent_here = total(month_first, today, 0, campaign)
        projected = max(spent_here, done_here + total(*last7, 0, campaign) / 7 * remaining)
        by_item = [("forecast_pace", projected)]
        if budget:
            by_item.append(("forecast_budget", max(spent_here, done_here + budget * remaining)))
            out.append(("app_ads_campaign_usage_ratio", {"campaign": campaign, "item": "month_cap"},
                        spent_here / (ADS_MONTH_DAYS * budget)))
        if today > month_first:
            same = total(last_month_first, same_end, 0, campaign)
            by_item.append(("last_month_same", same))
            out.append(("app_ads_campaign_change_krw", {"campaign": campaign, "item": "month"}, done_here - same))
        out += [("app_ads_campaign_krw", {"campaign": campaign, "item": item}, value) for item, value in by_item]
        for item, (start, end) in windows.items():
            whole = total(start, end)
            if whole > 0:
                out.append(("app_ads_campaign_share_ratio", {"campaign": campaign, "item": item},
                            total(start, end, 0, campaign) / whole))
        level, reason = ads_verdict(
            total(today, today, 0, campaign), total(yesterday, yesterday, 0, campaign),
            budget, stale, bool(budgets),
        )
        out.append(("app_ads_verdict",
                    {"campaign": campaign, "reason": reason, "action": ADS_VERDICT_ACTIONS[level]}, level))

    if stale:
        level, reason = 4, "광고비 수집이 실패했거나 1시간 넘게 멈춤"
    elif not budgets:
        level, reason = 4, "예산 기준이 없어 판정할 수 없음"
    else:
        used = mtd / (ADS_MONTH_DAYS * budget_sum)
        level, reason = (3, f"이번 달 누적이 월 상한의 {used:.0%}") if used > 1 else (0, f"이번 달 누적은 월 상한의 {used:.0%}")
    out.append(("app_ads_verdict",
                {"campaign": ADS_ACCOUNT, "reason": reason, "action": ADS_VERDICT_ACTIONS[level]}, level))
    return out


PAID_SOURCES = ("google / cpc", "google / paid")


def retention_samples(name, platforms, rows):
    """GA4 코호트 행 → 유입(광고/그 외)·플랫폼별 1일·7일 잔존율.

    rows: ([cohort, nthDay, platform, source], [activeUsers, totalUsers]).
    코호트 크기는 0일째 사용자 수, 잔존은 n일째 다시 쓴 사용자 수. 0일째가 없으면 내보내지 않는다.
    """
    base, kept = {}, {}
    for (cohort, nth, platform, source), (active, _total) in rows:
        platform = platform.lower()
        if platform not in platforms:
            continue
        group = "ads" if source.lower() in PAID_SOURCES else "other"
        day = int(nth)
        if day == 0:
            base[(platform, group)] = base.get((platform, group), 0) + active
        elif day in (1, 7):
            kept[(platform, group, day)] = kept.get((platform, group, day), 0) + active
    out = []
    for (platform, group), users in base.items():
        labels = {"app": name, "platform": platform, "source": group}
        out.append(("app_retention_cohort_users", labels, users))
        for day in (1, 7):
            ratio = kept.get((platform, group, day), 0) / users if users else 0
            out.append(("app_retention_ratio", dict(labels, day=str(day)), ratio))
    return out


def ga4_cohort_rows(prop, today, countries=None):
    """8~28일 전에 처음 들어온 사용자의 일별 코호트(0~7일째). countries가 있으면 그 나라 사용자만."""
    cohorts = [
        {"name": f"d{k}", "dimension": "firstSessionDate",
         "dateRange": {"startDate": str(today - timedelta(days=k)), "endDate": str(today - timedelta(days=k))}}
        for k in range(8, 29)
    ]
    body = {
        "dimensions": [{"name": d} for d in ("cohort", "cohortNthDay", "platform", "firstUserSourceMedium")],
        "metrics": [{"name": "cohortActiveUsers"}, {"name": "cohortTotalUsers"}],
        "cohortSpec": {"cohorts": cohorts, "cohortsRange": {"granularity": "DAILY", "startOffset": 0, "endOffset": 7}},
        "limit": 10000,
    }
    dim_filter = ga4_filter(countries=countries)
    if dim_filter:
        body["dimensionFilter"] = dim_filter
    _, _, raw = fetch(
        f"https://analyticsdata.googleapis.com/v1beta/properties/{prop}:runReport", body, TOKEN.header()
    )
    return [
        ([d["value"] for d in row["dimensionValues"]], [float(m["value"]) for m in row["metricValues"]])
        for row in json.loads(raw).get("rows", [])
    ]


def collect_ga4(app):
    prop, name, out = app["ga4Property"], app["name"], []
    platforms = app["platforms"]
    # 사용자 지표(활성·신규·세션·비정상 종료·이벤트·잔존·버전)만 실제 사용자 나라로 한정. 광고 수입·광고비는 그대로
    countries = app.get("countries")

    for window in ("1d", "7d", "prev7d", "28d"):
        rows = ga4_report(
            prop, ["platform"],
            ["activeUsers", "newUsers", "sessions", "averageSessionDuration", "crashAffectedUsers", "crashFreeUsersRate"],
            window, countries=countries,
        )
        found = {dims[0].lower(): vals for dims, vals in rows}
        for platform in platforms:
            users, new, sessions, seconds, crashed, free = found.get(platform, [0, 0, 0, 0, 0, 0])
            labels = {"app": name, "platform": platform, "window": window}
            out += [
                ("app_active_users", labels, users),
                ("app_new_users", labels, new),
                ("app_sessions", labels, sessions),
                ("app_session_seconds", labels, seconds),
            ]
            # Crashlytics가 없는 앱은 GA4가 항상 100%로 보여 오해를 주고,
            # 사용자가 없으면 비율이 0%로 보여 오탐이 되므로 내보내지 않는다
            if app.get("crashlytics") and users > 0:
                out += [
                    ("app_crash_affected_users", labels, crashed),
                    ("app_crash_free_users_ratio", labels, free),
                ]

        # 광고 수입: 광고 단위별. 노출이 없는 (not set) 행은 제외
        ads = ga4_report(
            prop, ["platform", "adUnitName"],
            ["publisherAdImpressions", "publisherAdClicks", "totalAdRevenue"], window,
        )
        totals = {platform: [0.0, 0.0, 0.0] for platform in platforms}
        for (platform, unit), vals in ads:
            platform = platform.lower()
            if platform not in totals:
                continue
            totals[platform] = [a + b for a, b in zip(totals[platform], vals)]
            if unit != "(not set)":
                labels = {"app": name, "platform": platform, "window": window, "ad_unit": unit}
                out += [
                    ("app_ad_impressions", labels, vals[0]),
                    ("app_ad_clicks", labels, vals[1]),
                    ("app_ad_revenue_usd", labels, vals[2]),
                ]
        for platform, vals in totals.items():
            labels = {"app": name, "platform": platform, "window": window, "ad_unit": "전체"}
            out += [
                ("app_ad_impressions", labels, vals[0]),
                ("app_ad_clicks", labels, vals[1]),
                ("app_ad_revenue_usd", labels, vals[2]),
            ]

        events = ga4_report(prop, ["platform", "eventName"], ["eventCount"], window, EVENTS, countries=countries)
        counted = {(p.lower(), e): vals[0] for (p, e), vals in events}
        for platform in platforms:
            for event in EVENTS:
                labels = {"app": name, "platform": platform, "window": window, "event": event}
                out.append(("app_events", labels, counted.get((platform, event), 0)))

        if app.get("googleAds"):
            paid = ga4_report(prop, ["firstUserSourceMedium"], ["newUsers"], window)
            count = sum(vals[0] for (source,), vals in paid if source.lower() in PAID_SOURCES)
            out.append(("app_ads_new_users", {"app": name, "window": window}, count))

    today = datetime.now(KST).date()
    if app.get("googleAds"):
        start = ads_report_start(today)
        spend = ga4_report(
            prop, ["date", ADS_CAMPAIGN_DIMENSION],
            ["advertiserAdCost", "advertiserAdClicks", "advertiserAdImpressions"],
            (start.isoformat(), today.isoformat()), currency="USD",
        )
        out += ads_window_samples(name, spend, today)

    out += retention_samples(name, platforms, ga4_cohort_rows(prop, today, countries))

    daily_metrics = ["activeUsers", "newUsers"] + (["crashFreeUsersRate"] if app.get("crashlytics") else [])
    names = {"activeUsers": "active_users", "newUsers": "new_users", "crashFreeUsersRate": "crash_free_users_ratio"}
    for (day, platform), vals in ga4_report(prop, ["date", "platform"], daily_metrics, "28d", countries=countries):
        platform = platform.lower()
        if platform not in platforms:
            continue
        for metric, value in zip(daily_metrics, vals):
            labels = {"app": name, "platform": platform, "date": daily_label(day),
                      "metric": names[metric], "series": f"{name} {platform}"}
            out.append(("app_daily", labels, value))

    newest, by_platform = {}, {}
    for (platform, version), vals in ga4_report(prop, ["platform", "appVersion"], ["activeUsers"], "7d", countries=countries):
        platform = platform.lower()
        if platform not in platforms:
            continue
        out.append(("app_version_users", {"app": name, "platform": platform, "version": version}, vals[0]))
        by_platform.setdefault(platform, []).append((version, vals[0]))
        number = version_number(version)
        if number is not None:
            newest[platform] = max(newest.get(platform, 0), number)
    for platform, number in newest.items():
        out.append(("app_version_number", {"app": name, "platform": platform, "kind": "seen"}, number))
    for platform, rows in by_platform.items():
        ref = REFERENCE.get((name, platform), {})
        ratio = outdated_ratio(rows, ref.get("store") or ref.get("rc_latest"))
        if ratio is not None:
            out.append(("app_outdated_users_ratio", {"app": name, "platform": platform}, ratio))
    return out


def collect_remote_config(app):
    name, project = app["name"], app["firebaseProject"]
    _, _, raw = fetch(
        f"https://firebaseremoteconfig.googleapis.com/v1/projects/{project}/remoteConfig", headers=TOKEN.header()
    )
    return remember(remote_config_samples(name, json.loads(raw), app["platforms"]))


def remote_config_samples(name, template, platforms):
    values = dict(template.get("parameters", {}))
    for group in template.get("parameterGroups", {}).values():
        values.update(group.get("parameters", {}))
    values = {key: p.get("defaultValue", {}).get("value", "") for key, p in values.items()}

    out, labels = [], {"app": name}
    version = template.get("version", {})
    out.append(("app_remote_config_version", labels, int(version.get("versionNumber", 0))))
    if version.get("updateTime"):
        stamp = datetime.fromisoformat(version["updateTime"].replace("Z", "+00:00")).timestamp()
        out.append(("app_remote_config_updated_timestamp_seconds", labels, stamp))
    for key, value in values.items():
        if value in ("true", "false"):
            out.append(("app_remote_config_value", {**labels, "key": key}, int(value == "true")))
        elif re.fullmatch(r"-?\d+(\.\d+)?", value):
            out.append(("app_remote_config_value", {**labels, "key": key}, float(value)))
        out.append(("app_remote_config_info", {**labels, "key": key, "value": value}, 1))

    for platform in platforms:
        for kind, key in (("rc_latest", "latest_version"), ("rc_min", "min_version")):
            text = values.get(f"{platform}_{key}", "")
            # 리뷰맵은 force_update가 꺼져 있으면 min_version이 적용되지 않는다
            if kind == "rc_min" and values.get(f"{platform}_force_update") == "false":
                text = "0.0.0"
            number = version_number(text)
            if number is not None:
                out.append(("app_version_number", {**labels, "platform": platform, "kind": kind}, number))
                out.append(("app_version_info", {**labels, "platform": platform, "kind": kind, "version": text}, 1))
    return out


def collect_stores(app):
    name, out = app["name"], []
    ios, android = app.get("appStoreId"), app.get("playPackage")
    if ios:
        _, _, raw = fetch(f"https://itunes.apple.com/lookup?id={ios}&country=kr")
        results = json.loads(raw).get("results", [])
        labels = {"app": name, "platform": "ios"}
        out.append(("app_store_listed", labels, int(bool(results))))
        out.append(("app_store_expected", labels, int("ios" in app.get("released", []))))
        out.append(("app_store_stage", labels, store_stage(app, "ios", bool(results))))
        if results:
            info = results[0]
            out.append(("app_store_rating", labels, info.get("averageUserRating", 0)))
            out.append(("app_store_rating_count", labels, info.get("userRatingCount", 0)))
            number = version_number(info.get("version"))
            if number is not None:
                out.append(("app_version_number", {**labels, "kind": "store"}, number))
                out.append(("app_version_info", {**labels, "kind": "store", "version": info["version"]}, 1))
    if android:
        try:
            status, _, _ = fetch(f"https://play.google.com/store/apps/details?id={android}&hl=ko&gl=KR")
        except urllib.error.HTTPError as error:
            # 404는 "공개 안 됨". 그 밖의 오류는 수집 실패로 처리해 잘못된 0을 남기지 않는다
            if error.code != 404:
                raise
            status = 404
        labels = {"app": name, "platform": "android"}
        out.append(("app_store_listed", labels, int(status == 200)))
        out.append(("app_store_expected", labels, int("android" in app.get("released", []))))
        out.append(("app_store_stage", labels, store_stage(app, "android", status == 200)))
    for issue in app.get("knownIssues", []):
        labels = {"app": name, "alertname": issue["alertname"], "note": issue["note"]}
        out.append(("app_known_issue", labels, 1))
    return remember(out)


def store_stage(app, platform, listed):
    """공개 여부와 설정(released, stage)으로 스토어 단계를 정한다."""
    if listed:
        return STAGES["released"]
    if platform in app.get("released", []):
        return -1
    return STAGES.get(app.get("stage", {}).get(platform, "none"), 0)


def ads_txt_ok(status, content_type, body, publisher):
    """게시자 줄이 있고, 본문 형식이 text/plain 하나로만 선언됐는지 확인한다."""
    kind = [part.strip().split(";")[0].strip().lower() for part in (content_type or "").split(",")]
    fields = [[f.strip().lower() for f in line.split("#")[0].split(",")] for line in body.splitlines()]
    return (
        status == 200
        and kind == ["text/plain"]
        and any(f[:3] == ["google.com", publisher, "direct"] for f in fields)
    )


def collect_ads_txt(app):
    out = []
    for url in app.get("appAdsTxt", []):
        ok = False
        try:
            status, headers, raw = fetch(url, timeout=15)
            content_type = ",".join(headers.get_all("Content-Type") or [])
            ok = ads_txt_ok(status, content_type, raw.decode("utf-8", "replace"), app["publisher"])
        except (urllib.error.URLError, TimeoutError, OSError) as error:
            print(f"app-ads.txt {url}: {error}", flush=True)
        out.append(("app_ads_txt_ok", {"app": app["name"], "url": url}, int(ok)))
    return out


APPROVAL = {"APPROVED": 3, "IN_REVIEW": 2, "ACTION_REQUIRED": 1}
KST = timezone(timedelta(hours=9))


class UserToken:
    """사람 계정(woohalabs)의 갱신 토큰으로 받은 접근 토큰. AdMob API는 서비스 계정을 지원하지 않는다."""

    def __init__(self, path):
        self.path, self.value, self.expires = path, "", 0.0

    def available(self):
        return bool(self.path) and os.path.isfile(self.path)

    def header(self):
        if time.time() > self.expires - 120:
            with open(self.path, encoding="utf-8") as file:
                secret = json.load(file)
            request = urllib.request.Request(
                "https://oauth2.googleapis.com/token",
                data=urllib.parse.urlencode({**secret, "grant_type": "refresh_token"}).encode(),
            )
            with urllib.request.urlopen(request, timeout=30) as response:
                data = json.load(response)
            self.value = data["access_token"]
            self.expires = time.time() + data["expires_in"]
        return {"Authorization": "Bearer " + self.value, "Content-Type": "application/json"}


USER_TOKEN = UserToken(os.environ.get("ADMOB_OAUTH_PATH", ""))


# AdMob 보고서 기간. 보고 시간대는 계정 설정 Asia/Seoul(2026-12-08 API로 확인)이라 한국 날짜와 같다.
# GA4와 맞춘 window(1d·7d·prev7d·28d)는 어제까지, today는 오늘(집계 중), all은 기록 전체 누적.
ADMOB_WINDOWS = ("1d", "7d", "prev7d", "28d", "today", "all")
# 누적 시작일. 첫 수입은 2025-11, 이보다 앞서면 빈 기간일 뿐 값은 같다.
ADMOB_ALL_START = date(2025, 1, 1)


def admob_period(window, today):
    """window → (시작일, 끝일)"""
    if window == "all":
        return ADMOB_ALL_START, today
    start, end = {"1d": (1, 1), "7d": (7, 1), "prev7d": (14, 8), "28d": (28, 1), "today": (0, 0)}[window]
    return today - timedelta(days=start), today - timedelta(days=end)


def admob_dates(window, today):
    def part(day):
        return {"year": day.year, "month": day.month, "day": day.day}

    start, end = admob_period(window, today)
    return {"startDate": part(start), "endDate": part(end)}


def admob_samples(rows, names, window):
    """networkReport 행 → 표본. names: AdMob 앱 ID → (앱 이름, 플랫폼)"""
    out = []
    for row in rows:
        dims = row.get("dimensionValues", {})
        app = names.get(dims.get("APP", {}).get("value"))
        if not app:
            continue
        unit = dims.get("AD_UNIT", {})
        labels = {
            "app": app[0], "platform": app[1], "window": window,
            "ad_unit": unit.get("displayLabel") or unit.get("value", "(없음)"),
        }
        metrics = row.get("metricValues", {})
        for name, key, field, scale in (
            ("app_admob_requests", "AD_REQUESTS", "integerValue", 1),
            ("app_admob_matched", "MATCHED_REQUESTS", "integerValue", 1),
            ("app_admob_impressions", "IMPRESSIONS", "integerValue", 1),
            ("app_admob_clicks", "CLICKS", "integerValue", 1),
            ("app_admob_earnings_usd", "ESTIMATED_EARNINGS", "microsValue", 1e-6),
        ):
            out.append((name, labels, float(metrics.get(key, {}).get(field, 0)) * scale))
    return out


def collect_admob(account):
    base = f"https://admob.googleapis.com/v1beta/accounts/{account['publisher']}"
    names = {value: (a["name"], p) for a in account["apps"] for p, value in a.get("admobAppIds", {}).items()}

    _, _, raw = fetch(base + "/apps?pageSize=1000", headers=USER_TOKEN.header())
    out = []
    for item in json.loads(raw).get("apps", []):
        app = names.get(item.get("appId"))
        if app:
            state = item.get("appApprovalState", "")
            out.append(("app_admob_approval", {"app": app[0], "platform": app[1]}, APPROVAL.get(state, 0)))

    today = datetime.now(KST).date()
    for window in ADMOB_WINDOWS:
        start, end = admob_period(window, today)
        out.append(("app_admob_period_info", {"window": window, "start": start.isoformat(), "end": end.isoformat()}, 1))
        spec = {
            "dateRange": admob_dates(window, today),
            "dimensions": ["APP", "AD_UNIT"],
            "metrics": ["AD_REQUESTS", "MATCHED_REQUESTS", "IMPRESSIONS", "CLICKS", "ESTIMATED_EARNINGS"],
            "localizationSettings": {"currencyCode": "USD", "languageCode": "ko"},
        }
        _, _, raw = fetch(base + "/networkReport:generate", {"reportSpec": spec}, USER_TOKEN.header())
        out += admob_samples([line["row"] for line in json.loads(raw) if "row" in line], names, window)

    spec = {
        "dateRange": admob_dates("28d", today),
        "dimensions": ["DATE", "APP"],
        "metrics": ["IMPRESSIONS", "ESTIMATED_EARNINGS"],
        "localizationSettings": {"currencyCode": "USD", "languageCode": "ko"},
    }
    _, _, raw = fetch(base + "/networkReport:generate", {"reportSpec": spec}, USER_TOKEN.header())
    out += admob_daily_samples([line["row"] for line in json.loads(raw) if "row" in line], names)
    return out


def admob_daily_samples(rows, names):
    out = []
    for row in rows:
        dims, metrics = row.get("dimensionValues", {}), row.get("metricValues", {})
        app = names.get(dims.get("APP", {}).get("value"))
        if not app:
            continue
        base = {"app": app[0], "platform": app[1], "date": daily_label(dims["DATE"]["value"]),
                "series": f"{app[0]} {app[1]}"}
        out.append(("app_daily", {**base, "metric": "ad_impressions"},
                    float(metrics.get("IMPRESSIONS", {}).get("integerValue", 0))))
        out.append(("app_daily", {**base, "metric": "ad_revenue_usd"},
                    float(metrics.get("ESTIMATED_EARNINGS", {}).get("microsValue", 0)) * 1e-6))
    return out


def daily_latest_samples(public):
    """일별 값(app_daily)마다 값이 있는 가장 최근 날짜. 오늘 값이 아직 없는 그래프에서 최신 칸을 강조할 때 쓴다."""
    latest = {}
    for name, labels, _ in public:
        if name == "app_daily" and labels.get("date", "") > latest.get(labels.get("metric"), ""):
            latest[labels["metric"]] = labels["date"]
    return [("app_daily_latest_info", {"metric": metric, "date": day}, 1) for metric, day in sorted(latest.items())]


PUBSUB_URL = "https://pubsub.googleapis.com/v1/"
# 마지막으로 받은 예산 알림 (Pub/Sub 는 새 알림만 주므로 빈 응답이면 이 값을 다시 낸다)
CREDIT_LAST = {}


def credit_samples(note, published, net_ratio=1.0):
    """GCP 결제 예산 알림(JSON) → 크레딧 지표.

    예산 금액 = 무료 크레딧 총액. 알림의 costAmount 는 예산의 크레딧 설정과 상관없이 크레딧을 빼기 전 총액이다
    (2026-12-15 확인: 콘솔 예산 지출 + 절감액과 정확히 같음). GKE 무료 등급 같은 절감액은 알림에 없으므로
    총액 × net_ratio(콘솔 예산 지출 ÷ 총액, 사람이 맞춘 값)로 무료 체험 크레딧 사용액을 추정한다.
    설명: claudedocs/3-모니터링/3.7-GCP-크레딧-소진-모니터링.md
    """
    budget = float(note["budgetAmount"])
    gross = float(note["costAmount"])
    if not 0 < net_ratio <= 1:
        raise ValueError("netRatio 는 0보다 크고 1 이하")
    spent = gross * net_ratio
    if budget <= 0:
        raise ValueError("예산 금액이 0 이하")
    start = datetime.fromisoformat(note["costIntervalStart"].replace("Z", "+00:00"))
    labels = {"budget": note.get("budgetDisplayName", ""), "currency": note.get("currencyCode", "")}
    return [
        ("gcp_credit_total_krw", labels, budget),
        ("gcp_credit_gross_krw", labels, gross),
        ("gcp_credit_net_ratio", labels, net_ratio),
        ("gcp_credit_used_krw", labels, spent),
        ("gcp_credit_remaining_krw", labels, max(budget - spent, 0.0)),
        ("gcp_credit_start_timestamp_seconds", labels, start.timestamp()),
        ("gcp_credit_notification_timestamp_seconds", labels, published),
    ]


def latest_budget_note(received):
    """Pub/Sub pull 결과에서 가장 최근에 발행된 예산 알림 (없으면 None)."""
    best = None
    for item in received:
        message = item.get("message", {})
        raw = message.get("data")
        if not raw:
            continue
        published = datetime.fromisoformat(message["publishTime"].replace("Z", "+00:00")).timestamp()
        if best is None or published > best[1]:
            best = (json.loads(base64.b64decode(raw)), published)
    return best


def collect_gcp_credit(account):
    subscription = account["creditSubscription"]
    _, _, raw = fetch(PUBSUB_URL + subscription + ":pull", {"maxMessages": 100}, TOKEN.header())
    received = json.loads(raw or b"{}").get("receivedMessages", [])
    latest = latest_budget_note(received)
    if latest:
        samples = credit_samples(*latest, account["netRatio"])  # 형식이 틀리면 확인 응답 전에 실패시켜 메시지를 다시 받게 한다
        CREDIT_LAST["samples"] = samples
    if received:
        fetch(PUBSUB_URL + subscription + ":acknowledge", {"ackIds": [r["ackId"] for r in received]}, TOKEN.header())
    return CREDIT_LAST.get("samples", [])


class Collector:
    """수집원마다 마지막 성공 결과를 보관한다. 실패하면 이전 값을 유지하고 실패 사실만 노출한다."""

    def __init__(self):
        self.lock = threading.Lock()
        self.samples, self.ok, self.last = {}, {}, {}

    def run(self, source, app, func):
        key = (source, app["name"])
        try:
            samples = func(app)
        except urllib.error.HTTPError as error:
            print(f"{key}: HTTP {error.code} {error.read()[:300]!r}", flush=True)
            samples = None
        except Exception as error:  # 한 수집원의 실패가 다른 수집을 멈추지 않게 한다
            print(f"{key}: {type(error).__name__} {error}", flush=True)
            samples = None
        with self.lock:
            self.ok[key] = int(samples is not None)
            if samples is not None:
                self.samples[key] = samples
                self.last[key] = time.time()
        return samples is not None

    def text(self):
        with self.lock:
            out = [sample for group in self.samples.values() for sample in group]
            for (source, app), value in self.ok.items():
                out.append(("app_metrics_collect_ok", {"source": source, "app": app}, value))
            for (source, app), value in self.last.items():
                out.append(("app_metrics_last_success_timestamp_seconds", {"source": source, "app": app}, value))
            stale = any(
                not ok or time.time() - self.last.get(key, 0) > ADS_STALE_SECONDS
                for key, ok in self.ok.items() if key[0] == "ads_cost"
            )
        public = [sample for sample in out if not sample[0].startswith("_")]
        hidden = [sample for sample in out if sample[0].startswith("_")]
        if hidden:
            budgets = {l["campaign"]: v for n, l, v in public if n == "app_ads_daily_budget_krw"}
            try:
                public += ads_report_samples(hidden, budgets, stale)
                public.append(("app_ads_report_ok", {}, 1))
            except Exception as error:  # 보고서 계산 실패가 원래 지표(비용 알림)를 막지 않게 한다
                print(f"ads_report: {type(error).__name__} {error}", flush=True)
                public.append(("app_ads_report_ok", {}, 0))
        public += daily_latest_samples(public)
        return render(public)


RETRY_FIRST_SECONDS = 120


def next_delay(interval, failures):
    """다음 수집까지 기다릴 초. 성공(failures 0)이면 원래 주기, 실패하면 2분부터 두 배씩 늘려 주기를 넘지 않게.

    2026-12-06: 노드 교체로 재시작한 직후 클러스터 DNS가 준비되기 전에 첫 수집이 실패했고,
    실패해도 원래 주기(GA4·AdMob 1시간)를 기다려 AppMetricsCollectStale [WARN] 3건이 났다.
    토큰 만료처럼 계속 실패하는 경우에도 호출이 쏟아지지 않게 간격을 늘린다.
    """
    if failures <= 0:
        return interval
    return min(interval, RETRY_FIRST_SECONDS * 2 ** (failures - 1))


def loop(collector, apps, jobs, interval):
    due, failures = {}, {}
    while True:
        for app in apps:
            for source, needed, func in jobs:
                key = (source, app["name"])
                if not app.get(needed) or time.time() < due.get(key, 0):
                    continue
                failures[key] = 0 if collector.run(source, app, func) else failures.get(key, 0) + 1
                due[key] = time.time() + next_delay(interval, failures[key])
        wake = min(due.values(), default=time.time() + interval)
        time.sleep(max(1, wake - time.time()))


def serve(collector, port):
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path == "/healthz":
                body, kind = b"ok", "text/plain"
            elif self.path == "/metrics":
                body, kind = collector.text().encode(), "text/plain; version=0.0.4; charset=utf-8"
            else:
                self.send_error(404)
                return
            self.send_response(200)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass

    ThreadingHTTPServer(("", port), Handler).serve_forever()


def main():
    with open(os.environ["CONFIG_PATH"], encoding="utf-8") as file:
        config = json.load(file)
    collector = Collector()
    ga4 = [("ga4", "ga4Property", collect_ga4)]
    fast = [
        ("ads_cost", "googleAds", collect_ads_cost),
        ("remote_config", "firebaseProject", collect_remote_config),
        ("store", "platforms", collect_stores),
        ("app_ads_txt", "appAdsTxt", collect_ads_txt),
    ]
    if USER_TOKEN.available():
        publisher = config["admobPublisher"]
        account = {"name": "AdMob", "publisher": publisher, "apps": config["apps"]}
        threading.Thread(
            target=loop, args=(collector, [account], [("admob", "publisher", collect_admob)], config["intervals"]["ga4"]),
            daemon=True,
        ).start()
    else:
        print("AdMob 토큰이 없어 AdMob API는 수집하지 않음", flush=True)
    budget = {"name": "Google Ads", "adsBudget": os.environ.get("ADS_BUDGET_PATH", "/secrets/ads-budget/budgets.json")}
    threading.Thread(
        target=loop, args=(collector, [budget], [("ads_budget", "adsBudget", collect_ads_budget)], config["intervals"]["fast"]),
        daemon=True,
    ).start()
    if config.get("gcpCredit", {}).get("subscription"):
        credit = {
            "name": "GCP",
            "creditSubscription": config["gcpCredit"]["subscription"],
            "netRatio": float(config["gcpCredit"].get("netRatio", 1.0)),
        }
        threading.Thread(
            target=loop, args=(collector, [credit], [("gcp_credit", "creditSubscription", collect_gcp_credit)], config["intervals"]["fast"]),
            daemon=True,
        ).start()
    for jobs, interval in ((ga4, config["intervals"]["ga4"]), (fast, config["intervals"]["fast"])):
        threading.Thread(target=loop, args=(collector, config["apps"], jobs, interval), daemon=True).start()
    serve(collector, config["port"])


if __name__ == "__main__":
    main()
