package main

import (
	"fmt"
	"strings"
)

// Config 는 GCP 프로젝트 이관에 필요한 모든 입력값을 담는다.
// 기본값은 claudedocs/4-GCP-인프라-설계/4.8-GCP-프로젝트-이관-가이드.md 의 직전 이관(yango-501407) 기준이다.
type Config struct {
	OldProjectID      string   `json:"oldProjectID"`
	NewProjectID      string   `json:"newProjectID"`
	OldOwnerEmail     string   `json:"oldOwnerEmail"`
	NewOwnerEmail     string   `json:"newOwnerEmail"`
	BillingAccount    string   `json:"billingAccount"`
	Region            string   `json:"region"`
	TFStateBucket     string   `json:"tfStateBucket"`
	CloudSQLInstance  string   `json:"cloudSQLInstance"`
	Databases         []string `json:"databases"`
	Secrets           []string `json:"secrets"`
	Domains           []string `json:"domains"`
	DNSZones          []string `json:"dnsZones"`
	GatewayIP         string   `json:"gatewayIP"`
	GithubRepo        string   `json:"githubRepo"`
	FinalBackupBucket string   `json:"finalBackupBucket"`
}

// DefaultConfig 는 직전 이관 결과를 "구 프로젝트" 쪽 기본값으로 채워 돌려준다.
func DefaultConfig() Config {
	return Config{
		OldProjectID:     "yango-501407",
		NewProjectID:     "",
		OldOwnerEmail:    "woohalabs10@gmail.com",
		NewOwnerEmail:    "",
		BillingAccount:   "",
		Region:           "asia-northeast3",
		TFStateBucket:    "",
		CloudSQLInstance: "prod-woohalabs-cloudsql",
		Databases:        []string{"ojeomneo", "reviewmaps", "hotsao"},
		Secrets: []string{
			"prod-argocd-dex-credentials",
			"prod-ojeomneo-db-credentials",
			"prod-ojeomneo-api-credentials",
			"prod-ojeomneo-redis-credentials",
			"prod-ojeomneo-admin-credentials",
			"prod-reviewmaps-db-credentials",
			"prod-reviewmaps-api-credentials",
			"prod-reviewmaps-naver-api-credentials",
			"hotsao-app-secrets",
			"prod-hotsao-credentials",
			"cert-manager-dns01-key",
			"prod-sybot-credentials",
			"prod-yangobot-credentials",
		},
		Domains:           []string{"ggorockee.com", "hotsao.com", "review-maps.com", "woohalabs.com"},
		DNSZones:          []string{"ggorockee-com", "ggorockee-org", "hotsao-com", "review-maps-com", "woohalabs-com"},
		GatewayIP:         "",
		GithubRepo:        "",
		FinalBackupBucket: "",
	}
}

// withDerived 는 비어 있는 파생 필드를 신규 프로젝트 ID 기준으로 자동 계산한다.
func (c Config) withDerived() Config {
	n := c.NewProjectID
	if n == "" {
		n = "<NEW_PROJECT>"
	}
	if c.TFStateBucket == "" {
		c.TFStateBucket = n + "-tfstate"
	}
	if c.FinalBackupBucket == "" {
		old := c.OldProjectID
		old = strings.ReplaceAll(old, "-", "")
		c.FinalBackupBucket = n + "-final-backup-" + old
	}
	return c
}

// Command 는 UI 의 명령 카드 하나를 표현한다.
type Command struct {
	Label  string `json:"label"`
	Code   string `json:"code"`
	Danger bool   `json:"danger"` // 되돌리기 어려운 명령 (삭제/apply 등)
}

// Step 은 Phase 안의 개별 체크리스트 항목.
type Step struct {
	ID       string    `json:"id"`
	Title    string    `json:"title"`
	Note     string    `json:"note"`
	Manual   bool      `json:"manual"` // 콘솔/수동 작업 (명령 없음)
	Commands []Command `json:"commands"`
}

