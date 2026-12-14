output "monitoring_reader_email" {
  description = "Cloud Monitoring 읽기 전용 GSA 이메일 (stackdriver-exporter KSA 어노테이션 iam.gke.io/gcp-service-account 값)"
  value       = google_service_account.monitoring_reader.email
}

output "app_metrics_reader_email" {
  description = "앱 지표(GA4·Remote Config) 읽기 전용 GSA 이메일 (app-metrics-exporter KSA 어노테이션 값)"
  value       = google_service_account.app_metrics_reader.email
}

output "credit_budget_topic" {
  description = "결제 예산 gcp-free-credit 이 알림을 보낼 Pub/Sub 토픽 (gcloud billing budgets create --notifications-rule-pubsub-topic 값)"
  value       = google_pubsub_topic.credit_budget.id
}
