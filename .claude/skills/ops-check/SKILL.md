---
name: ops-check
description: 개발자가 "점검해줘"(또는 "점검", "전체 점검", "점검해줘 1,4" 처럼 번호 지정)라고 하면 사용. Chrome에서 [1] Google Cloud 콘솔(woohalabs12) 비용 절감 점검, [2] Google Ads 점검, [3] AdMob 점검, [4] monitoring.ggorockee.com 점검과 kubectl 대조, [5] 관리자 화면(리뷰맵·라익찍스·돌려받엔) 점검을 읽기 전용으로 하고 결과를 보고·기록한다.
---

# 운영 점검 ("점검해줘")

개발자가 "점검해줘"라고 하면 아래 5개 영역을 순서대로 점검한다. 번호를 붙이면("점검해줘 2,3") 그 영역만 한다. 만든 날 2026-12-07.

## 지켜야 할 것

- **읽기 전용.** 콘솔·대시보드·관리자 화면에서 저장·삭제·일시중지·예산 변경·제출 버튼을 누르지 않는다. 바꿀 것이 보이면 보고서에 "권고 조치"로 적고 개발자 승인을 받은 뒤 따로 한다.
- gcloud는 get/list/describe/read만 자유. create/update/delete는 실행 직전 승인. kubectl 조회는 자유.
- 비밀번호·토큰을 브라우저에 입력하지 않는다. 로그인이 풀려 있으면 개발자에게 로그인을 부탁하고 기다린다.
- 확인 창(alert/confirm)을 띄우는 버튼을 누르지 않는다. Chrome 도구가 2~3번 실패하면 멈추고 개발자에게 묻는다.
- 금액·사용자 수·수입·광고 고객 ID는 공개 저장소 문서에 쓰지 않는다. 점검 결과 파일은 로컬 전용 `claudedocs/planning/점검/`에만 둔다 (`.gitignore`에 등록됨, 커밋 금지).
- Cloud SQL 백업 꺼짐, 오점너 데이터 보존(Cloud SQL `ojeomneo` DB, GSM `prod-ojeomneo-*`, Redis PVC)은 의도된 결정이라 낭비로 지적하지 않는다. GCP 유료 업그레이드는 권하지 않는다(크레딧이 떨어지면 새 무료 계정으로 옮기기로 결정, 2026-12-04).
- 쿼리 결과만으로 "정상"이라 하지 않는다. 화면 값과 kubectl·콘솔 값을 맞대어 본 것만 정상으로 적고, 못 본 것은 "확인 못 함"으로 적는다.

## 0. 준비

1. 오늘 날짜·시각(KST)을 확인하고 보고서 제목에 쓴다.
2. `kubectl config current-context`가 `gke_sunlit-context-518011-d5_asia-northeast3-a_woohalabs-prod-gke`인지 확인 (kubeconfig `~/.kube/config-sunlit`, 계정 woohalabs12).
3. `python3 scripts/app-status.py`를 돌려 스토어·AdMob 승인·발생 중 알림·수입·잔존율·ArgoCD 요약을 기준값으로 잡는다 (실패하면 실패 사유만 적고 계속).
4. 지난 점검 결과 `claudedocs/planning/점검/` 의 가장 최근 파일이 있으면 읽어 "지난번 권고 조치"가 처리됐는지 이번에 함께 본다.
5. Chrome 도구는 ToolSearch 한 번으로 한꺼번에 불러온다 (tabs_context_mcp, tabs_create_mcp, navigate, computer, read_page, get_page_text, find, javascript_tool, read_console_messages, read_network_requests, tabs_close_mcp). `tabs_context_mcp`로 시작하고 새 탭에서 작업한다.
6. Chrome이 여러 대 연결돼 있을 수 있다(맥·Windows). 계정이 모두 로그인된 것은 맥 Chrome이므로 `list_connected_browsers`로 macOS 브라우저를 확인하고, 다르면 개발자에게 물어 `select_browser`로 고른다 (2026-12-07 Windows Chrome에 잘못 붙어 시간 낭비).
7. Google 계정이 여러 개 로그인돼 있다. 화면 오른쪽 위 계정을 반드시 확인한다: GCP = `woohalabs12`, Google Ads·AdMob = `woohalabs@gmail.com`. URL의 `authuser=` 또는 `/u/<번호>/`로 계정을 고르고, 어느 번호인지 이번에 확인한 값을 보고서에 적어 다음 점검에 쓴다.