// Phase 는 이관 단계(0~6).
type Phase struct {
	ID      string `json:"id"`
	Title   string `json:"title"`
	Summary string `json:"summary"`
	Steps   []Step `json:"steps"`
}

// enabledAPIs 는 Phase 0 에서 활성화할 API 목록.
var enabledAPIs = []string{
	"compute.googleapis.com",
	"container.googleapis.com",
	"sqladmin.googleapis.com",
	"servicenetworking.googleapis.com",
	"secretmanager.googleapis.com",
	"iam.googleapis.com",
	"cloudresourcemanager.googleapis.com",
	"iamcredentials.googleapis.com",
	"storage.googleapis.com",
	"dns.googleapis.com",
	"logging.googleapis.com",
	"monitoring.googleapis.com",
}

// Phases 는 현재 설정값으로 치환된 전체 이관 단계를 생성한다.
func (c Config) Phases() []Phase {
	c = c.withDerived()
	old, nw := c.OldProjectID, c.NewProjectID
	if nw == "" {
		nw = "<NEW_PROJECT>"
	}
	tfSA := fmt.Sprintf("terraform@%s.iam.gserviceaccount.com", nw)

	return []Phase{
		c.phase0(old, nw, tfSA),
		c.phase1(old, nw),
		c.phase2(old, nw),
		c.phase3(old, nw),
		c.phase4(nw),
		c.phase5(nw),
		c.phase6(old, nw),
	}
}

