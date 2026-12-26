# 인프라 문서 목차

GKE 클러스터·GitOps·모니터링과 세 앱(리뷰맵·돌려받엔·라익찍스) 운영 문서입니다. 번호 순서대로 읽으면 됩니다.

번호 규칙: 큰 주제는 1, 2, 3, 그 아래는 1.1, 1.2, 다시 그 아래는 1.1.1. 파일 이름과 문서 첫 제목에 같은 번호가 붙습니다. 새 문서는 알맞은 묶음의 다음 번호로 추가하고 이 목차에 한 줄 넣습니다. 상태가 "참고"인 문서는 지난 작업 기록이라 지금 구성과 다를 수 있습니다.


## 1 원칙과 작업 기준

| 번호 | 문서 | 상태 | 마지막 수정 |
|------|------|------|-------------|
| 1.1 | 　[이 프로젝트의 최우선 원칙](1-원칙과-작업-기준/1.1-최우선-원칙.md) | 현재 기준 | 2026-11-27 |

## 2 앱 운영 (세 앱 공통)

| 번호 | 문서 | 상태 | 마지막 수정 |
|------|------|------|-------------|
| 2.1 | 　[앱 출시·광고 연동 절차서 (리뷰맵 · 돌려받엔 · 라익찍스)](2-앱-운영/2.1-앱-출시-광고-연동-절차서.md) | 현재 기준 | 2026-11-27 |
| 2.2 | 　[업데이트 안내 카드 (세 앱 공통 표준)](2-앱-운영/2.2-업데이트-안내-카드-표준.md) | 현재 기준 | 2026-11-27 |

## 3 모니터링

| 번호 | 문서 | 상태 | 마지막 수정 |
|------|------|------|-------------|
| 3.1 | 　[모니터링 재구축 설계: Grafana + Prometheus 단일 스택](3-모니터링/3.1-모니터링-설계-Grafana-Prometheus.md) | 현재 기준 | 2026-11-15 |
| 3.2 | 　[Cloud SQL 인스턴스 자원 모니터링 (Cloud Monitoring → Prometheus)](3-모니터링/3.2-Cloud-SQL-자원-모니터링.md) | 현재 기준 | 2026-11-15 |
| 3.3 | 　[앱·광고·스토어 모니터링](3-모니터링/3.3-앱-광고-스토어-광고비-모니터링.md) | 현재 기준 | 2026-11-29 |
| 3.4 | 　[모니터링 대시보드 점검 (2026-11-28 18:11~18:30 KST)](3-모니터링/3.4-모니터링-대시보드-점검-2026-11-28.md) | 현재 기준 | 2026-11-29 |
| 3.5 | 　[OpenTelemetry·SigNoz 남은 설정 정리](3-모니터링/3.5-OpenTelemetry-SigNoz-정리.md) | 현재 기준 | 2026-11-28 |
| 3.7 | 　[GCP 무료 크레딧 소진 모니터링](3-모니터링/3.7-GCP-크레딧-소진-모니터링.md) | 현재 기준 | 2026-12-14 |
| 3.8 | 　[매일 점검 메일](3-모니터링/3.8-매일-점검-메일.md) | 현재 기준 | 2026-12-26 |
| **3.6** | **이전 모니터링 기록 (2025-12~2026-01, 지금 구성과 다름)** | | |
| 3.6.1 | 　　[모니터링 스택 설정 완료 요약](3-모니터링/3.6.1-모니터링-스택-설정-요약.md) | 참고 (지난 기록) | 2026-11-13 |
| 3.6.2 | 　　[Observability 개선 작업 요약](3-모니터링/3.6.2-Observability-개선-요약.md) | 참고 (지난 기록) | 2026-11-28 |
| 3.6.3 | 　　[Prometheus 메트릭 수집 구현 계획서](3-모니터링/3.6.3-Prometheus-메트릭-수집-구현-계획.md) | 참고 (지난 기록) | 2025-12-20 |
| 3.6.4 | 　　[ReviewMaps 통합 모니터링 구현 가이드](3-모니터링/3.6.4-리뷰맵-통합-모니터링-가이드.md) | 참고 (지난 기록) | 2025-11-28 |
| 3.6.5 | 　　[ReviewMaps 커스텀 메트릭 개발 요청서](3-모니터링/3.6.5-리뷰맵-커스텀-메트릭-요청서.md) | 참고 (지난 기록) | 2026-01-02 |
| 3.6.6 | 　　[K8s 리소스 사용률 모니터링 가이드](3-모니터링/3.6.6-K8s-리소스-사용률-모니터링-가이드.md) | 참고 (지난 기록) | 2026-01-02 |
| 3.6.7 | 　　[Logging Stack Evolution Plan: Loki → EFK](3-모니터링/3.6.7-로그-스택-Loki-EFK-전환-계획.md) | 참고 (지난 기록) | 2025-12-22 |
| 3.6.8 | 　　[Fluent Bit - Loki 통합 계획서](3-모니터링/3.6.8-Fluent-Bit-Loki-통합-계획.md) | 참고 (지난 기록) | 2025-12-23 |

