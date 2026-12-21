# GCP Terraform 리소스 현황

**최종 업데이트**: 2026-12-17 (새 프로젝트로 이관 1·2차)
**프로젝트**: sunlit-context-518011-d5
**리전**: asia-northeast3 (서울)

---

## 📊 현재 배포된 리소스 (Phase 1)

### ✅ 네트워킹 (5개 리소스)

| 리소스 유형 | 이름 | 상태 | 설명 |
|------------|------|------|------|
| VPC Network | `woohalabs-prod-vpc` | 🟢 Active | 메인 VPC 네트워크 |
| Subnet | `woohalabs-prod-private-subnet` | 🟢 Active | Private 서브넷 (10.0.0.0/24) |
| Cloud Router | `woohalabs-prod-router` | 🟢 Active | NAT용 라우터 |
| Cloud NAT | `woohalabs-prod-nat` | 🟢 Active | 외부 통신용 NAT 게이트웨이 |
| Firewall Rule | `woohalabs-prod-allow-internal` | 🟢 Active | 내부 통신 허용 규칙 |

**네트워크 CIDR 구성**:
- Primary Subnet: `10.0.0.0/24` (256 IPs)
- Pods Range: `10.1.0.0/16` (65,536 IPs)
- Services Range: `10.2.0.0/16` (65,536 IPs)

### ✅ 컴퓨팅 (1개 리소스)

| 리소스 유형 | 이름 | 상태 | 설명 |
|------------|------|------|------|
| GKE Autopilot | `woohalabs-prod-gke-cluster` | 🟢 Active | Kubernetes 클러스터 (Autopilot) |

**GKE 클러스터 상세**:
- 모드: Autopilot (완전 관리형)
- 리전: asia-northeast3 (Multi-AZ)
- Release Channel: REGULAR
- Maintenance Window: 03:00 UTC (12:00 KST)
- Network: woohalabs-prod-vpc
- Subnet: woohalabs-prod-private-subnet

### ✅ 모니터링 IAM·Pub/Sub (11개 리소스, `module.monitoring`)

| 리소스 유형 | 이름 | 상태 | 설명 |
|------------|------|------|------|
| Service Account | `monitoring-reader-prod@sunlit-context-518011-d5.iam.gserviceaccount.com` | 🟢 Active | Cloud Monitoring 지표 읽기 전용 계정 |
| Project IAM Member | `roles/monitoring.viewer` → monitoring-reader-prod | 🟢 Active | 지표 조회만 가능 (쓰기·설정 변경 불가) |
| Service Account IAM Member | `roles/iam.workloadIdentityUser` → `sunlit-context-518011-d5.svc.id.goog[monitoring/prometheus-stackdriver-exporter]` | 🟢 Active | Workload Identity (키 파일 없음) |
| Service Account | `app-metrics-reader-prod@sunlit-context-518011-d5.iam.gserviceaccount.com` | 🟢 Active | 앱 지표(GA4, Firebase Remote Config) 읽기 전용 계정. 이 프로젝트 권한 없음, GA4 뷰어와 `roles/firebaseremoteconfig.viewer`는 대상 쪽에서 부여 |
| Service Account IAM Member | `roles/iam.workloadIdentityUser` → `sunlit-context-518011-d5.svc.id.goog[monitoring/app-metrics-exporter]` | 🟢 Active | Workload Identity (키 파일 없음) |
| Project Service (2) | `pubsub.googleapis.com`, `billingbudgets.googleapis.com` | 🟢 Active | 크레딧 감시용 API (끌 때 비활성화하지 않음) |
| Pub/Sub Topic | `gcp-credit-budget` | 🟢 Active | 결제 예산 `gcp-free-credit`(gcloud로 만듦)이 사용 금액을 보냄 |
| Pub/Sub Topic IAM Member | `roles/pubsub.publisher` → `billing-budget-alert@system.gserviceaccount.com` | 🟢 Active | 예산 알림 발신 권한 |
| Pub/Sub Subscription | `gcp-credit-budget-exporter` (pull, 1일 보관) | 🟢 Active | app-metrics-exporter가 10분마다 가져감 |
| Pub/Sub Subscription IAM Member | `roles/pubsub.subscriber` → app-metrics-reader-prod | 🟢 Active | 이 구독만 읽기·확인 |