func (c Config) phase0(old, nw, tfSA string) Phase {
	apiList := strings.Join(enabledAPIs, " \\\n  ")
	return Phase{
		ID:      "phase0",
		Title:   "Phase 0 · 새 프로젝트 사전 준비",
		Summary: "결제 연결, API 활성화, Terraform 서비스 계정, TF state 버킷을 준비합니다.",
		Steps: []Step{
			{
				ID:    "p0-create",
				Title: "새 프로젝트 생성 (이미 있으면 생략)",
				Note:  "새 계정(" + def(c.NewOwnerEmail, "<NEW_OWNER>") + ")으로 로그인된 상태에서 실행",
				Commands: []Command{
					{Label: "프로젝트 생성", Code: fmt.Sprintf("gcloud projects create %s --name=%s", nw, nw)},
				},
			},
			{
				ID:    "p0-billing",
				Title: "결제 계정 연결",
				Commands: []Command{
					{Label: "결제 연결", Code: fmt.Sprintf("gcloud billing projects link %s \\\n  --billing-account=%s", nw, def(c.BillingAccount, "<BILLING_ACCOUNT>"))},
				},
			},
			{
				ID:    "p0-apis",
				Title: "필수 API 활성화 (12개)",
				Commands: []Command{
					{Label: "API 일괄 활성화", Code: fmt.Sprintf("gcloud services enable \\\n  %s \\\n  --project=%s", apiList, nw)},
				},
			},
			{
				ID:    "p0-sa",
				Title: "Terraform 서비스 계정 생성 + Owner 권한",
				Commands: []Command{
					{Label: "SA 생성", Code: fmt.Sprintf("gcloud iam service-accounts create terraform \\\n  --display-name=\"Terraform\" --project=%s", nw)},
					{Label: "Owner 바인딩", Code: fmt.Sprintf("gcloud projects add-iam-policy-binding %s \\\n  --member=\"serviceAccount:%s\" \\\n  --role=\"roles/owner\"", nw, tfSA)},
				},
			},
			{
				ID:    "p0-orgpolicy",
				Title: "⚠️ SA 키 생성 차단 org 정책 해제 (신규 조직 보안 기본값)",
				Note: "신규 GCP 조직은 `iam.disableServiceAccountKeyCreation` 가 기본 강제되어 SA 키 생성이 막힘 (FAILED_PRECONDITION).\n" +
					"org 관리자(organizationAdmin)면 아래로 해제 가능. ⏳ 정책 반영까지 최대 ~7분 전파 지연이 있어, 다음 '키 발급'이 실패하면 2~3분 뒤 다시 실행하면 됨.\n" +
					"조직이 없거나(개인 프로젝트) 이미 해제돼 있으면 이 단계는 건너뛰어도 됨.",
				Commands: []Command{
					{Label: "① orgpolicy.policyAdmin 자가 부여 (org 자동 탐색)", Code: fmt.Sprintf("ORG=$(gcloud projects describe %s --format='value(parent.id)')\ngcloud organizations add-iam-policy-binding \"$ORG\" \\\n  --member=\"user:%s\" \\\n  --role=\"roles/orgpolicy.policyAdmin\" --condition=None", nw, def(c.NewOwnerEmail, "<NEW_OWNER>"))},
					{Label: "② 프로젝트 레벨 정책 강제 해제", Code: fmt.Sprintf("gcloud resource-manager org-policies disable-enforce \\\n  iam.disableServiceAccountKeyCreation --project=%s", nw)},
					{Label: "③ 실효 정책 확인 (booleanPolicy: {} 면 해제됨)", Code: fmt.Sprintf("gcloud resource-manager org-policies describe \\\n  iam.disableServiceAccountKeyCreation --project=%s --effective", nw)},
				},
			},
			{
				ID:    "p0-key",
				Title: "SA 키 발급 (GitHub Secret용)",
				Note:  "org 정책 해제 직후엔 전파 지연으로 FAILED_PRECONDITION 이 날 수 있음 — 실패 시 2~3분 뒤 재실행. 키는 서버 실행 디렉토리에 생성되며 .gitignore 처리됨.",
				Commands: []Command{
					{Label: "SA 키 발급", Code: fmt.Sprintf("gcloud iam service-accounts keys create terraform-key.json \\\n  --iam-account=%s", tfSA)},
				},
			},
			{
				ID:    "p0-bucket",
				Title: "Terraform state용 GCS 버킷 생성 + 버전관리",
				Commands: []Command{
					{Label: "버킷 생성", Code: fmt.Sprintf("gcloud storage buckets create gs://%s \\\n  --project=%s --location=%s", c.TFStateBucket, nw, c.Region)},
					{Label: "버전관리 활성화", Code: fmt.Sprintf("gcloud storage buckets update gs://%s --versioning", c.TFStateBucket)},
				},
			},
		},
	}
}

