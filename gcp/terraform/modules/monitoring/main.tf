# Monitoring Module
# Cloud Monitoring 지표(Cloud SQL CPU·메모리·디스크 등)를 클러스터 안 Prometheus로 가져오기 위한
# 읽기 전용 GCP 서비스 계정 + Workload Identity 바인딩.
# - 사용처: monitoring 네임스페이스의 prometheus-stackdriver-exporter (ArgoCD가 Helm으로 배포)
# - KSA 자체는 Helm 차트가 만들고, 이 모듈은 GSA·권한·바인딩만 관리한다.
# - 문서: claudedocs/cloudsql-monitoring.md

terraform {
  required_version = ">= 1.5.0"

  required_providers {
    google = {
      source  = "hashicorp/google"
      version = "~> 7.13.0"
    }
  }
}

# Cloud Monitoring 읽기 전용 GCP 서비스 계정
resource "google_service_account" "monitoring_reader" {
  account_id   = "monitoring-reader-${var.environment}"
  display_name = "Cloud Monitoring Reader for ${var.environment}"
  project      = var.project_id
  description  = "prometheus-stackdriver-exporter가 Cloud Monitoring 지표(Cloud SQL 등)를 읽기 위한 계정 (읽기 전용)"
}

# Cloud Monitoring 지표 읽기 권한 (쓰기·설정 변경 권한 없음)
resource "google_project_iam_member" "monitoring_reader_viewer" {
  project = var.project_id
  role    = "roles/monitoring.viewer"
  member  = "serviceAccount:${google_service_account.monitoring_reader.email}"
}

# Workload Identity: KSA monitoring/prometheus-stackdriver-exporter → GSA
resource "google_service_account_iam_member" "monitoring_reader_workload_identity" {
  service_account_id = google_service_account.monitoring_reader.name
  role               = "roles/iam.workloadIdentityUser"
  member             = "serviceAccount:${var.project_id}.svc.id.goog[${var.namespace}/${var.kubernetes_service_account}]"
}

# 앱 지표 읽기 전용 GCP 서비스 계정 (app-metrics-exporter)
# - GA4 Data API(사용자·설치·비정상 종료·광고 수입·광고비)와 Firebase Remote Config 값을 읽어 Prometheus로 노출한다.
# - 이 프로젝트에는 아무 권한도 주지 않는다. 실제 권한은 프로젝트 밖에서 부여한다 (Terraform 서비스 계정이 접근할 수 없는 곳):
#   - GA4 속성 513036605(리뷰맵), 565832639(돌려받엔): 속성 액세스 관리에서 뷰어
#   - reviewmap-c03f1, like-zzix, yen-back: roles/firebaseremoteconfig.viewer
# - 문서: claudedocs/app-metrics-monitoring.md
resource "google_service_account" "app_metrics_reader" {
  account_id   = "app-metrics-reader-${var.environment}"
  display_name = "App Metrics Reader for ${var.environment}"
  project      = var.project_id
  description  = "app-metrics-exporter가 GA4와 Firebase Remote Config를 읽기 위한 계정 (읽기 전용)"
}

# Workload Identity: KSA monitoring/app-metrics-exporter → GSA
resource "google_service_account_iam_member" "app_metrics_reader_workload_identity" {
  service_account_id = google_service_account.app_metrics_reader.name
  role               = "roles/iam.workloadIdentityUser"
  member             = "serviceAccount:${var.project_id}.svc.id.goog[${var.namespace}/${var.app_metrics_kubernetes_service_account}]"
}

# GCP 무료 크레딧 잔액 감시 (2026-12-14)
# - 결제 계정의 예산 "gcp-free-credit"이 이 토픽으로 사용 금액을 보내고(하루 여러 번),
#   app-metrics-exporter가 구독에서 받아 gcp_credit_* 지표로 만든다.
# - 예산 자체는 결제 계정 리소스라 Terraform 서비스 계정(결제 권한 없음)이 아니라 gcloud로 만든다.
# - 문서: claudedocs/3-모니터링/3.7-GCP-크레딧-소진-모니터링.md
resource "google_project_service" "credit_apis" {
  for_each = toset(["pubsub.googleapis.com", "billingbudgets.googleapis.com"])

  project            = var.project_id
  service            = each.value
  disable_on_destroy = false
}

resource "google_pubsub_topic" "credit_budget" {
  name    = "gcp-credit-budget"
  project = var.project_id

  message_retention_duration = "86400s"

  depends_on = [google_project_service.credit_apis]
}

# 결제 예산 알림 발신 계정이 토픽에 쓸 수 있게 한다
resource "google_pubsub_topic_iam_member" "credit_budget_publisher" {
  project = var.project_id
  topic   = google_pubsub_topic.credit_budget.name
  role    = "roles/pubsub.publisher"
  member  = "serviceAccount:billing-budget-alert@system.gserviceaccount.com"
}

resource "google_pubsub_subscription" "credit_budget_exporter" {
  name    = "gcp-credit-budget-exporter"
  project = var.project_id
  topic   = google_pubsub_topic.credit_budget.id

  # 수집기가 10분마다 가져간다. 오래 멈춰 있어도 하루치만 남기면 된다 (가장 최근 값만 씀)
  ack_deadline_seconds       = 60
  message_retention_duration = "86400s"
  expiration_policy {
    ttl = ""
  }
}

# app-metrics-exporter GSA: 이 구독만 읽기·확인 가능
resource "google_pubsub_subscription_iam_member" "credit_budget_exporter_subscriber" {
  project      = var.project_id
  subscription = google_pubsub_subscription.credit_budget_exporter.name
  role         = "roles/pubsub.subscriber"
  member       = "serviceAccount:${google_service_account.app_metrics_reader.email}"
}