## 4 GCP 인프라 설계 (2025-12)

| 번호 | 문서 | 상태 | 마지막 수정 |
|------|------|------|-------------|
| 4.1 | 　[GCP Terraform 인프라 설계 문서](4-GCP-인프라-설계/4.1-GCP-Terraform-설계-문서-안내.md) | 참고 (지난 기록) | 2025-12-13 |
| 4.2 | 　[GCP Terraform 아키텍처 설계](4-GCP-인프라-설계/4.2-GCP-Terraform-아키텍처.md) | 참고 (지난 기록) | 2025-12-14 |
| 4.3 | 　[GCP IAM 전략 및 보안 설정](4-GCP-인프라-설계/4.3-GCP-IAM-전략.md) | 참고 (지난 기록) | 2025-12-13 |
| 4.4 | 　[GCP Terraform CI/CD 파이프라인 설계](4-GCP-인프라-설계/4.4-GCP-Terraform-CI-CD-파이프라인.md) | 참고 (지난 기록) | 2025-12-13 |
| 4.5 | 　[GKE Autopilot 비용 최적화 및 운영 전략](4-GCP-인프라-설계/4.5-GKE-Autopilot-전략.md) | 참고 (지난 기록) | 2025-12-13 |
| 4.6 | 　[GCP ↔ AWS 서비스 매핑 및 마이그레이션 전략](4-GCP-인프라-설계/4.6-GCP-AWS-서비스-대응.md) | 참고 (지난 기록) | 2025-12-13 |
| 4.7 | 　[GCP 마이그레이션 종합 계획서](4-GCP-인프라-설계/4.7-GCP-이전-종합-계획.md) | 참고 (지난 기록) | 2025-12-15 |
| 4.8 | 　[GCP 프로젝트 이관 가이드](4-GCP-인프라-설계/4.8-GCP-프로젝트-이관-가이드.md) | 현재 기준 | 2026-11-10 |

## 5 네트워크·인증서

| 번호 | 문서 | 상태 | 마지막 수정 |
|------|------|------|-------------|
| 5.1 | 　[GCP Istio Service Mesh 배포 가이드](5-네트워크-인증서/5.1-Istio-배포-가이드.md) | 참고 (지난 기록) | 2025-12-14 |
| 5.2 | 　[GCP Wildcard SSL 인증서 설정 가이드](5-네트워크-인증서/5.2-와일드카드-SSL-인증서-설정.md) | 참고 (지난 기록) | 2025-12-15 |
| 5.2.1 | 　　[Wildcard SSL 인증서 배포 요약](5-네트워크-인증서/5.2.1-와일드카드-SSL-배포-요약.md) | 참고 (지난 기록) | 2025-12-15 |
| 5.2.2 | 　　[cert-manager DNS Propagation Check 문제 해결](5-네트워크-인증서/5.2.2-cert-manager-DNS-전파-문제-해결.md) | 참고 (지난 기록) | 2025-12-16 |

## 6 데이터베이스·Secret