func (c Config) phase1(old, nw string) Phase {
	return Phase{
		ID:      "phase1",
		Title:   "Phase 1 · Terraform 인프라 배포",
		Summary: "⚠️ apply는 로컬 버튼이 아니라 'main 브랜치 머지' 시 GitHub Actions가 자동 실행합니다. 순서: 코드 교체 → GitHub Secrets 갱신 → external_secrets 끄기 → PR 생성(자동 plan) → main 머지(자동 apply, 실제 GKE 생성) → GKE 접근 확인.",
		Steps: []Step{
			{
				ID:     "p1-code",
				Title:  "코드 내 프로젝트 참조 교체 (5개 파일)",
				Manual: true,
				Note: "다음 파일의 '" + old + "' → '" + nw + "' 교체 (코드 직접 편집 — 버튼 실행 아님):\n" +
					"• gcp/terraform/environments/prod/variables.tf (project_id default)\n" +
					"• gcp/terraform/environments/prod/backend.tf (bucket = " + c.TFStateBucket + ")\n" +
					"• charts/helm/prod/cert-manager/values.yaml (gcpProjectId)\n" +
					"• charts/helm/prod/argo-cd/values.yaml (iam.gke.io/gcp-service-account → argocd-prod@" + nw + ")\n" +
					"• charts/helm/prod/kube-prometheus-stack/values-override.yaml (gcpProjectID + external-secrets SA)\n" +
					"교체 후 남은 참조 확인(선택): grep -rn \"" + old + "\" --include='*.tf' --include='*.yaml' . (결과 없으면 완료)",
			},
			{
				ID:     "p1-secrets",
				Title:  "GitHub Repository Secrets 갱신",
				Manual: true,
				Note:   "GitHub → Settings → Secrets and variables → Actions",
				Commands: []Command{
					{Label: "GCP_PROJECT_ID 갱신 (gh CLI)", Code: fmt.Sprintf("gh secret set GCP_PROJECT_ID --body %q --repo %s", nw, def(c.GithubRepo, "<OWNER/REPO>"))},
					{Label: "GCP_SA_KEY 갱신 (gh CLI)", Code: fmt.Sprintf("gh secret set GCP_SA_KEY < terraform-key.json --repo %s", def(c.GithubRepo, "<OWNER/REPO>"))},
				},
			},
			{
				ID:     "p1-bootstrap",
				Title:  "⚠️ external_secrets 끄기 (1차 부트스트랩, 코드 편집)",
				Manual: true,
				Note: "왜: 최초 apply는 GKE와 external_secrets를 동시에 못 만듦 (external_secrets가 살아있는 클러스터를 필요로 함).\n" +
					"방법: gcp/terraform/environments/prod/main.tf 의 `module \"external_secrets\" { ... }` 블록 전체를 주석 처리.\n" +
					"→ 이 상태로 1차 apply하면 GKE만 먼저 생성됨. GKE 생성 후 아래 'PR 생성'과 머지를 한 번 더 반복하며 주석을 풀어 2차 apply (external_secrets 생성).\n" +
					"(참고: 이전 이관 PR #1096 → #1097 이 각각 1차/2차였음)",
			},
			{
				ID:    "p1-pr",
				Title: "코드를 GitHub에 올리고 PR 생성 (여기서 apply가 시작됨)",
				Note: "이 단계가 실제 배포의 시작점. PR을 만들면 GitHub Actions가 자동으로 terraform plan을 돌림(안전, 리소스 안 만듦).\n" +
					"⚠️ PR을 main에 '머지'하는 순간 terraform apply가 자동 실행되어 실제 GKE/Cloud SQL이 생성됨(과금 시작). plan 결과를 확인한 뒤 머지할 것.",
				Commands: []Command{
					{Label: "① 현재 브랜치 push", Code: "git push -u origin HEAD"},
					{Label: "② PR 생성 (plan 자동 실행)", Code: fmt.Sprintf("gh pr create --repo %s --base main --fill", def(c.GithubRepo, "<OWNER/REPO>"))},
					{Label: "③ plan 상태 확인", Code: fmt.Sprintf("gh pr checks --repo %s", def(c.GithubRepo, "<OWNER/REPO>"))},
					{Label: "④ (확인 후) 머지 → apply 자동 실행 🚨", Code: fmt.Sprintf("gh pr merge --repo %s --squash", def(c.GithubRepo, "<OWNER/REPO>")), Danger: true},
				},
			},
			{
				ID:    "p1-apply",
				Title: "apply 완료 후 GKE 접근 확인",
				Note:  "아래 명령은 위 머지로 apply가 끝나 GKE가 생성된 '뒤에만' 동작함. apply 전에는 클러스터가 없어 실패가 정상.",
				Commands: []Command{
					{Label: "GKE 자격증명 가져오기 (location 자동 탐색)", Code: fmt.Sprintf("gcloud container clusters get-credentials woohalabs-prod-gke \\\n  --location=$(gcloud container clusters list --project=%s --format='value(location)' --limit=1) \\\n  --project=%s", nw, nw)},
					{Label: "노드 확인", Code: "kubectl get nodes"},
				},
			},
		},
	}
}

