#!/usr/bin/env python3
"""매일 점검 메일 (2026-12-26, 개발자 해외여행 중 매일 0시 점검 요청).

클러스터 안 Prometheus 지표와 App Store 검색 결과로 세 앱·클러스터·광고·크레딧 상태를 모아
HTML 메일 한 통으로 보낸다. 읽기만 하고 아무것도 바꾸지 않는다. 표준 라이브러리만 사용.

환경 변수
- PROM_URL: Prometheus 주소 (기본 클러스터 안 주소)
- MAIL_TO: 받는 사람 (쉼표로 여러 명)
- UNTIL: 이 날짜(한국 시간, YYYY-MM-DD)가 지나면 보내지 않고 끝냄. 비우면 계속
- SMTP_CONFIG: Alertmanager 설정 파일 경로 (smtp_* 값을 그대로 씀)
- DRY_RUN=1: 메일 대신 HTML을 표준 출력으로
"""

import datetime as dt
import html
import json
import os
import re
import smtplib
import sys
import urllib.parse
import urllib.request
from email.mime.text import MIMEText
from email.utils import formataddr, parseaddr

KST = dt.timezone(dt.timedelta(hours=9))
PROM = os.environ.get("PROM_URL", "http://kube-prometheus-stack-prometheus.monitoring.svc:9090").rstrip("/")
APPS = [
    # 이름, App Store ID
    ("리뷰맵", "6751343880"),
    ("돌려받엔", "6835096650"),
    ("라익찍스", "6836852971"),
]
BAD, WARN, OK = "bad", "warn", "ok"
ICON = {BAD: "❌", WARN: "⚠️", OK: "✅"}
SEVERITY = {"critical": BAD, "error": BAD, "warning": WARN}


def query(q):
    url = f"{PROM}/api/v1/query?query={urllib.parse.quote(q)}"
    with urllib.request.urlopen(url, timeout=30) as r:
        data = json.load(r)
    return [(row["metric"], float(row["value"][1])) for row in data["data"]["result"]]


def one(q, default=None):
    rows = query(q)
    return rows[0][1] if rows else default


class Report:
    def __init__(self):
        self.issues = []  # (level, 문장)
        self.sections = []  # (제목, html)

    def issue(self, level, text):
        self.issues.append((level, text))

    def section(self, title, headers, rows, note=""):
        head = "".join(f"<th>{html.escape(h)}</th>" for h in headers)
        body = "".join(
            "<tr>" + "".join(f"<td>{c}</td>" for c in row) + "</tr>" for row in rows
        ) or f'<tr><td colspan="{len(headers)}">없음</td></tr>'
        note_html = f'<p class="note">{note}</p>' if note else ""
        self.sections.append(f"<h3>{html.escape(title)}</h3>{note_html}<table><tr>{head}</tr>{body}</table>")

    def failed(self, title, err):
        self.issue(WARN, f"{title} 확인 실패: {err}")
        self.sections.append(f"<h3>{html.escape(title)}</h3><p>확인 실패: {html.escape(str(err))}</p>")


def esc(v):
    return html.escape(str(v))


def usd(v, rate):
    if v is None:
        return "-"
    return f"${v:.2f}" + (f" (약 {v * rate:,.0f}원)" if rate else "")


def check_alerts(rep):
    rows = []
    for m, _ in query('ALERTS{alertstate="firing", severity!="none"}'):
        sev = m.get("severity", "")
        level = SEVERITY.get(sev)
        target = m.get("app") or m.get("namespace") or m.get("name") or ""
        if level:
            rep.issue(level, f"알림 발생 중: {m['alertname']} {target}".strip())
        rows.append([ICON.get(level, "ℹ️"), esc(sev), esc(m["alertname"]), esc(target)])
    rows.sort(key=lambda r: ["❌", "⚠️", "ℹ️"].index(r[0]) if r[0] in ("❌", "⚠️", "ℹ️") else 9)
    rep.section("발생 중인 알림", ["", "등급", "알림", "대상"], rows,
                "info(참고)는 조치가 필요 없는 알림입니다. 자세한 내용은 알림 메일에 있습니다.")


