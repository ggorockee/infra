provider "google" {
  project = var.project_id
  region  = var.region
}

provider "google-beta" {
  project = var.project_id
  region  = var.region
}

data "google_client_config" "default" {}

provider "kubernetes" {
  host                   = "https://${module.gke.cluster_endpoint}"
  token                  = data.google_client_config.default.access_token
  cluster_ca_certificate = base64decode(module.gke.cluster_ca_certificate)
}

provider "helm" {
  kubernetes {
    host                   = "https://${module.gke.cluster_endpoint}"
    token                  = data.google_client_config.default.access_token
    cluster_ca_certificate = base64decode(module.gke.cluster_ca_certificate)
  }
}

module "networking" {
  source = "../../modules/networking"

  project_id  = var.project_id
  region      = var.region
  environment = var.environment
}

module "gke" {
  source = "../../modules/gke"

  project_id  = var.project_id
  region      = var.region
  zone        = var.zone
  environment = var.environment

  network_id = module.networking.network_id
  subnet_id  = module.networking.private_subnet_id

  # Spot instance configuration
  # e2-medium pool: Fixed 2 nodes (2 vCPU, 4GB RAM)
  # e2-standard-2 pool: 2-3 nodes (2 vCPU, 8GB RAM)
  # 최적화: 리소스 사용률 분석 결과 3개 노드로 충분 (CPU 30%, Memory 51% 평균 사용률)
  node_count     = 2
  min_node_count = 2
  max_node_count = 3
}

# Phase 1: Networking and GKE only
# Other modules will be enabled in future phases
# GKE API has been enabled in GCP project

# Phase 2: Cloud SQL 활성화
module "cloud_sql" {
  source = "../../modules/cloud-sql"

  project_id     = var.project_id
  region         = var.region
  environment    = var.environment
  vpc_network_id = module.networking.network_id

  # Cloud SQL 설정
  instance_tier       = "db-g1-small"
  disk_size_gb        = 20
  deletion_protection = true

  depends_on = [module.gke]
}

# module "dns" {
#   source = "../../modules/dns"
#
#   project_id  = var.project_id
#   region      = var.region
#   environment = var.environment
# }

# Phase 3: Cloud Armor Security Policy
# 2026-12-07 비활성화: 정책이 어떤 백엔드 서비스에도 연결되지 않은 채 요금만 발생(약 14,000원/월).
# Istio ingress는 L4(targetPool) 로드밸런서라 Cloud Armor를 붙일 수 없음. 다시 쓰려면 L7 LB 도입 후 주석 해제.
# module "cloud_armor" {
#   source = "../../modules/cloud-armor"
#
#   project_id  = var.project_id
#   region      = var.region
#   environment = var.environment
# }

# module "ssl_certificate" {
#   source = "../../modules/ssl-certificate"
#
#   project_id  = var.project_id
#   region      = var.region
#   environment = var.environment
# }

# module "load_balancer" {
#   source = "../../modules/load-balancer"
#
#   project_id  = var.project_id
#   region      = var.region
#   environment = var.environment
# }

# Phase 2: External Secrets Operator deployment
# 2차 부트스트랩: GKE 생성 완료 후 재활성화 (ESO CRD는 Helm 소유권 라벨과 함께 사전 설치됨)
# 2026-12-17 sunlit-context-518011-d5 이관 1차: kubernetes_manifest는 GKE가 있어야 plan이 되므로 잠시 끔.
# GKE 생성 뒤 2차 PR에서 다시 켠다.
# module "external_secrets" {
#   source = "../../modules/external-secrets"
#
#   project_id       = var.project_id
#   region           = var.region
#   environment      = var.environment
#   cluster_name     = module.gke.cluster_name
#   cluster_location = module.gke.cluster_location
#
#   depends_on = [module.gke]
# }

# Cloud Monitoring 읽기 전용 계정 (Cloud SQL CPU·메모리·디스크 → Prometheus)
# 사용처: monitoring/prometheus-stackdriver-exporter (Workload Identity)
# 문서: claudedocs/cloudsql-monitoring.md
module "monitoring" {
  source = "../../modules/monitoring"

  project_id  = var.project_id
  environment = var.environment

  depends_on = [module.gke]
}

# Phase 3: ArgoCD deployment
# NOTE: ArgoCD is now managed by Helm/ArgoCD itself, not by Terraform
# The resources have been removed from Terraform state but remain in the cluster
# See: .github/workflows/terraform-state-remove-argocd.yml
#
# module "argocd" {
#   source = "../../modules/argocd"
#
#   project_id       = var.project_id
#   region           = var.region
#   environment      = var.environment
#   cluster_name     = module.gke.cluster_name
#   cluster_location = module.gke.cluster_location
#
#   # ArgoCD domain (for OAuth redirect URIs and Istio VirtualService)
#   argocd_domain = "argocd.ggorockee.com"
#
#   depends_on = [module.external_secrets]
# }

# Phase 4: cert-manager deployment
# Note: cert-manager is already deployed manually via Helm/ArgoCD
# Commenting out to avoid conflicts with existing resources
# module "cert_manager" {
#   source = "../../modules/cert-manager"
#
#   project_id       = var.project_id
#   region           = var.region
#   environment      = var.environment
#   cluster_name     = module.gke.cluster_name
#   cluster_location = module.gke.cluster_location
#
#   depends_on = [module.argocd]
# }

# module "iam" {
#   source = "../../modules/iam"
#
#   project_id  = var.project_id
#   region      = var.region
#   environment = var.environment
# }