func (c Config) phase2(old, nw string) Phase {
	steps := []Step{
		{
			ID:    "p2-list",
			Title: "기존 프로젝트 시크릿 목록 확인",
			Commands: []Command{
				{Label: "목록 조회", Code: fmt.Sprintf("gcloud secrets list --project=%s", old)},
			},
		},
	}
	readAcct := def(c.OldOwnerEmail, "<OLD_OWNER>")
	writeAcct := def(c.NewOwnerEmail, "<NEW_OWNER>")

	// 시크릿별 복제 스크립트 — 구/신 프로젝트 소유 계정이 다를 수 있으므로
	// 읽기(구 소유 계정) / 쓰기(신 소유 계정)를 --account 로 분리한다.
	var b strings.Builder
	b.WriteString("# 구 프로젝트 → 신 프로젝트 시크릿 일괄 복제 (읽기/쓰기 계정 분리)\n")
	b.WriteString(fmt.Sprintf("gcloud secrets list --project=%s --account=%s --format='value(name)' \\\n", old, readAcct))
	b.WriteString("  | while IFS= read -r S; do\n")
	b.WriteString("  [ -z \"$S\" ] && continue\n")
	b.WriteString(fmt.Sprintf("  gcloud secrets create \"$S\" --project=%s --account=%s 2>/dev/null\n", nw, writeAcct))
	b.WriteString(fmt.Sprintf("  gcloud secrets versions access latest --secret=\"$S\" --project=%s --account=%s \\\n", old, readAcct))
	b.WriteString(fmt.Sprintf("    | gcloud secrets versions add \"$S\" --data-file=- --project=%s --account=%s\n", nw, writeAcct))
	b.WriteString("  echo \"copied: $S\"\n")
	b.WriteString("done")

	steps = append(steps, Step{
		ID:    "p2-copy",
		Title: "시크릿 일괄 복제 (구 목록 전체, 읽기/쓰기 계정 분리)",
		Note: "⚠️ 구/신 프로젝트 소유 계정이 다르면 단일 계정으론 복제 불가 — 읽기는 구 소유 계정, 쓰기는 신 소유 계정으로 --account 분리함 (이 스크립트가 처리).\n" +
			"민감정보가 로컬 파이프를 통과하므로 작업 후 셸 히스토리 주의.",
		Commands: []Command{
			{Label: "일괄 복제 스크립트", Code: b.String()},
		},
	})
	return Phase{
		ID:      "phase2",
		Title:   "Phase 2 · Secret Manager 이관",
		Summary: "⚠️ 순서 주의: Cloud SQL 모듈이 DB 시크릿(prod-*-db-credentials)을 읽으므로, 이 Phase를 Phase 1의 Cloud SQL apply보다 '먼저' 실행해야 함(안 그러면 apply가 Secret 404로 실패). 구 프로젝트의 시크릿을 신 프로젝트로 복제합니다.",
		Steps:   steps,
	}
}