def check_cluster(rep):
    rows = []
    nodes = one('count(kube_node_status_condition{condition="Ready", status="true"} == 1)', 0)
    level = OK if nodes >= 2 else BAD
    if level != OK:
        rep.issue(BAD, f"Ready 노드 {nodes:.0f}대 (정상 2대)")
    rows.append([ICON[level], "Ready 노드", f"{nodes:.0f}대 (정상 2대)"])

    down = [m.get("instance", m.get("target", "?")) for m, _ in query("probe_success == 0")]
    total = one("count(probe_success)", 0)
    for d in down:
        rep.issue(BAD, f"접속 실패: {d}")
    rows.append([ICON[BAD if down else OK], "서비스 접속 검사",
                 f"{total - len(down):.0f}/{total:.0f} 정상" + (f" — 실패: {esc(', '.join(down))}" if down else "")])

    cert = one("min((probe_ssl_earliest_cert_expiry - time()) / 86400)")
    if cert is not None:
        level = OK if cert >= 21 else WARN if cert >= 7 else BAD
        if level != OK:
            rep.issue(level, f"인증서 만료 {cert:.0f}일 남음")
        rows.append([ICON[level], "가장 빠른 인증서 만료", f"{cert:.0f}일 남음"])

    bad_pods = [f"{m['namespace']}/{m['pod']}({m['phase']})"
                for m, _ in query('kube_pod_status_phase{phase=~"Pending|Failed|Unknown"} == 1')]
    for p in bad_pods:
        rep.issue(BAD, f"Pod 비정상: {p}")
    rows.append([ICON[BAD if bad_pods else OK], "실행 안 되는 Pod", esc(", ".join(bad_pods)) or "없음"])

    restarts = [(f"{m['namespace']}/{m['container']}", v) for m, v in
                query("sum by (namespace, container)(increase(kube_pod_container_status_restarts_total[24h])) >= 1")]
    for name, v in restarts:
        if v >= 3:
            rep.issue(WARN, f"하루 동안 {v:.0f}번 재시작: {name}")
    rows.append([ICON[WARN if any(v >= 3 for _, v in restarts) else OK], "지난 24시간 재시작",
                 esc(", ".join(f"{n} {v:.0f}회" for n, v in restarts)) or "없음"])

    apps = [f"{m['name']}({m.get('sync_status')}/{m.get('health_status')})" for m, _ in
            query('argocd_app_info{sync_status!="Synced"} or argocd_app_info{health_status!="Healthy"}')]
    for a in apps:
        rep.issue(WARN, f"ArgoCD: {a}")
    rows.append([ICON[WARN if apps else OK], "ArgoCD 배포", esc(", ".join(apps)) or "모두 Synced/Healthy"])

    pg = one("max(pg_up)")
    level = OK if pg == 1 else BAD
    if level != OK:
        rep.issue(BAD, "Cloud SQL 접속 불가")
    rows.append([ICON[level], "Cloud SQL 접속", "정상" if pg == 1 else "접속 불가"])
    rep.section("클러스터·서비스", ["", "항목", "상태"], rows)


def check_apps(rep, rate):
    def by(q, *keys):
        return {tuple(m.get(k, "") for k in keys): v for m, v in query(q)}

    listed = by("app_store_listed", "app", "platform")
    expected = by("app_store_expected", "app", "platform")
    approval = by("app_admob_approval", "app", "platform")
    active1 = by('app_active_users{window="1d"}', "app", "platform")
    active7 = by('app_active_users{window="7d"}', "app", "platform")
    new7 = by('app_new_users{window="7d"}', "app", "platform")
    crash = by('app_crash_free_users_ratio{window="7d"}', "app", "platform")
    collect_bad = query("app_metrics_collect_ok == 0")

    rows = []
    for name, app_id in APPS:
        try:
            with urllib.request.urlopen(f"https://itunes.apple.com/lookup?id={app_id}&country=kr", timeout=20) as r:
                d = json.load(r)
            ios_ver = d["results"][0]["version"] if d["resultCount"] else "검색 안 됨"
        except Exception as e:  # noqa: BLE001
            ios_ver = f"확인 실패({type(e).__name__})"
        for platform in ("android", "ios"):
            key = (name, platform)
            level = OK
            notes = []
            if expected.get(key, 1) == 1 and listed.get(key) == 0:
                level = BAD
                notes.append("스토어에서 안 보임")
            if approval.get(key) is not None and approval[key] != 3:
                level = max(level, WARN, key=[OK, WARN, BAD].index)
                notes.append("AdMob 승인 상태 확인")
            c = crash.get(key)
            if c is not None and c < 0.95:
                level = BAD if c < 0.85 else max(level, WARN, key=[OK, WARN, BAD].index)
                notes.append(f"비정상 종료 없는 사용자 {c:.0%}")
            for n in notes:
                rep.issue(level, f"{name} {platform}: {n}")
            store = ("공개" if listed.get(key) == 1 else "안 보임" if key in listed else "-")
            if platform == "ios":
                store += f" {esc(ios_ver)}"
            rows.append([
                ICON[level], esc(name), platform, store,
                f"{active1.get(key, 0):.0f} / {active7.get(key, 0):.0f} / {new7.get(key, 0):.0f}",
                f"{c:.1%}" if c is not None else "-",
                esc(", ".join(notes)) or "정상",
            ])
    rep.section("앱 상태", ["", "앱", "플랫폼", "스토어", "활성 어제 / 7일 / 신규 7일", "비정상 종료 없음(7일)", "판정"], rows,
                "사용자 수는 GA4 기준 한국(돌려받엔은 한국·일본) 사용자이며 몇 시간 늦게 집계됩니다.")
    for m, _ in collect_bad:
        rep.issue(WARN, f"지표 수집 실패: {m.get('app', '')} {m.get('source', '')}".strip())

    # 광고 수입 (AdMob API)
    earn = by('sum by (app, window)(app_admob_earnings_usd{window=~"1d|7d|prev7d|28d"})', "app", "window")
    cost = by('app_ads_cost_krw{window="7d", campaign="전체"} or app_ads_cost{window="7d", campaign="전체"}', "app")
    rows = []
    total = {w: 0.0 for w in ("1d", "7d", "prev7d", "28d")}
    for name, _ in APPS:
        vals = {w: earn.get((name, w)) for w in total}
        for w, v in vals.items():
            total[w] += v or 0
        rows.append([esc(name), usd(vals["1d"], rate), usd(vals["7d"], rate), usd(vals["prev7d"], rate),
                     usd(vals["28d"], rate), f"{cost.get((name,), 0):,.0f}"])
    rows.append(["<b>합계</b>"] + [f"<b>{usd(total[w], rate)}</b>" for w in ("1d", "7d", "prev7d", "28d")] + [
        f"<b>{sum(cost.values()):,.0f}</b>"])
    rep.section("💵 광고 수입 (AdMob 예상 수입, 어제까지)",
                ["앱", "📅 어제 하루", "Σ 최근 7일", "Σ 그 전 7일", "Σ 28일", "Google Ads 광고비 7일"], rows,
                f"원화는 달러 × 수출입은행 환율 {rate:,.1f}원. Google Ads는 2026-12-16부터 전체 일시중지 상태라 0이 정상입니다."
                if rate else "환율 지표가 없어 달러만 표시합니다.")
    if total["7d"] and total["prev7d"] and total["7d"] < total["prev7d"] * 0.5:
        rep.issue(WARN, "광고 수입이 그 전 7일의 절반 아래로 떨어짐")
    if sum(cost.values()) > 0:
        rep.issue(WARN, "일시중지했던 Google Ads에서 광고비가 나가고 있음")