| 번호 | 문서 | 상태 | 마지막 수정 |
|------|------|------|-------------|
| 6.1 | 　[GCP 데이터베이스 전략: Cloud SQL vs 로컬 VM](6-데이터베이스-Secret/6.1-DB-전략-Cloud-SQL-vs-VM.md) | 참고 (지난 기록) | 2025-12-13 |
| 6.2 | 　[Cloud SQL + Secret Manager 통합 문서](6-데이터베이스-Secret/6.2-Cloud-SQL-Secret-Manager-통합-안내.md) | 참고 (지난 기록) | 2025-12-15 |
| 6.2.1 | 　　[Cloud SQL + Secret Manager 빠른 시작 가이드](6-데이터베이스-Secret/6.2.1-Cloud-SQL-Secret-Manager-빠른-시작.md) | 참고 (지난 기록) | 2025-12-15 |
| 6.2.2 | 　　[PostgreSQL Cloud SQL 마이그레이션 가이드](6-데이터베이스-Secret/6.2.2-PostgreSQL-Cloud-SQL-이전-가이드.md) | 참고 (지난 기록) | 2025-12-16 |
| 6.2.3 | 　　[Terraform과 Secret Manager DB Credentials 통합 가이드](6-데이터베이스-Secret/6.2.3-Terraform-Secret-Manager-DB-계정-통합.md) | 참고 (지난 기록) | 2025-12-15 |
| 6.3 | 　[Google Secret Manager 마이그레이션 가이드 (JSON 통합 방식)](6-데이터베이스-Secret/6.3-Secret-Manager-이전-가이드.md) | 참고 (지난 기록) | 2025-12-15 |
| 6.4 | 　[Kubernetes 리소스 최적화 및 Cloud SQL 마이그레이션 가이드](6-데이터베이스-Secret/6.4-리소스-최적화와-Cloud-SQL-이전-배포.md) | 참고 (지난 기록) | 2026-11-13 |

## 7 ArgoCD·GitOps

| 번호 | 문서 | 상태 | 마지막 수정 |
|------|------|------|-------------|
| 7.1 | 　[ArgoCD Admin Password 영구 수정](7-ArgoCD-GitOps/7.1-ArgoCD-관리자-비밀번호-수정.md) | 참고 (지난 기록) | 2025-12-15 |
| 7.2 | 　[ExternalSecret ArgoCD OutOfSync 문제 해결](7-ArgoCD-GitOps/7.2-ExternalSecret-OutOfSync-해결.md) | 참고 (지난 기록) | 2025-12-18 |
| 7.2.1 | 　　[ArgoCD ExternalSecret OutOfSync 해결 방안 연구](7-ArgoCD-GitOps/7.2.1-ExternalSecret-OutOfSync-조사.md) | 참고 (지난 기록) | 2025-12-18 |

## 8 클러스터 분석 (2025-12)

| 번호 | 문서 | 상태 | 마지막 수정 |
|------|------|------|-------------|
| 8.1 | 　[Kubernetes 클러스터 용량 점검 리포트](8-클러스터-분석/8.1-클러스터-용량-점검.md) | 참고 (지난 기록) | 2025-12-16 |
| 8.2 | 　[Kubernetes 인프라 종합 분석 보고서](8-클러스터-분석/8.2-인프라-종합-분석.md) | 참고 (지난 기록) | 2025-12-22 |
| 8.2.1 | 　　[Kubernetes 클러스터 상태 분석](8-클러스터-분석/8.2.1-클러스터-상태-분석.md) | 참고 (지난 기록) | 2025-12-22 |
| 8.2.2 | 　　[애플리케이션 상태 점검](8-클러스터-분석/8.2.2-애플리케이션-상태-점검.md) | 참고 (지난 기록) | 2025-12-22 |
| 8.2.3 | 　　[리소스 사용량 및 최적화 분석](8-클러스터-분석/8.2.3-리소스-사용량-최적화.md) | 참고 (지난 기록) | 2025-12-22 |
| 8.2.4 | 　　[Kubernetes 클러스터 Observability 엔터프라이즈급 개선 계획](8-클러스터-분석/8.2.4-Observability-개선-계획.md) | 참고 (지난 기록) | 2025-12-22 |
| 8.2.5 | 　　[엔터프라이즈급 모니터링 시스템 설계](8-클러스터-분석/8.2.5-엔터프라이즈-모니터링-설계.md) | 참고 (지난 기록) | 2025-12-22 |