**용도**: Cloud SQL CPU·메모리·디스크 사용률을 prometheus-stackdriver-exporter가 읽어 Prometheus 알림·대시보드에 사용. 상세는 `claudedocs/cloudsql-monitoring.md`.

---

## 🔄 Phase 2 예정 리소스 (미배포)

### ⏸️ 데이터베이스

| 리소스 유형 | 예정 이름 | 상태 | 우선순위 |
|------------|----------|------|---------|
| Cloud SQL | `woohalabs-prod-cloudsql` | ⏸️ Pending | High |

### ⏸️ 네트워킹 & 보안

| 리소스 유형 | 예정 이름 | 상태 | 우선순위 |
|------------|----------|------|---------|
| Load Balancer | `woohalabs-prod-lb` | ⏸️ Pending | High |
| Cloud DNS | `woohalabs-prod-dns` | ⏸️ Pending | Medium |
| SSL Certificate | `woohalabs-prod-ssl` | ⏸️ Pending | High |
| Cloud Armor | `woohalabs-prod-armor` | ⏸️ Pending (2026-12-07 미사용 정책 삭제, L7 LB 도입 전에는 붙일 곳 없음) | Medium |

### ⏸️ 기타

| 리소스 유형 | 예정 이름 | 상태 | 우선순위 |
|------------|----------|------|---------|
| External Secrets | `woohalabs-prod-secrets` | ⏸️ Pending | Low |
| IAM Roles | `woohalabs-prod-iam-*` | ⏸️ Pending | Medium |

---

## 📈 리소스 히스토리

### 2026-12-17: 새 프로젝트 `sunlit-context-518011-d5`로 이관 1차

- 상태 버킷과 `project_id`를 새 프로젝트로 변경. 이 apply부터 Terraform은 새 프로젝트만 관리함 (옛 `yanggo-514212` 자원과 상태 버킷 `yanggo-514212-tfstate`는 2026-12-21 프로젝트 삭제 요청으로 함께 사라짐)
- 새로 생성: GKE와 노드풀 2개, Cloud SQL(DB 3개·사용자 3개), VPC Peering, 모니터링 서비스 계정, 크레딧 감시 Pub/Sub
- 1차 apply 완료: 25개 생성, Cloud SQL 사설 IP `172.20.0.3`
- 2차: ESO CRD 11개를 Helm 소유권 표시와 함께 먼저 설치한 뒤 `external_secrets` 모듈을 다시 켬
- `hotsao` DB·사용자는 Terraform 밖이라 gcloud로 만듦
- 비용: 구성이 같아 월 예상 비용은 옛 프로젝트와 같음. 전환 기간에는 양쪽에서 각각의 크레딧이 쓰임

### 2026-12-07: 쓰이지 않던 Cloud Armor 정책 제거

**삭제된 리소스**: 1개 (`module.cloud_armor`의 `google_compute_security_policy.gke_istio_policy`, 이름 `prod-gke-istio-security-policy`, 규칙 8개)

**변경 내역**:
- 운영 점검에서 발견: 정책은 만들어져 있었지만 연결된 백엔드 서비스가 없어 트래픽을 전혀 거르지 않았음. 이 문서에는 "주석 처리"로 적혀 있었으나 `main.tf`에서는 켜져 있었음 (문서와 실제 불일치)
- Istio ingress는 L4(targetPool) 로드밸런서라 Cloud Armor를 붙일 수 없음
- `main.tf`에서 `module "cloud_armor"` 주석 처리 → apply 시 정책 삭제

**비용 영향**: 월 약 14,000원 절감 (Cloud Armor 정책·규칙 요금, 2026-12 결제 보고서 기준)

---

### 2026-12-14: GCP 무료 크레딧 소진 감시

**배포된 리소스**: 6개 (`module.monitoring`)

**변경 내역**:
- API 활성화 `pubsub.googleapis.com`(이미 켜져 있음), `billingbudgets.googleapis.com`
- Pub/Sub 토픽 `gcp-credit-budget`, 구독 `gcp-credit-budget-exporter`, 발신·구독 권한
- 결제 예산 `gcp-free-credit`은 결제 계정 리소스라 Terraform이 아니라 gcloud로 만듦 (Terraform 서비스 계정에 결제 권한 없음)
- 출력 `credit_budget_topic` 추가
- 문서 `claudedocs/3-모니터링/3.7-GCP-크레딧-소진-모니터링.md`

