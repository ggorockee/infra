# Grafana 대시보드

Prometheus 메트릭 모니터링을 위한 Grafana 대시보드 JSON 파일입니다.

## 대시보드 목록

### ReviewMaps HTTP Metrics
- 파일: `reviewmaps-dashboard.json`
- UID: `reviewmaps-http-metrics`
- 메트릭 Prefix: `reviewmaps_`

**포함된 패널**:
- Request Rate (RPS): 초당 요청 수
- Response Time (Latency): P50, P95, P99 응답 시간
- Error Rate (5xx): 5xx 에러율
- Active Connections: 현재 활성 연결 수
- Request/Response Size: 평균 요청/응답 크기
- HTTP Status Codes: HTTP 상태 코드별 요청 수
- Endpoint Summary: 엔드포인트별 RPS 및 P95 지연시간 요약

### ReviewMaps CronJob & DB 적재
- 파일: `reviewmaps-cronjob-dashboard.json`
- UID: `reviewmaps-cronjob`
- 데이터소스: Prometheus(kube-state-metrics), ReviewMaps-DB(Cloud SQL PostgreSQL)

**포함된 패널**:
- CronJob별 마지막 성공 후 경과 시간, 다음 실행 예정, 실패/실행 중 Job 수
- Job 실행 구간 타임라인 (CronJob 이름별로 묶어 줄 수를 줄이고 세로를 키움, 2026-11-30), 최근 Job 실행 시간
- 오늘(KST) 적재 건수, 활성 캠페인 수, 마지막 적재 시각
- 마감 지난 잔존 캠페인 수 (cleanup soft delete 검증)
- 오늘 플랫폼별 적재 건수, 플랫폼별 마지막 적재 시각, 최근 14일 갱신일 분포

### 돌려받엔 (yen-back)
- 파일: `yen-back-dashboard.json`
- UID: `yen-back`
- 메트릭 Prefix: `yenback_` (+ go_\*, process_\* `namespace="yen-back"`)

**포함된 패널**:
- 한눈에 보기: 서버 상태, 배포 버전, 환율 기준일 경과, 100엔 환율, 마지막 수집 성공 후 경과, 분당 요청
- API: 경로별 요청 수, P50/P95/P99 응답 시간, 5xx 오류율, 상태 코드별 요청
- 앱 사용 현황: 플랫폼별 요청, 앱 버전별 요청, 활동 이벤트(24시간·시간당), 거부된 이벤트
- 환율 수집: 수집 실행 결과, 수출입은행 API 호출 수, 환율 추이
- 런타임(접힘): 메모리, CPU, 고루틴·처리 중 요청
- 알림 규칙: kube-prometheus-stack valuefile의 `yen-back-server` 그룹

### 라익찍스 (like-zzix)
- 파일: `like-zzix-dashboard.json`
- UID: `like-zzix`
- 메트릭 Prefix: `likezzix_` (+ go_\*, process_\* `namespace="like-zzix"`)

**포함된 패널**:
- 한눈에 보기: 서버 상태, 배포 버전, 분당 요청, 앱 실행·Perfect Match·저장 사진(24시간)
- 촬영 퍼널: 프리셋별 선택·Perfect Match 전환율·저장, 퍼널 추이, 사진 저장 실패율, 카메라 사용 불가 비율
- 앱 사용 현황: 플랫폼별 요청, 앱 버전별 요청(강제 업데이트 후 구버전 잔존 확인), 업데이트 안내 반응, 이벤트 추이, 거부된 이벤트
- API: 경로별 요청 수, P50/P95/P99 응답 시간, 5xx 오류율, 상태 코드별 요청
- 런타임(접힘): 메모리, CPU, 고루틴·처리 중 요청
- 모든 차트 설명은 [무엇]/[보는 법]/[범위] 3단, 색상 기준 = 알림 기준
- 알림 규칙: kube-prometheus-stack valuefile의 `like-zzix-server` 그룹 (`like-zzix.server`, `like-zzix.app`)

### 클러스터 전체 현황
- 파일: `cluster-overview-dashboard.json`
- UID: `cluster-overview`
- 데이터소스: Prometheus (node-exporter, kube-state-metrics, Istio gateway, blackbox exporter, postgres-exporter, ArgoCD, cert-manager, External Secrets)

**포함된 패널**:
- 발생 중 알림 (등급별 수, 목록), 서비스 접속 상태 (외부 URL 9개 · 내부 Redis 2개)
- 노드 CPU/메모리/디스크, 클러스터 requests 예약률
- 사용 불가 워크로드, 비정상 Pod, 컨테이너 재시작, 메모리 limit 대비 사용률, PVC 사용률
- 서비스별 요청 수·5xx·4xx·P95 (Istio gateway)
- 접속 시간, HTTPS 인증서 남은 일수
- ArgoCD 앱 상태, 인증서/ExternalSecret/Istio 설정 오류
- Cloud SQL 접속·연결 수·DB 크기·캐시 적중률·트랜잭션