## 9 중지된 서비스

| 번호 | 문서 | 상태 | 마지막 수정 |
|------|------|------|-------------|
| 9.1 | 　[오점너(ojeomneo) 서비스 중지](9-중지된-서비스/9.1-오점너-서비스-중지.md) | 현재 기준 | 2026-11-28 |
| 9.2 | 　[Ojeomneo OAuth 로그인 문제 분석 리포트](9-중지된-서비스/9.2-오점너-OAuth-로그인-문제-분석.md) | 참고 (지난 기록) | 2025-12-16 |

## 위치를 바꾸지 않는 문서

도구나 다른 설정이 경로를 직접 읽거나, 폴더 안내용이라 제자리에 둡니다.

| 문서 | 내용 |
|------|------|
| [.claude/CLAUDE.md](../.claude/CLAUDE.md) | 작업 지침과 운영 현황 (Claude Code가 자동으로 읽음) |
| [.claude/skills/ops-check/SKILL.md](../.claude/skills/ops-check/SKILL.md) | "점검해줘" 운영 점검 절차: GCP 비용·Google Ads·AdMob·Grafana↔kubectl·관리자 화면 (Claude Code가 스킬로 읽음, 결과는 로컬 `claudedocs/planning/점검/`) |
| [README.md](../README.md) | 저장소 소개 |
| [.github/workflows/README.md](../.github/workflows/README.md) | GitHub Actions(Terraform) 설명 |
| [gcp/terraform/README.md](../gcp/terraform/README.md) | Terraform 사용법 (Terraform 폴더는 고치면 운영 적용이 실행되어 옮기지 않음) |
| [gcp/terraform/TERRAFORM_RESOURCES.md](../gcp/terraform/TERRAFORM_RESOURCES.md) | Terraform 리소스 현황 (변경 시 갱신 규칙이 이 경로를 가리킴) |
| [gcp/terraform/modules/argocd/SECRET_MANAGER_SETUP.md](../gcp/terraform/modules/argocd/SECRET_MANAGER_SETUP.md) | ArgoCD Secret Manager 설정 |
| [gcp/terraform/modules/cloud-sql/CLOUD_SQL_PROXY_GUIDE.md](../gcp/terraform/modules/cloud-sql/CLOUD_SQL_PROXY_GUIDE.md) | Cloud SQL Proxy 사용법 |
| [charts/helm/prod/kube-prometheus-stack/dashboards/README.md](../charts/helm/prod/kube-prometheus-stack/dashboards/README.md) | 직접 만든 Grafana 대시보드 목록 |
| [charts/helm/prod/argo-cd/DEPLOYMENT_GUIDE.md](../charts/helm/prod/argo-cd/DEPLOYMENT_GUIDE.md) | ArgoCD 배포 (Dex OIDC) |
| [charts/helm/prod/gke-backendconfig/README.md](../charts/helm/prod/gke-backendconfig/README.md) | GKE BackendConfig 차트 |
| [charts/helm/prod/istio-gateway-config/README.md](../charts/helm/prod/istio-gateway-config/README.md) | Istio Gateway 설정 차트 |
| [charts/helm/prod/woohalabs-app-ads/README.md](../charts/helm/prod/woohalabs-app-ads/README.md) | app-ads.txt 차트 |
| [charts/helm/prod/ojeomneo/STOPPED.md](../charts/helm/prod/ojeomneo/STOPPED.md) | 오점너 차트 중지 표시 |
| [kubernetes/jobs/README.md](../kubernetes/jobs/README.md) | Kubernetes Job 모음 |
| [kubernetes/jobs/cloud-sql-restore/README.md](../kubernetes/jobs/cloud-sql-restore/README.md) | Cloud SQL 복원 Job |
| [tools/gcp-migrator/README.md](../tools/gcp-migrator/README.md) | GCP 이관 도구 |

## 참고