**비용 영향**: 사실상 없음 (Pub/Sub 월 10GiB 무료, 예산 알림은 하루 수십 건·건당 1KB 미만, 결제 예산 무료)

---

### 2026-11-26: 앱 지표 읽기 전용 서비스 계정 추가

**배포된 리소스**: 2개 (`module.monitoring`)

**변경 내역**:
- GSA `app-metrics-reader-prod` 생성 (이 프로젝트 권한 없음)
- Workload Identity 바인딩: KSA `monitoring/app-metrics-exporter` → GSA
- 용도: GA4와 Firebase Remote Config 값을 Grafana 대시보드·알림에 사용 (`claudedocs/app-metrics-monitoring.md`)
- 프로젝트 밖 권한: GA4 속성 뷰어, 앱 Firebase 프로젝트의 `roles/firebaseremoteconfig.viewer` (Terraform 관리 대상 아님)
- 수동 활성화한 API: `analyticsdata.googleapis.com`, `firebaseremoteconfig.googleapis.com`

**비용 영향**: 없음 (서비스 계정·IAM·GA4 Data API·Remote Config API 무료)

---

### 2026-11-13: Cloud Monitoring 읽기 전용 서비스 계정 추가

**배포된 리소스**: 3개 (`module.monitoring`, 신규 모듈 `modules/monitoring`)

**변경 내역**:
- GSA `monitoring-reader-prod` 생성
- `roles/monitoring.viewer` 프로젝트 권한 부여
- Workload Identity 바인딩: KSA `monitoring/prometheus-stackdriver-exporter`
- 출력 `monitoring_reader_email` 추가

**비용 영향**: 서비스 계정·IAM은 무료. Cloud Monitoring 읽기 API는 반환 시계열 월 100만 개까지 무료 (예상 약 26만 개/월 → $0)

### 2026-11-13: GKE Managed Prometheus 비활성화

**배포된 변경사항**: GKE 클러스터 `monitoring_config.managed_prometheus.enabled = false`

**변경 내역**:
- 클러스터 내 kube-prometheus-stack(Prometheus + Grafana)으로 모니터링 일원화, 중복 수집 경로 제거
- `gcloud container clusters update --disable-managed-prometheus`로 선반영 후 Terraform 코드에 명시 (drift 방지)
- gmp-system collector/operator Pod 제거됨, 사용 중이던 PodMonitoring/Rules 리소스 없음
- 리소스 수 변동 없음 (클러스터 설정 변경)

**비용 영향**: Managed Service for Prometheus 수집 비용 제거 (시스템 메트릭은 Cloud Monitoring 무료 범위 유지)

### 2025-12-15: ArgoCD-Istio Ingress Gateway 통합 완료

**배포된 변경사항**: ArgoCD Service 타입 변경 및 Istio 통합
**예상 소요 시간**: 약 3-5분

**변경 내역**:
- ArgoCD Service 타입: LoadBalancer → ClusterIP
- ArgoCD 도메인 설정: argocd.ggorockee.com
- OAuth redirectURI 업데이트: argocd.ggorockee.com/api/dex/callback
- Istio VirtualService 활성화 (이미 설정되어 있음)
- 외부 접근 경로: Istio Ingress Gateway (34.50.12.202) → main-gateway → argocd-vs → argocd-server

**통합 효과**:
- 중복 LoadBalancer 제거 (월 비용 절감: $15-20 예상)
- 통합 Gateway를 통한 일관된 보안 정책 적용
- TLS 인증서 자동 갱신 (cert-manager)
- 트래픽 관리 중앙화 (main-gateway)

**트래픽 흐름**:
```
Internet → argocd.ggorockee.com (HTTPS)
       ↓
34.50.12.202 (Istio Ingress Gateway)
       ↓
main-gateway (istio-system namespace)
       ↓
argocd-vs VirtualService (argocd namespace)
       ↓
argocd-server Service (ClusterIP)
       ↓
argocd-server Pod
```

### 2025-12-14: Phase 1 배포 완료

**배포된 리소스**: 6개
**소요 시간**: 약 9분 23초

