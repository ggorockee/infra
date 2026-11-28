# 앱·광고·스토어 모니터링

작성일: 2026-11-26 · 대상: 리뷰맵, 돌려받엔, 라익찍스 · 대시보드: Grafana `앱·광고·스토어 현황` (uid `app-ads-overview`)

앱이 외부 서비스(AdMob, Google Ads, Firebase, 스토어)에서 어떤 상태인지를 Prometheus로 가져와 대시보드와 알림 메일로 관리합니다.

## 구조

| 구성요소 | 위치 | 설명 |
|---|---|---|
| 수집기 | 차트 `charts/helm/prod/app-metrics-exporter`, 코드 `files/exporter.py` | 이미지 빌드 없이 `python:3.13-alpine`에 ConfigMap으로 마운트. 표준 라이브러리만 사용 |
| 앱 목록 | `valuefiles/prod/app-metrics-exporter/values.yaml`의 `apps` | 앱 추가·출시 시 이 파일만 고침 |
| 인증 | KSA `monitoring/app-metrics-exporter` → GSA `app-metrics-reader-prod` (Terraform `modules/monitoring`) | Workload Identity. 키 파일 없음 |
| 알림 규칙 | kube-prometheus-stack override의 `app-metrics` | 16종 |
| 대시보드 | `charts/helm/prod/kube-prometheus-stack/dashboards/app-ads-overview-dashboard.json` | 색 기준 = 알림 기준 |
| 광고비 대시보드 | 같은 폴더 `ads-cost-dashboard.json` (uid `ads-cost`, https://monitoring.ggorockee.com/d/ads-cost) | 아래 "광고비 관리 대시보드" |

## 수집원

| 수집원 | 주기 | 가져오는 값 | 필요한 권한 |
|---|---|---|---|
| GA4 Data API | 1시간 | 활성·신규 사용자, 세션, 비정상 종료, AdMob 노출·수입, Google Ads 비용·클릭, 이벤트, 앱 버전, 신규 사용자 잔존율(코호트) | GA4 속성 뷰어 (513036605 리뷰맵, 565832639 돌려받엔), yanggo-514212의 `analyticsdata.googleapis.com` |
| Firebase Remote Config | 10분 | 모든 키의 현재 값, 템플릿 버전, 변경 시각 | `reviewmap-c03f1`, `yen-back`, `like-zzix`의 `roles/cloudconfig.viewer`, yanggo-514212의 `firebaseremoteconfig.googleapis.com` |
| AdMob API (v1beta) | 1시간 | 앱 승인 상태, 광고 단위별 요청·매칭·노출·수입 | 사람 계정(woohalabs)의 읽기 토큰. 아래 "AdMob API 연동" |
| App Store 조회 API, Google Play 페이지 | 10분 | 공개 여부, iOS 버전·평점 (Google Play는 버전을 제공하지 않음) | 없음 |
| app-ads.txt | 10분 | 200, Content-Type, 게시자 줄 | 없음 |

- GA4는 하루 단위로 집계되고 값이 최대 48시간 동안 바뀔 수 있어 어제까지의 값만 씁니다.
- AdMob 정책 센터와 지급 정보는 API가 없어 콘솔에서 확인합니다.
- Google Ads 금액: `app_ads_cost`는 GA4가 달러로 환산한 값(어제까지), `app_ads_cost_krw`는 원화(부가세 별도, window today·yesterday·mtd·last_month, 캠페인별과 앱별 "전체")이고 일별은 `app_daily{metric="ads_cost_krw"}`입니다. 화면은 "광고비 관리" 대시보드, 알림 AdsCostIncurred(어제 비용 발생, INFO).
- **광고비 조회 기준은 `firstUserGoogleAdsCampaignName`** (2026-11-28 수정). `sessionGoogleAdsCampaignName`은 앱 캠페인에서 행이 없어 비용이 발생해도 0으로 보였습니다. 수정 후 값이 결제 화면과 일치함을 확인했습니다 (순비용 = GA4 비용 − 초과 게재 크레딧, 청구 = 순비용 × 1.1).
- 같은 Google Ads 계정을 연결한 GA4 속성에는 다른 앱 캠페인도 나오므로 앱별 합계는 캠페인 이름이 앱 이름으로 시작하는 것만 더합니다. 캠페인 이름은 "<앱 이름>-<플랫폼>"으로 만드세요.
- 청구 잔액·결제 내역은 API로 가져오지 않습니다. 기준은 Google Ads 결제 화면입니다.
- 잔존율(`app_retention_ratio{day="1"|"7", source="ads"|"other"}`)은 8~28일 전 처음 앱을 연 사용자(일별 코호트)가 1일째·7일째 다시 쓴 비율입니다. `source`는 첫 유입이 Google 광고(`google / cpc`, `google / paid`)면 ads, 나머지는 other. 분모는 `app_retention_cohort_users`이며 10명 미만이면 참고만 합니다.
- 수집에 실패하면 이전 값을 유지하고 `app_metrics_collect_ok`가 0이 됩니다.

### 광고비 감시 (돈이 걸린 항목, 2026-11-28)

| 구성 | 내용 |
|------|------|
| 수집 | 수집원 `ads_cost` 10분 주기 (다른 GA4 지표와 분리). 응답 통화가 원이 아니거나 행이 잘리면 실패 처리 |
| 예산 기준 | Secret `monitoring/app-metrics-ads-budget` 의 `budgets.json` (`{"캠페인 이름": 하루 예산 원}`). 금액이라 Git·GSM에 두지 않고 직접 만듦. 파일 마운트라 갱신하면 약 10분 안에 반영 |
| 예산 설정·변경 | `kubectl -n monitoring create secret generic app-metrics-ads-budget --from-file=budgets.json=<파일> --dry-run=client -o yaml \| kubectl apply -f -` (파일은 저장소 밖). 켜지 않는 캠페인은 넣지 않아야 비용이 나갈 때 알림이 옴 |
| 알림 | CRITICAL: 오늘 비용이 예산 2.2배를 넘고 늘고 있음(10분마다), 예산에 없는 캠페인 비용, 월 상한(예산 합 × 30.4) 초과. ERROR: 어제 2.2배 초과, 수집 실패, 예산 기준 없음. WARN: 1.5배 초과, 36시간 0. INFO: 어제 비용 |
| 10분 반복의 해제 | 오늘 비용은 중지해도 줄지 않으므로 "최근 3시간에 늘었는지"로 판단. 직접 중지하면 최대 3시간(+GA4 지연) 뒤 해제, 다시 늘면 다시 발생. GA4 갱신이 3시간 넘게 멈추면 해제됐다가 다음 갱신 때 다시 옴 |
| Google Ads 안의 규칙 | "광고비 경고 메일 (예산 1.5배)" 매시간·오늘 기준, 이메일만 (켜짐). "자동 중지 (예산 2.2배)"는 만들었다가 개발자 결정으로 일시중지(2026-11-28, 중지는 직접). 예산을 바꾸면 규칙 금액도 수정 |
| Google Ads 규칙 메일 수신 | 광고 계정 로그인 계정과 개발자 개인 메일. 규칙 메일은 계정 사용자에게만 보낼 수 있어 개인 메일을 "이메일 전용" 사용자로 초대·수락 후 추가 (2026-11-28). 해제 메일은 없음. 규칙을 수정하면 규칙 ID가 바뀜 |
| Google Ads 규칙 실행 확인 (2026-11-28~29) | 11-28 18:36~23:36 매시간 6회 실행, 각각 캠페인 1개 해당. 11-29 00:36 실행은 "변경사항 없음"(해당 0) → 규칙은 오늘 기준으로 동작. 규칙 목록 빈도 열의 "전체 기간의 데이터 사용 중"은 표시만 그러함. 같은 날 Google Ads 화면의 비용과 지표 값 일치 |
| 규칙 메일 읽는 법 | "1건의 변경사항이 발생함"은 **조건에 맞는 캠페인이 1개**라는 뜻. Google 공통 양식이라 이메일만 보내는 규칙도 이렇게 씀. Change Type·이전 값·새 값이 비어 있으면 바뀐 것이 없음 (11-28 규칙 실행 시간대의 변경 내역에도 캠페인 변경 없음). 초과한 날은 자정까지 매시간 1통 |
| 확인 | [x] 자정 뒤 해당 캠페인 0 (11-29 00:36) / [x] 규칙 메일 도착 (개발자가 받은 내용 전달, 11-29) |
| 한계 | GA4 집계가 몇 시간 늦음 → 즉시 차단이 필요하면 Google Ads 안의 자동 규칙·스크립트를 별도로 둠. 초과 게재 크레딧은 반영되지 않아 실제 청구보다 조금 클 수 있음 |
| 정기 대조 | 캠페인을 바꾼 다음 날과 매주, 결제 화면의 캠페인별 비용과 대시보드를 대조 (GA4에 안 잡히는 캠페인이 없는지) |

### 광고비 관리 대시보드 (uid `ads-cost`, 2026-11-29)

개발자 요구: 하루치와 누적이 확실히 구분되고, 광고를 모르는 사람도 보고 예산 축소·일시중지·단가 인하를 판단할 수 있어야 함.

| 구역 | 내용 | 판단에 쓰는 법 |
|------|------|----------------|
| ① 지금 판정 | 캠페인별 판정·이유·권장 조치, 수집 후 지난 시간, 발생 중 알림 수 | 색 → 이유 → 조치 순 |
| ② 📅 하루치 (파랑) | 오늘·어제·증감·최근 7일 합계, 날짜별 하루 비용(캠페인 쌓기+전체 선+예산선), 7일 합계 추이(캠페인별 선+전체), 증감·비중, 예산 사용률, 비교표, 오늘 비용이 쌓이는 모습, 날짜×캠페인 표 | 전체가 어떻게 변하고 어느 캠페인이 만들었는지 |
| ③ Σ 누적 (보라) | 이번 달·청구 예상·지난달·지난달 같은 기간, 월말 예상 2가지, 월 상한 사용률, 7일 비교, 누적 곡선(캠페인 쌓기, 이번 달/지난달), 날짜별 누적·7일 합계 표, 합계 비교표 | 월말에 얼마가 될지, 어느 캠페인 몫인지 |
| ④ 캠페인 비교 | 이번 달·최근 7일 비중, 어제 vs 그제, 최근 7일 vs 그 전 7일, 실제 누적 vs 예산대로 | 어느 캠페인을 줄일지 |
| ⑤ 단가 | CPC·CPM·CTR 비교표, 날짜별 CPC·CTR·클릭·노출(모두 캠페인별+전체) | 타겟 단가·소재 조정 여부 |
| ⑥ 알림·자료 확인 | 발생 중 알림, 확정 금액 확인 순서 | 결정 전 대조 |

| 규칙 | 내용 |
|------|------|
| 비교 (2026-11-29 개발자 요구) | **전체 한 덩어리로 보여주지 않음**: 모든 칸·그래프·표는 캠페인별 값과 전체 합계를 같은 눈금에서 함께 보여줌. 7일은 **평균이 아니라 합계** (월말 예상 계산에만 7일 합계 ÷ 7 사용) |
| 캠페인 색 | 청록 리뷰맵-안드로이드, 분홍 리뷰맵-iOS, 노랑 돌려받엔-iOS, 흰색 전체 합계. 새 캠페인은 자동 색이므로 오래 쓰면 생성 시 색 지정 추가 |
| 표기 | 📅 파랑 = 하루치, Σ 보라 = 합산 (숫자 칸과 표의 열 색). 숫자 이름에 실제 날짜(`period` 라벨). 합산은 매월 1일처럼 하루뿐이어도 "합산"으로 표시 |
| 계산 위치 | 수집기 `ads_report_samples` (테스트 있음). 지표 `app_ads_daily_*`·`app_ads_daily_campaign_*`(날짜별 전체·캠페인 하루치, `mtd` 누적, `sum7` 7일 합계, 증감, CPC), `app_ads_summary_*`, `app_ads_campaign_*`, `app_ads_pace_krw`·`app_ads_pace_campaign_krw`, `app_ads_verdict`, `app_ads_report_ok` |
| 중복 제거 | 여러 GA4 속성이 같은 캠페인을 보여주므로 (날짜, 캠페인)마다 가장 큰 값 하나만 셈 |
| 비교 제외 | 오늘은 집계 중이라 증감·평균 비교에 넣지 않음. 비교 대상이 1,000원 미만이면 등락률을 내지 않음 |
| 판정 | 알림과 같은 기준(예산 150%·220%, 예산 밖 비용, 월 상한 30.4배) + 어제·오늘 0이면 "확인" + 수집 실패·1시간 초과·예산 기준 없음이면 "자료 확인"(정상으로 표시하지 않음). **비용만 보는 판정** |
| 알림 | AdsReportBroken (ERROR): 계산 지표가 30분 실패. 기존 비용 알림은 원래 지표를 써서 영향 없음 |
| 앱·광고 현황 대시보드 | 광고비 구역은 캠페인별·전체 요약 표(오늘·어제·7일·이번 달)와 판정, 링크 |

화면 확인 (2026-11-29 01:40 무렵, infra #1262·#1263 반영 뒤)

| 상태 | 확인 | 결과 |
|------|------|------|
| [x] | 질의 값 | 광고비 대시보드 질의 59개 중 빈 결과는 "비교 불가"에 해당하는 3개뿐 |
| [x] | Google Ads 대조 | 11-28까지의 합계·클릭이 Google Ads 캠페인 화면과 일치 |
| [x] | 금액 표기 | 처음에 K 단위로 줄여 표시 → 단위 `currency:financial:₩`로 끝자리까지 표시 |
| [x] | 날짜 축 | barchart에 noValue를 두면 건너뛴 축 이름에 안내 문구가 섞임 → 시간축 막대로 변경 |
| [x] | 값 없는 칸 | 초록(정상처럼 보임) → 회색 |
| [x] | 빈 날 연결 | 클릭당 비용은 점 그래프 (표에서 만든 시계열은 spanNulls 설정으로 끊기지 않음) |
| [x] | 캠페인별 구성 (#1265·#1266, 02:00 무렵) | 모든 구역 화면 확인. 날짜별 캠페인 합이 전체 합계와 일치(하루치·7일 합계·누적, 불일치 날짜 0) |
| [x] | 전체 합계 위치 | 표·막대는 맨 위(이름 앞 ▶), 선·점 그래프는 전체를 아래층에 굵게 그려 캠페인이 가려지지 않음 |

한계와 남은 일

| 상태 | 항목 | 내용 |
|------|------|------|
| [ ] | 설치(전환)가 광고에 연결되지 않음 | 2026-11-29 확인: GA4에서 광고 유입 신규가 0 (캠페인 `(not set)`, 경로 direct)인데 Google Ads 화면에는 전환이 있음. 그래서 설치당 비용은 대시보드에 넣지 않고 Google Ads 화면에서 확인. 원인 미확인. AdsSpendWithoutInstalls 알림이 이 때문에 잘못 울릴 수 있음 |
| [ ] | 과거 예산 | 예산 이력이 없어 예산선·월 상한은 지금 예산 기준 |
| [ ] | 월말 예상 | 광고를 켠 직후에는 최근 7일 합계에 0원인 날이 섞여 낮게 나옴 |
| [ ] | 예산대로 썼다면 | 그 달 1일부터 지금 예산으로 계산 → 월 중간에 켠 캠페인은 크게 과장됨. 캠페인 시작일·예산 이력이 없어 보정하지 못함 |

## 정상 범위와 알림

| 알림 | 정상 | 조건 | 등급 |
|---|---|---|---|
| AppForceUpdateLockout | min_version ≤ 스토어 버전 | 초과 10분 (Android는 실제 사용 중인 최고 버전과 비교) | CRITICAL |
| AppStoreListingMissing | 공개 | `released` 앱이 30분 안 보임 | CRITICAL |
| AppMetricsExporterDown | UP | 10분 수집 불가 | ERROR |
| AppAdsTxtInvalid | 1 | 0이 1시간 | ERROR |
| AdmobApprovalLost | 준비됨 | 하루 전 준비됨이었는데 1시간 벗어남 | ERROR |
| AdmobNotApproved | 준비됨 | 공개 앱이 준비됨이 아닌 채 24시간 | WARN |
| AdmobMatchRateLow | 80% 이상 | 승인 앱 7일 50% 미만, 요청 20회 이상 | WARN |
| AdImpressionsZero | 1회 이상 | 어제 사용자 5명 이상인데 노출 0 | ERROR |
| AppCrashFreeCritical | 95% 이상 (목표 99%) | 7일 85% 미만, 3명 이상 | ERROR |
| AppCrashFreeLow | 95% 이상 (목표 99%) | 7일 95% 미만, 2명 이상 | WARN |
| AdRevenueDropped | 이전 7일의 80% 이상 | 50% 미만, 이전 7일 $0.3 이상 | WARN |
| AppOpenAdShowRateLow | 60% 이상 | 40% 미만, 로드 20회 이상 | WARN |
| AdsSpendWithoutInstalls | 신규 1명당 $1 이하 | 7일 $3 초과인데 광고 유입 0 | WARN |
| AppMetricsCollectStale | GA4 1시간, 그 밖 10분 | GA4 4시간, 그 밖 1시간 초과 | WARN |
| AppRemoteConfigLatestBehind | latest = 스토어 | 하루 넘게 낮음 | INFO |
| AppRemoteConfigChanged | - | 변경 감지 | INFO |

사용자가 적어 비율이 크게 흔들리므로 비율 알림에는 최소 건수 조건이 있습니다.

## AdMob API 연동

AdMob API는 서비스 계정을 쓸 수 없어 사람 계정의 OAuth 토큰이 필요합니다. 토큰이 없으면 AdMob 수집만 건너뜁니다.

| 항목 | 결정 | 이유 |
|---|---|---|
| OAuth 프로젝트 | `yen-back` (2026-11-26 `admob.googleapis.com` 활성화) | 결제가 꺼져 있어 비용이 청구될 수 없음 |
| 토큰 보관 | Kubernetes Secret `monitoring/app-metrics-admob-oauth` | Secret Manager는 활성 버전 무료 한도를 이미 넘어 쓰지 않음. Git에도 두지 않음 |
| 권한 | `admob.readonly` | 읽기만 가능 |
| 게시 상태 | 프로덕션 | 테스트 상태에서는 갱신 토큰이 7일 뒤 만료됨 |

설정 순서 (최초 1회, 2026-11-26 완료)

- [x] `yen-back` 프로젝트의 Google 인증 플랫폼에서 브랜딩 입력, 대상 "외부", 프로덕션으로 게시
- [x] 클라이언트 만들기 → "데스크톱 앱" → JSON을 infra `.secrets/`에 저장 (gitignore 대상)
- [x] `python3 scripts/admob-oauth-setup.py .secrets/<파일>.json` 실행 → woohalabs 계정으로 허용 ("확인되지 않은 앱" 경고는 본인 앱이므로 고급에서 계속)

토큰이 취소되거나 6개월 동안 쓰이지 않으면 만료됩니다. AppMetricsCollectStale(source=admob) 알림이 오면 마지막 단계를 다시 실행합니다.

## 2026-11-26 점검 결과

### AdMob (pub-8516861197467665)

| 항목 | 결과 |
|---|---|
| 정책 센터 | 위반 없음 |
| 리뷰맵 Android·iOS | 준비됨, 매칭률 100% |
| 돌려받엔 iOS | 검토 필요. 스토어·Firebase 연결 완료, 앱 인증은 app-ads.txt 불일치 메시지로 미완료 (재확인해도 같음) |
| 돌려받엔 Android, 라익찍스 2개 | 검토 필요. 스토어 미공개라 연결 불가 |
| 유럽 동의 메시지 | 게시 중. 리뷰맵 2개와 돌려받엔 iOS 포함 |
| 세금 정보 | 미입력 (계정 소유자가 직접 입력) |
| 미디에이션 | 그룹 없음. 리뷰맵 앱에 Unity 어댑터가 들어 있지만 쓰이지 않음 |

최근 7일 수입은 그 전 7일보다 줄었습니다. 활성 사용자 감소와 함께 나타났고, 그 전 주는 11월 중순 강제 업데이트 때 구버전 사용자가 한꺼번에 접속해 높았던 것으로 추정합니다. 실제 수치는 대시보드에서 봅니다(이 저장소는 공개라 사업 수치를 적지 않음).

`woohalabs.com/app-ads.txt`의 Content-Type이 `text/plain,text/plain`으로 중복되던 것을 고쳤습니다(infra #1204). 돌려받엔 인증 실패의 원인인지는 확인되지 않았습니다.

### 리뷰맵 앱에서 찾은 문제

| 문제 | 근거 | 조치 |
|---|---|---|
| 앱 오프닝 광고 표시율이 40% 안팎 | GA4 이벤트 app_open_ad_loaded 대비 app_open_ad_shown | 한 세션에 한 번만 보여주면서 표시 직후 다시 받아 버리던 로드 제거, 시작 화면에서 로드를 잠시 기다림 |
| 비정상 종료 없는 사용자 비율이 정상 범위 밖 | 상위 문제가 모두 실제 종료가 아닌 로딩 실패 | 듣는 쪽이 없는 Future 오류 처리, 종료되지 않은 오류는 fatal로 기록하지 않음 |
| 광고 노출을 원격으로 끌 수 없음 | 광고 관련 Remote Config 키 없음 | 광고 스위치 키 추가 |
| 선택 업데이트 안내가 동작하지 않음 | `updateType`이 recommended를 반환하지 않음 | 판정 로직 수정 |

### Google Ads

최근 28일 동안 사실상 게재되지 않았습니다. 리뷰맵 두 캠페인의 광고 효력은 이미 "좋음"(제목 5, 설명 5, 이미지 9, 동영상 4)이라 소재보다 예산·대상이 원인으로 보입니다. Google 도움말은 예산이 작은 전환수 최대화 캠페인이 전환을 얻지 못할 수 있다고 설명합니다(support.google.com/google-ads/answer/7100895).

| 캠페인 | 변경 전 | 변경 후 (2026-11-26) |
|---|---|---|
| 리뷰맵-안드로이드 | 서울 | 대한민국 (예산은 그대로, 결정 대기) |
| 리뷰맵-iOS | 운영 | 일시중지 |
| 돌려받엔-iOS | 운영 | 일시중지 (1.1.0 출시, AdMob 인증, 설치 전환 연결 뒤 재개) |

예산은 2.2.1 출시 뒤에 정합니다. 전환 100건 전에는 설정을 자주 바꾸지 않는 것이 좋습니다(support.google.com/google-ads/answer/6247380).

## 할 일

- [x] 리뷰맵 2.2.1 코드 머지 (reviewmaps #293), Remote Config v3 배포
- [ ] 리뷰맵 2.2.1 실기기 확인 후 스토어 배포 → Remote Config `{platform}_latest_version`을 2.2.1로 올림
- [ ] 리뷰맵-안드로이드 예산 결정 (개발자)
- [ ] 돌려받엔 iOS AdMob 앱 인증 재확인
- [x] 돌려받엔 1.1.0 출시 → first_open 전환을 Google Ads로 가져오기 → 캠페인 재개 (2026-11-28)
- [ ] 돌려받엔에 Crashlytics 추가 여부 결정 (개인정보처리방침, App Store 개인정보 신고, 새 빌드 필요). 추가하면 `apps`의 `crashlytics: true`
- [ ] 라익찍스 App Store 심사 통과 → `released`에 추가, AdMob 스토어 연결, GA4 연결, 개인정보 신고 갱신
- [ ] AdMob 세금 정보 입력, Google Ads 보안 제안(관리자 2명, 허용 이메일 도메인) 검토 (계정 소유자)
- [ ] 리뷰맵 2.2.1 배포 1~2주 뒤 앱 오프닝 표시율 60% 이상, 비정상 종료 없는 사용자 95% 이상인지 확인

## 문제 해결

| 증상 | 확인 |
|---|---|
| GA4 403 | GA4 속성 액세스 관리에 GSA가 뷰어로 있는지, `analyticsdata.googleapis.com` 활성화 여부 |
| Remote Config 403 | 앱 Firebase 프로젝트의 `roles/cloudconfig.viewer` (`roles/firebaseremoteconfig.viewer`라는 역할은 없음) |
| insufficient authentication scopes | 메타데이터 토큰 요청에 `scopes=.../analytics.readonly`가 있는지 |
| 값이 안 바뀜 | `app_metrics_collect_ok`, `kubectl -n monitoring logs deploy/app-metrics-exporter` |