func (c Config) phase3(old, nw string) Phase {
	steps := []Step{
		{
			ID:     "p3-precreate",
			Title:  "Terraform 미관리 DB/유저 사전 생성 (예: hotsao)",
			Note:   "Terraform 이 관리하지 않는 수동 생성 DB 는 import 전에 먼저 만들어야 함.",
			Manual: false,
			Commands: []Command{
				{Label: "DB 생성", Code: fmt.Sprintf("gcloud sql databases create hotsao \\\n  --instance=%s --project=%s", c.CloudSQLInstance, nw)},
				{Label: "유저 생성", Code: fmt.Sprintf("gcloud sql users create hotsao \\\n  --instance=%s --project=%s", c.CloudSQLInstance, nw)},
			},
		},
	}
	for _, db := range c.Databases {
		bucket := c.TFStateBucket // export 임시 버킷으로 state 버킷 재사용 가능
		steps = append(steps, Step{
			ID:    "p3-db-" + db,
			Title: fmt.Sprintf("DB 이관: %s (서버사이드 export → import)", db),
			Note:  "네트워크 접근 불필요한 서버사이드 export/import 사용. import 중 서비스 다운타임 발생.",
			Commands: []Command{
				{Label: "① export (구)", Code: fmt.Sprintf("gcloud sql export sql %s \\\n  gs://%s/%s.sql --database=%s --project=%s", c.CloudSQLInstance, bucket, db, db, old)},
				{Label: "② 신 SQL SA 에 버킷 읽기 임시 부여", Code: fmt.Sprintf("SA=$(gcloud sql instances describe %s --project=%s --format='value(serviceAccountEmailAddress)')\ngcloud storage buckets add-iam-policy-binding gs://%s \\\n  --member=\"serviceAccount:$SA\" --role=roles/storage.objectViewer", c.CloudSQLInstance, nw, bucket)},
				{Label: "③ import (신)", Code: fmt.Sprintf("gcloud sql import sql %s \\\n  gs://%s/%s.sql --database=%s --project=%s", c.CloudSQLInstance, bucket, db, db, nw), Danger: true},
			},
		})
	}
	return Phase{
		ID:      "phase3",
		Title:   "Phase 3 · Cloud SQL 데이터 이관",
		Summary: "각 DB를 서버사이드 export/import로 옮깁니다. ⚠️ POSTGRES_HOST 시크릿 갱신 확인 필수.",
		Steps:   steps,
	}
}

func (c Config) phase4(nw string) Phase {
	return Phase{
		ID:      "phase4",
		Title:   "Phase 4 · 워크로드 이관 (ArgoCD)",
		Summary: "ArgoCD를 수동 설치하고 ApplicationSets로 앱을 자동 배포합니다.",
		Steps: []Step{
			{
				ID:     "p4-argocd",
				Title:  "ArgoCD 수동 설치 + Git 저장소 연결",
				Manual: true,
				Note:   "첫 설치는 사용자가 직접 진행. 이후 ApplicationSets 적용 시 12개 앱 자동 배포됨.",
			},
			{
				ID:    "p4-gateway",
				Title: "Istio Ingress Gateway 외부 IP 확인",
				Note:  "여기서 확인한 IP를 설정의 'Gateway IP' 칸에 입력하면 Phase 5 명령에 자동 반영됩니다.",
				Commands: []Command{
					{Label: "외부 IP 조회", Code: "kubectl get svc istio-ingressgateway -n istio-system \\\n  -o jsonpath='{.status.loadBalancer.ingress[0].ip}'"},
				},
			},
			{
				ID:     "p4-istio-fix",
				Title:  "⚠️ istio-ingressgateway ImagePullBackOff 대응",
				Manual: true,
				Note:   "sidecar-injector webhook 준비 전 스케줄되면 image:auto 로 뜸. 파드 삭제로 재생성하면 정상 이미지로 교체됨.",
				Commands: []Command{
					{Label: "파드 재생성", Code: "kubectl delete pod -n istio-system -l app=istio-ingressgateway"},
				},
			},
		},
	}
}