### 💰 광고비 관리
- 파일: `ads-cost-dashboard.json`
- UID: `ads-cost`
- 데이터소스: Prometheus (app-metrics-exporter의 `app_ads_*`)

**포함된 패널**:
- 지금 판정(캠페인별 이유·권장 조치), 하루치(오늘·어제·증감·7일 합계·예산 사용률·날짜별 추이), 누적(이번 달·지난달·월말 예상·누적 곡선·날짜별 표)
- 모든 칸·그래프는 캠페인별 값과 전체 합계를 함께 비교
- 캠페인별 종합·비중·7일 비교, 단가(CPC·CPM·CTR), 발생 중 알림
- 📅 파랑 = 하루치, Σ 보라 = 누적. 설명: `claudedocs/3-모니터링/3.3-앱-광고-스토어-광고비-모니터링.md`

### (삭제) Ojeomneo HTTP Metrics
- 2026-11-15 오점너 서비스 중지로 `ojeomneo-dashboard.json` 삭제 (git 이력에 보존, `claudedocs/9-중지된-서비스/9.1-오점너-서비스-중지.md`)

## 자동 배포

이 디렉터리의 JSON은 `templates/grafana/configmap-custom-dashboards.yaml`이 ConfigMap으로 만들고 Grafana sidecar가 자동 로드합니다. 아래 수동 Import는 로컬 테스트용입니다.

## Grafana 대시보드 Import 방법

### 1. Grafana UI에서 Import

1. Grafana에 로그인
2. 좌측 메뉴에서 **Dashboards** → **Import** 클릭
3. **Upload JSON file** 버튼 클릭
4. 대시보드 JSON 파일 선택:
   - `reviewmaps-dashboard.json`
5. Prometheus 데이터소스 선택
6. **Import** 버튼 클릭

### 2. Grafana API를 통한 Import

```bash
# Grafana 접속
kubectl port-forward -n monitoring svc/kube-prometheus-stack-grafana 3000:80

# ReviewMaps 대시보드 Import
curl -X POST http://admin:prom-operator@localhost:3000/api/dashboards/db \
  -H "Content-Type: application/json" \
  -d @reviewmaps-dashboard.json
```

**참고**: Grafana 기본 admin 비밀번호는 Secret에서 확인:
```bash
kubectl get secret -n monitoring kube-prometheus-stack-grafana \
  -o jsonpath="{.data.admin-password}" | base64 --decode
```

### 3. ConfigMap을 통한 자동 Import (권장)

Grafana는 ConfigMap을 통해 대시보드를 자동으로 로드할 수 있습니다.

```bash
# ConfigMap 생성
kubectl create configmap grafana-dashboards \
  --from-file=reviewmaps-dashboard.json \
  -n monitoring

# Grafana values.yaml에 다음 설정 추가:
# dashboardProviders:
#   dashboardproviders.yaml:
#     apiVersion: 1
#     providers:
#     - name: 'default'
#       orgId: 1
#       folder: ''
#       type: file
#       disableDeletion: false
#       editable: true
#       options:
#         path: /var/lib/grafana/dashboards/default
#
# dashboards:
#   default:
#     reviewmaps:
#       json: |
#         (paste reviewmaps-dashboard.json content)
```

## 대시보드 메트릭 설명

### Counter 메트릭
- `reviewmaps_http_requests_total`: HTTP 요청 총 횟수 (method, path, status 라벨)

### Histogram 메트릭
- `reviewmaps_http_request_duration_seconds`: HTTP 요청 지연시간 (method, path 라벨)

### Gauge 메트릭
- `reviewmaps_http_active_connections`: 현재 활성 HTTP 연결 수

### Summary 메트릭
- `reviewmaps_http_request_size_bytes`: HTTP 요청 크기 (method, path 라벨)
- `reviewmaps_http_response_size_bytes`: HTTP 응답 크기 (method, path 라벨)

## PromQL 쿼리 예시

**Request Rate (초당 요청 수)**:
```promql
rate(reviewmaps_http_requests_total[5m])
```

**P95 Response Time**:
```promql
histogram_quantile(0.95, rate(reviewmaps_http_request_duration_seconds_bucket[5m]))
```

**Error Rate**:
```promql
sum(rate(reviewmaps_http_requests_total{status=~"5.."}[5m]))
  / sum(rate(reviewmaps_http_requests_total[5m]))

```

## 대시보드 커스터마이징

대시보드를 커스터마이징하려면:
1. Grafana UI에서 대시보드 수정
2. 우측 상단 설정(톱니바퀴) 아이콘 → **JSON Model** 클릭
3. JSON 복사
4. 해당 JSON 파일에 붙여넣기
5. Git에 커밋

## 주의사항

- 대시보드 UID는 고유해야 합니다 (충돌 시 Import 실패)
- Prometheus 데이터소스 UID가 `prometheus`가 아닌 경우, JSON에서 수정 필요
- 시간대(Timezone)는 `Asia/Seoul`로 설정되어 있습니다
- 새로고침 주기는 30초로 설정되어 있습니다