## [1] Google Cloud 콘솔 비용 절감 (계정 woohalabs12, 프로젝트 sunlit-context-518011-d5)

Chrome:
- 결제 > 개요: 무료 체험 크레딧 잔액·종료일, 이번 달 비용, 하루 평균으로 본 **크레딧 소진 예상일**(맨 위에 보고).
- 결제 > 보고서: 이번 달 서비스별·SKU별 상위 10개, 지난달 같은 기간 대비 늘어난 항목.
- 추천(Recommender) 페이지: 유휴 리소스·크기 조정 추천 (Recommender API가 꺼져 있어 gcloud 추천 조회는 안 됨, 콘솔에서 본다).
- 결제 계정에 연결된 프로젝트 목록: sunlit-context-518011-d5 말고 (옛 yanggo-514212는 2026-12-21 이관 뒤 보존 중, 삭제 전까지 비용 확인) 비용이 나는 프로젝트가 있는지.

kubectl·gcloud 조회로 낭비 후보 찾기 (모두 읽기):
- 붙어 있지 않은 디스크: `gcloud compute disks list --filter="-users:*"`
- 쓰지 않는 고정 IP: `gcloud compute addresses list --filter="status=RESERVED"` (Istio ingress `34.64.61.36`만 정상)
- 로드밸런서·포워딩 규칙: `gcloud compute forwarding-rules list` (Istio ingress 하나 외에 남은 것)
- 스냅샷·이미지: `gcloud compute snapshots list`, `gcloud compute images list --no-standard-images`
- Released 상태 PV와 쓰지 않는 PVC: `kubectl get pv`, `kubectl get pvc -A`
- 노드 사용률 대비 크기: `kubectl top nodes`, `kubectl describe nodes`의 requests 합계 (노드 e2-highmem-2 × 2)
- Cloud SQL 티어·디스크: `gcloud sql instances describe prod-woohalabs-cloudsql` (CPU·메모리 사용률은 Grafana `cluster-overview`의 Cloud SQL 칸)
- 로그 수집량: 콘솔 로깅 > 로그 스토리지(앱 로그는 원래 안 받음, 늘었으면 원인)
- Artifact Registry·Cloud Storage 용량: `gcloud artifacts repositories list`, `gcloud storage ls`
- Secret Manager 활성 버전 수: 비밀마다 오래된 활성 버전이 많으면 비활성화 후보 (`gcloud secrets versions list <이름> --filter="state=ENABLED"`)
- 켜진 유료 API: `gcloud services list --enabled` 중 쓰지 않는 것
- 추천 목록: `gcloud recommender recommendations list --project=sunlit-context-518011-d5 --location=<위치> --recommender=<이름>` (google.compute.instance.IdleResourceRecommender, google.compute.disk.IdleResourceRecommender, google.compute.address.IdleResourceRecommender, google.cloudsql.instance.IdleRecommender, google.cloudsql.instance.OverprovisionedRecommender)

보고: 후보마다 "무엇 / 왜 낭비로 보는지 / 예상 절감(월) / 지우면 생기는 위험 / 승인 필요". 지우지 않는다.

## [2] Google Ads (계정 woohalabs@gmail.com, ads.google.com)