**변경 내역**:
- VPC 네트워크 생성: woohalabs-prod-vpc
- Private 서브넷 생성: woohalabs-prod-private-subnet
- Cloud Router 생성: woohalabs-prod-router
- Cloud NAT 생성: woohalabs-prod-nat
- 방화벽 규칙 생성: woohalabs-prod-allow-internal
- GKE Autopilot 클러스터 생성: woohalabs-prod-gke-cluster

**Terraform 출력**:
```
Apply complete! Resources: 6 added, 0 changed, 0 destroyed.

Outputs:
gke_cluster_endpoint = <sensitive>
gke_cluster_name = "woohalabs-prod-gke-cluster"
network_name = "woohalabs-prod-vpc"
```

---

## 💰 예상 월별 비용

| 리소스 카테고리 | 월 예상 비용 (USD) | 비율 |
|----------------|------------------|------|
| GKE Autopilot | $50-70 | 38-54% |
| Cloud NAT | $35-40 | 27-31% |
| Cloud Storage | $5-10 | 4-8% |
| 네트워킹 (VPC, Subnet) | $0-5 | 0-4% |
| **총합** | **$90-125** | **100%** |

**예산 대비**: $130/월 예산 → 약 69-96% 사용 예정

---

## 🔧 Terraform 모듈 구조

### 활성화된 모듈 (Phase 1)

**environments/prod/main.tf**:
```
✅ module.networking
   - VPC, Subnet, Router, NAT, Firewall

✅ module.gke
   - GKE Autopilot Cluster

✅ module.monitoring (2026-11-13)
   - Cloud Monitoring 읽기 전용 GSA, monitoring.viewer, Workload Identity
```

### 비활성화된 모듈 (Phase 2)

```
⏸️ module.cloud_sql (주석 처리)
⏸️ module.dns (주석 처리)
⏸️ module.cloud_armor (주석 처리)
⏸️ module.ssl_certificate (주석 처리)
⏸️ module.load_balancer (주석 처리)
⏸️ module.external_secrets (주석 처리)
⏸️ module.iam (주석 처리)
```

---

## 📝 문서 업데이트 규칙

**⚠️ 중요**: Terraform 리소스가 변경될 때마다 이 문서를 **반드시** 업데이트해야 합니다.

### 업데이트 트리거

다음 작업 시 이 문서를 함께 업데이트:

1. **리소스 추가/삭제**
   - `terraform apply`로 리소스 생성/삭제 시
   - 모듈 활성화/비활성화 시

2. **리소스 이름 변경**
   - 네이밍 컨벤션 변경 시
   - 환경(prod/dev/staging) 변경 시

3. **Phase 진행**
   - Phase 2, 3 등으로 진행 시
   - 우선순위 변경 시

4. **비용 변동**
   - 리소스 추가로 인한 비용 증가 시
   - 월별 실제 비용 확인 후

### 업데이트 체크리스트

Terraform 변경 시 다음을 확인:

- [ ] 현재 배포된 리소스 테이블 업데이트
- [ ] Phase 2 예정 리소스 상태 변경
- [ ] 리소스 히스토리에 변경 내역 추가
- [ ] 예상 월별 비용 재계산
- [ ] Terraform 모듈 구조 상태 업데이트
- [ ] 최종 업데이트 날짜 수정

### 커밋 메시지 규칙

```bash
# Terraform 리소스 변경 시
git commit -m "feat: Cloud SQL 모듈 추가

- Cloud SQL PostgreSQL 인스턴스 생성
- TERRAFORM_RESOURCES.md 업데이트
- Phase 2 진행률: 1/7 완료"
```

---

## 🔗 관련 문서

- [GCP Terraform Architecture](../../docs/gcp-terraform-architecture.md)
- [GKE Autopilot Strategy](../../docs/gcp-gke-autopilot-strategy.md)
- [GCP Migration Master Plan](../../docs/workload/gcp-migration-master-plan.md)
- [GitHub Actions Workflows](../../.github/workflows/README.md)

---

## 📞 문의 및 지원

Terraform 관련 문제 발생 시:
1. GitHub Actions 워크플로우 로그 확인
2. GCP Console에서 리소스 상태 확인
3. `terraform state list` 명령으로 State 확인
4. Issue 생성: `infra/issues`