def check_reviewmaps(rep):
    rows = []
    for m, hours in sorted(query("(time() - kube_cronjob_status_last_successful_time{namespace=\"reviewmaps\"}) / 3600"),
                           key=lambda x: x[0]["cronjob"]):
        name = re.sub(r"^reviewmaps-go-(cron-)?", "", m["cronjob"])
        level = OK if hours <= 26 else BAD
        if level != OK:
            rep.issue(BAD, f"리뷰맵 수집 {name}: {hours:.0f}시간째 성공 없음")
        rows.append([ICON[level], esc(name), f"{hours:.1f}시간 전"])
    failed = [m.get("keyword", "?") for m, _ in query("reviewmaps_scraper_last_run_success == 0")]
    if failed:
        rep.issue(BAD, f"리뷰맵 키워드 수집 실패 {len(failed)}개")
    rows.append([ICON[BAD if failed else OK], "키워드 수집 실패", esc(", ".join(failed[:10])) or "없음"])
    exp = one("max(reviewmaps_scraper_detail_session_expiry_timestamp_seconds)")
    if exp is not None:
        days = (exp - dt.datetime.now(KST).timestamp()) / 86400
        when = dt.datetime.fromtimestamp(exp, KST).strftime("%Y-%m-%d %H:%M")
        level = OK if days >= 7 else WARN if days > 0 else BAD
        if level != OK:
            rep.issue(level, f"리뷰노트 세션 {'만료됨' if days <= 0 else f'{days:.1f}일 뒤 만료'} ({when}) — 수집 계정으로 다시 로그인해 GSM 갱신 필요 (여행 상세 수집만 멈춤, 앱 사용은 영향 없음)")
        rows.append([ICON[level], "리뷰노트 세션 만료", f"{when} ({days:.1f}일 남음)"])
    rep.section("리뷰맵 수집 (마지막 성공)", ["", "항목", "상태"], rows, "정상: 매일 한 번 성공(26시간 이내).")


def check_credit(rep):
    remaining = one("max(gcp_credit_remaining_krw)")
    days = one("max(gcp_credit:days_left)")
    runout = one("max(gcp_credit:runout_timestamp_seconds)")
    spend = one("max(gcp_credit:daily_spend_krw)")
    if remaining is None:
        rep.issue(WARN, "GCP 크레딧 지표 없음")
        return
    level = OK if (days or 999) >= 14 else WARN if days >= 7 else BAD
    if level != OK:
        rep.issue(level, f"GCP 무료 크레딧 {days:.0f}일 뒤 소진 예상 — 소진되면 모든 서비스가 멈춤")
    when = dt.datetime.fromtimestamp(runout, KST).strftime("%Y-%m-%d") if runout else "-"
    rep.section("💳 GCP 무료 크레딧", ["", "남은 크레딧", "하루 사용(최근)", "소진 예상"], [[
        ICON[level], f"{remaining:,.0f}원", f"{spend:,.0f}원" if spend else "-", f"{when} ({days:.0f}일 남음)" if days else "-"]])