- Chrome 광고 차단 확장이 ads.google.com을 막은 적이 있다. 화면이 비면 그것부터 의심하고 개발자에게 알린다.
- 캠페인 목록: 리뷰맵-안드로이드·리뷰맵-iOS·돌려받엔-iOS·돌려받엔-안드로이드·라익찍스-iOS·라익찍스-안드로이드 상태(게재 중·제한·일시중지), 어제·오늘·이번 달 비용, 노출·클릭·전환(설치/first_open), 설치당 비용.
- 하루 예산 대비 실제 비용: 예산은 Secret `monitoring/app-metrics-ads-budget`과 비교 (`kubectl -n monitoring get secret app-metrics-ads-budget -o jsonpath='{.data}'`를 디코드해 화면에만 쓰고 출력·문서에 금액을 남기지 않는다). Ads 화면에 Secret에 없는 캠페인이 있거나 예산이 다르면 보고.
- 경고: 계정 보호·정책 위반·결제 문제 배너, 캠페인 "제한됨" 사유, 리뷰맵-iOS 위치 설정(서울로 좁혀져 있던 문제).
- 규칙 "광고비 경고 메일(1.5배)"의 캠페인별 금액 조건이 지금 예산 × 1.5와 맞는지 (예산을 바꾸면 규칙이 옛 금액으로 남음).
- 도구 > 일괄 작업 > 규칙(`/aw/bulk/rules/management`, `/aw/rules`는 404): "광고비 경고 메일(1.5배)" 켜짐·최근 실행 기록, "자동 중지(2.2배)"는 일시중지 상태 유지(개발자 결정: 중지는 직접).
- Grafana `ads-cost` 대시보드의 같은 날 비용과 Ads 화면 비용이 맞는지 대조 (GA4는 몇 시간 늦음). 금액을 말할 때 하루치인지 누적인지 밝힌다.
- 예산·캠페인 상태는 절대 바꾸지 않는다. 판단(유지·줄이기·중지)은 근거 숫자와 함께 권고만.

## [3] AdMob (계정 woohalabs@gmail.com, admob.google.com, 게시자 pub-8516861197467665)

- 앱 목록: 앱별 승인 상태(준비됨·검토 필요·조치 필요), 스토어 연결, app-ads.txt 인증 상태.
- 정책 센터(`/v2/policycenter`): 위반·광고 게재 제한.
- 보고서: 어제·최근 7일 앱별·광고 단위별 수입, 노출, 요청, 매칭률, eCPM, 표시율. 노출 0인 광고 단위와 갑자기 줄어든 앱.
- Grafana `app-ads-overview`의 같은 기간 값과 대조 (GA4 기준이라 거의 같아야 함, 크게 다르면 수집기 문제 의심).
- 개인정보 보호 및 메시지: GDPR·IDFA 설명 메시지 게시 상태, 표시 수.
- 결제(지급): 주소·세금·지급 보류 경고.
- `curl -s https://woohalabs.com/app-ads.txt`가 정상인지 확인.

## [4] monitoring.ggorockee.com 점검과 kubectl 대조

Chrome에서 Grafana(Google 로그인 세션 사용, 비밀번호 입력 금지)를 열고 대시보드를 상단 바로가기 순서대로 본다: 클러스터 전체 현황(`cluster-overview`) → 앱·광고(`app-ads-overview`) → 광고비(`ads-cost`) → 리뷰맵 3개(`reviewmaps-cronjob`, `reviewmaps-scraper`, `reviewmaps-http-metrics`) → 라익찍스(`like-zzix`) → 돌려받엔. 각 대시보드에서 "No data"·오류 패널, 빨강·주황 칸, 시간 범위 기본값을 적는다.

같은 항목을 kubectl·Prometheus로 직접 조회해 화면 값과 맞대어 본다:

| 화면 항목 | 대조 명령 |
|-----------|-----------|
| Ready 노드 수·CPU·메모리 | `kubectl get nodes`, `kubectl top nodes` |
| 정상 아닌 Pod·재시작 | `kubectl get pods -A --field-selector=status.phase!=Running`, `kubectl get pods -A --sort-by='.status.containerStatuses[0].restartCount'` |
| Deployment·StatefulSet 가용 | `kubectl get deploy,sts -A` |
| CronJob 마지막 성공 | `kubectl get cronjob -A`, `kubectl get jobs -A --sort-by=.status.startTime` |
| ArgoCD Sync·Health | `kubectl -n argocd get applications` |
| 인증서 | `kubectl get certificate -A` |
| ExternalSecret | `kubectl get externalsecret -A` |
| PVC 사용률 | Prometheus `kubelet_volume_stats_used_bytes / kubelet_volume_stats_capacity_bytes` |
| 발생 중 알림 | `kubectl -n monitoring port-forward svc/kube-prometheus-stack-alertmanager 19093:9093` 후 `curl -s localhost:19093/api/v2/alerts` |
| 수집 대상 down | `kubectl -n monitoring port-forward svc/kube-prometheus-stack-prometheus 19090:9090` 후 `/api/v1/targets?state=active`에서 health가 up이 아닌 것 |
| 외부 주소 접속 | `curl -s -o /dev/null -w '%{http_code}'` 로 blackbox 대상 주소 직접 확인 |