func (c Config) phase5(nw string) Phase {
	steps := []Step{}
	for _, z := range c.DNSZones {
		steps = append(steps, Step{
			ID:    "p5-zone-" + z,
			Title: "Cloud DNS 존 생성: " + z,
			Note:  "실제 권위 DNS는 Cloudflare. 이 존은 _acme-challenge SSL 발급 위임용.",
			Commands: []Command{
				{Label: "존 생성", Code: fmt.Sprintf("gcloud dns managed-zones create %s \\\n  --dns-name=%s. --project=%s \\\n  --description='migrated zone'", z, strings.ReplaceAll(z, "-", "."), nw)},
			},
		})
	}
	ip := def(c.GatewayIP, "<GATEWAY_IP>")
	steps = append(steps,
		Step{
			ID:    "p5-cert-sa",
			Title: "cert-manager DNS-01 서비스 계정 교체",
			Note:  "구 프로젝트 SA 키를 그대로 쓰면 Phase 6 삭제 후 인증서 갱신이 깨짐. 신 프로젝트 SA 로 새로 발급.",
			Commands: []Command{
				{Label: "SA 생성", Code: fmt.Sprintf("gcloud iam service-accounts create cert-manager-dns01 --project=%s", nw)},
				{Label: "dns.admin 부여", Code: fmt.Sprintf("gcloud projects add-iam-policy-binding %s \\\n  --member=\"serviceAccount:cert-manager-dns01@%s.iam.gserviceaccount.com\" \\\n  --role=roles/dns.admin", nw, nw)},
				{Label: "키 발급", Code: fmt.Sprintf("gcloud iam service-accounts keys create dns01-key.json \\\n  --iam-account=cert-manager-dns01@%s.iam.gserviceaccount.com", nw)},
			},
		},
		Step{
			ID:     "p5-cloudflare",
			Title:  "Cloudflare A레코드 전환 (실제 트래픽 전환)",
			Manual: true,
			Note:   "⚠️ 트래픽 전환의 핵심. 각 도메인 root+wildcard A레코드를 " + ip + " 로 변경. Cloud DNS 존 생성만으로는 전환되지 않음.\n대상 도메인: " + strings.Join(c.Domains, ", "),
		},
		Step{
			ID:    "p5-verify",
			Title: "도메인 통한 실제 HTTPS 검증",
			Commands: func() []Command {
				cmds := []Command{}
				for _, d := range c.Domains {
					cmds = append(cmds, Command{Label: d, Code: fmt.Sprintf("curl -sIk https://%s | head -1", d)})
				}
				return cmds
			}(),
		},
	)
	return Phase{
		ID:      "phase5",
		Title:   "Phase 5 · DNS 전환 및 검증",
		Summary: "Cloud DNS 존 생성, cert-manager SA 교체, Cloudflare A레코드 전환으로 트래픽을 넘깁니다.",
		Steps:   steps,
	}
}

func (c Config) phase6(old, nw string) Phase {
	dbExports := []Command{}
	for _, db := range c.Databases {
		dbExports = append(dbExports, Command{
			Label: "최종 백업: " + db,
			Code: fmt.Sprintf("gcloud sql export sql %s \\\n  gs://%s/%s-final.sql --database=%s --project=%s",
				c.CloudSQLInstance, c.FinalBackupBucket, db, db, old),
		})
	}
	return Phase{
		ID:      "phase6",
		Title:   "Phase 6 · 기존 프로젝트 정리",
		Summary: "최종 백업 후 구 프로젝트를 삭제합니다. 삭제는 30일 내 undelete 가능.",
		Steps: []Step{
			{
				ID:    "p6-backup-bucket",
				Title: "영구 보존용 최종 백업 버킷 생성",
				Commands: []Command{
					{Label: "버킷 생성", Code: fmt.Sprintf("gcloud storage buckets create gs://%s \\\n  --project=%s --location=%s", c.FinalBackupBucket, nw, c.Region)},
				},
			},
			{
				ID:       "p6-final-export",
				Title:    "구 Cloud SQL 최종 export (프로젝트 삭제와 무관하게 보존)",
				Commands: dbExports,
			},
			{
				ID:    "p6-delete",
				Title: "🚨 구 프로젝트 삭제 요청",
				Note:  "DELETE_REQUESTED 상태가 되며 30일 내 복구 가능. 30일 후 영구 삭제.",
				Commands: []Command{
					{Label: "삭제 요청", Code: fmt.Sprintf("gcloud projects delete %s", old), Danger: true},
					{Label: "(복구) 30일 내 되돌리기", Code: fmt.Sprintf("gcloud projects undelete %s", old)},
				},
			},
		},
	}
}

func def(v, fallback string) string {
	if strings.TrimSpace(v) == "" {
		return fallback
	}
	return v
}