def smtp_config(path):
    text = open(path, encoding="utf-8").read()
    cfg = {}
    for key in ("smtp_smarthost", "smtp_from", "smtp_auth_username", "smtp_auth_password"):
        m = re.search(rf"^\s*{key}:\s*(.+?)\s*$", text, re.M)
        if not m:
            raise RuntimeError(f"{key} 없음")
        cfg[key] = m.group(1).strip().strip("'\"")
    return cfg


def build(now):
    rep = Report()
    rate = None
    try:
        rate = one('yenback_exchange_rate_krw{currency="USD"}')
    except Exception:  # noqa: BLE001
        pass
    for title, fn in (("발생 중인 알림", check_alerts), ("클러스터·서비스", check_cluster),
                      ("앱 상태", lambda r: check_apps(r, rate)), ("리뷰맵 수집", check_reviewmaps),
                      ("GCP 크레딧", check_credit)):
        try:
            fn(rep)
        except Exception as e:  # noqa: BLE001 - 한 항목 실패가 메일 발송을 막지 않게
            rep.failed(title, e)

    bad = [t for lv, t in rep.issues if lv == BAD]
    warn = [t for lv, t in rep.issues if lv == WARN]
    if bad:
        verdict, color = f"❌ 조치 필요 {len(bad)}건" + (f" · 확인 {len(warn)}건" if warn else ""), "#c0392b"
    elif warn:
        verdict, color = f"⚠️ 확인 필요 {len(warn)}건", "#d68910"
    else:
        verdict, color = "✅ 이상 없음", "#1e8449"
    day = now.strftime("%Y-%m-%d")
    subject = f"[일일 점검] {day} {verdict}"
    items = "".join(f"<li>{ICON[lv]} {esc(t)}</li>" for lv, t in sorted(rep.issues, key=lambda x: x[0] != BAD))
    summary = f"<ul>{items}</ul>" if items else "<p>모든 항목이 정상 범위입니다.</p>"
    body = f"""<html><head><meta charset="utf-8"><style>
body{{font-family:-apple-system,'Apple SD Gothic Neo','Malgun Gothic',sans-serif;font-size:14px;color:#222}}
table{{border-collapse:collapse;margin:4px 0 16px}}td,th{{border:1px solid #ccc;padding:4px 8px;text-align:left}}
th{{background:#f2f2f2}}.note{{color:#666;font-size:12px;margin:2px 0}}h3{{margin:18px 0 4px}}
</style></head><body>
<h2 style="color:{color}">{esc(verdict)}</h2>
<p>점검 시각 {now.strftime('%Y-%m-%d %H:%M')} (한국 시간) · 클러스터 안에서 자동 실행한 읽기 전용 점검입니다.</p>
<h3>요약</h3>{summary}
{''.join(rep.sections)}
<p class="note">대시보드: https://monitoring.ggorockee.com (앱·광고·스토어 현황, 클러스터 전체 현황) ·
이 메일은 Kubernetes CronJob monitoring/app-daily-report 가 보냅니다 (infra 문서 3.8).</p>
</body></html>"""
    return subject, body


def main():
    now = dt.datetime.now(KST)
    until = os.environ.get("UNTIL", "").strip()
    if until and now.date() > dt.date.fromisoformat(until):
        print(f"UNTIL {until} 이 지나 보내지 않음")
        return 0
    subject, body = build(now)
    if os.environ.get("DRY_RUN") == "1":
        print(subject)
        print(body)
        return 0
    cfg = smtp_config(os.environ.get("SMTP_CONFIG", "/secrets/alertmanager/alertmanager.yaml"))
    to = [a.strip() for a in os.environ["MAIL_TO"].split(",") if a.strip()]
    msg = MIMEText(body, "html", "utf-8")
    msg["Subject"] = subject
    msg["From"] = formataddr(("woohalabs 일일 점검", parseaddr(cfg["smtp_from"])[1]))
    msg["To"] = ", ".join(to)
    host, port = cfg["smtp_smarthost"].rsplit(":", 1)
    with smtplib.SMTP(host, int(port), timeout=30) as s:
        s.starttls()
        s.login(cfg["smtp_auth_username"], cfg["smtp_auth_password"])
        s.sendmail(parseaddr(cfg["smtp_from"])[1], to, msg.as_string())
    print(f"보냄: {subject} → {len(to)}명")
    return 0


if __name__ == "__main__":
    sys.exit(main())