화면과 kubectl이 다르면 "모니터링 문제"로 따로 적는다 (어느 패널, 어떤 쿼리, 화면 값, 실제 값). 기준은 `claudedocs/3-모니터링/3.4-모니터링-대시보드-점검-2026-11-28.md`의 방법을 따른다. 포트포워드는 끝나면 끈다.

## [5] 관리자 화면 점검

| 화면 | 주소 | 배포 |
|------|------|------|
| 리뷰맵 관리자 | https://admin.review-maps.com | `kubectl -n reviewmaps get deploy reviewmaps-admin` |
| 라익찍스 관리자 | https://like-zzix-admin.woohalabs.com | `kubectl -n like-zzix get deploy like-zzix-admin` |
| 돌려받엔 관리자 | https://yen-back-admin.woohalabs.com | `kubectl -n yen-back get deploy yen-back-admin` |

- 로그인 상태 확인(Google 로그인, 안 돼 있으면 개발자에게 로그인 요청). 허용 목록 밖 계정이면 거부되는 게 정상.
- 메뉴를 하나씩 열어 화면이 뜨는지, 콘솔 오류(`read_console_messages`, pattern `error|Error`), 네트워크 4xx·5xx(`read_network_requests`)가 있는지.
- 리뷰맵: 대시보드 숫자, "여행 상세(요일)" 수집 상태와 세션 만료일(만료 3일 전이면 재로그인 필요 보고), 카테고리 매핑의 미매핑 개수, 최근 변경 기록.
- 라익찍스: 프리셋 목록·갱신 시각, DB 연결 표시.
- 돌려받엔: 환율 기준일·"오래됨" 표시, 최근 환율 수집 결과, Places 오늘 사용량. 세션이 서버 메모리라 서버 재시작 뒤에는 다시 로그인이 정상.
- 휴대폰 폭에서도 메뉴(오른쪽 위 버튼)·주요 버튼이 가로 스크롤 없이 보이는지 한 화면 이상 확인 (창을 최소 폭으로 줄이면 sm 미만 배치가 나옴).
- 화면 숫자를 Grafana(`reviewmaps-http-metrics` 관리자 행, `like-zzix`)와 대조.
- 저장·삭제·다시 받기 같은 버튼은 누르지 않는다.

## 보고와 기록

1. 개발자에게 답: 맨 위에 한 줄 결론과 크레딧 소진 예상일, 그다음 영역별 표.

| 영역 | 상태 | 핵심 | 권고 조치 (승인 필요 여부) |
|------|------|------|----------------------------|
| [1] GCP 비용 | 🟢/🟡/🔴 | | |
| [2] Google Ads | | | |
| [3] AdMob | | | |
| [4] 모니터링 ↔ kubectl | | | |
| [5] 관리자 | | | |

그 아래에 "확인 못 함" 목록(이유 포함)을 반드시 둔다.

2. 같은 내용을 `claudedocs/planning/점검/<YYYY-MM-DD>-점검.md`에 저장한다 (로컬 전용, 금액 포함 가능, 커밋 금지). 권고 조치는 `[ ]` 체크박스로 적어 다음 점검에서 이어 본다.
3. 점검 중 모니터링이 잡지 못한 문제를 찾으면 알림·패널 추가를 권고 조치에 넣는다 (최우선 원칙 2).
4. 이 절차 자체가 바뀌면(주소·계정 번호·새 앱·새 대시보드) 이 파일을 고치고 PR로 남긴다.