- 로컬 전용: `claudedocs/planning/2026-11-app-ops-plan.md`(세 앱 운영 계획, 광고 예산 금액이 있어 커밋하지 않음)
- 외부 차트에 들어 있는 README·CHANGELOG(argo-cd, cert-manager, kube-prometheus-stack, istio, prometheus-*, Bitnami redis·postgresql 등)는 업스트림 원본이라 손대지 않음
- Terraform 코드(`gcp/terraform/**`)의 주석에 있는 옛 문서 경로는 그대로 둠 (아래 대응표로 찾기)

## 옛 경로 → 새 경로 (2026-11-29 정리)

오래된 기록·주석에 옛 이름이 남아 있으면 이 표로 찾습니다.

| 옛 경로 | 새 번호 |
|---------|---------|
| `claudedocs/00-원칙.md` | 1.1 |
| `claudedocs/app-release-runbook.md` | 2.1 |
| `claudedocs/app-update-card.md` | 2.2 |
| `claudedocs/monitoring-grafana-prometheus-design.md` | 3.1 |
| `claudedocs/cloudsql-monitoring.md` | 3.2 |
| `claudedocs/app-metrics-monitoring.md` | 3.3 |
| `claudedocs/monitoring-audit-2026-11-28.md` | 3.4 |
| `claudedocs/otel-signoz-cleanup.md` | 3.5 |
| `claudedocs/monitoring-stack-setup-summary.md` | 3.6.1 |
| `claudedocs/observability-improvements-summary.md` | 3.6.2 |
| `docs/prometheus-metrics-implementation.md` | 3.6.3 |
| `REVIEWMAPS_MONITORING_GUIDE.md` | 3.6.4 |
| `claudedocs/reviewmaps-metrics-requirements.md` | 3.6.5 |
| `monitoring-guide.md` | 3.6.6 |
| `docs/observability/loki-to-efk-migration-plan.md` | 3.6.7 |
| `docs/observability/fluent-bit-loki-integration-plan.md` | 3.6.8 |
| `docs/README.md` | 4.1 |
| `docs/gcp-terraform-architecture.md` | 4.2 |
| `docs/gcp-iam-strategy.md` | 4.3 |
| `docs/gcp-cicd-pipeline.md` | 4.4 |
| `docs/gcp-gke-autopilot-strategy.md` | 4.5 |
| `docs/gcp-aws-service-mapping.md` | 4.6 |
| `docs/workload/gcp-migration-master-plan.md` | 4.7 |
| `claudedocs/migration-to-new-gcp.md` | 4.8 |
| `docs/gcp-istio-deployment.md` | 5.1 |
| `docs/gcp-ssl-wildcard-certificate.md` | 5.2 |
| `docs/wildcard-ssl-deployment-summary.md` | 5.2.1 |
| `docs/cert-manager-dns-propagation-fix.md` | 5.2.2 |
| `docs/gcp-database-strategy.md` | 6.1 |
| `docs/database/README.md` | 6.2 |
| `docs/database/QUICKSTART.md` | 6.2.1 |
| `docs/database/postgresql-migration-guide.md` | 6.2.2 |
| `docs/database/terraform-secretmanager-integration.md` | 6.2.3 |
| `docs/security/secret-manager-migration-guide.md` | 6.3 |
| `DEPLOYMENT_GUIDE.md` | 6.4 |
| `claudedocs/argocd-admin-password-fix.md` | 7.1 |
| `claudedocs/externalsecret-argocd-outofsync-fix.md` | 7.2 |
| `claudedocs/research_argocd_externalsecret_outofsync_20251218.md` | 7.2.1 |
| `claudedocs/k8s-cluster-capacity-report.md` | 8.1 |
| `docs/analysis/README.md` | 8.2 |
| `docs/analysis/01-k8s-cluster-status.md` | 8.2.1 |
| `docs/analysis/02-application-health.md` | 8.2.2 |
| `docs/analysis/03-resource-optimization.md` | 8.2.3 |
| `docs/analysis/04-observability-improvement.md` | 8.2.4 |
| `docs/analysis/05-enterprise-monitoring.md` | 8.2.5 |
| `claudedocs/ojeomneo-shutdown.md` | 9.1 |
| `claudedocs/ojeomneo-oauth-analysis-report.md` | 9.2 |
| `guide.md` | 삭제 (빈 파일) |
