# 무료 플랜 운영 점검 (격리 시제품)
2026-12-25 공식 문서 기준. 실제 사용량 및 운영 설정 미확인.
- Supabase: https://supabase.com/pricing 및 https://supabase.com/docs/guides/platform/billing-on-supabase : DB 500 MB/프로젝트, MAU 50,000/조직 결제 주기.
- https://supabase.com/docs/guides/platform/manage-your-usage/egress : 캐시/비캐시 전송량 각각 5 GB/조직 결제 주기. 합쳐서 하나의 5 GB 한도로 비교하지 않는다.
- Cloudflare: https://developers.cloudflare.com/workers/platform/limits/ : 계정 단위 Workers 실행 요청 100,000/UTC 일, 한국 시각 09:00 리셋.
- https://developers.cloudflare.com/workers/static-assets/billing-and-limitations/ : 정적 파일 요청은 무료 무제한, 스크립트 실행 요청과 구별. 현재 main a5e6a5e6f1ca1cf62e7e81208ce3d869a0c14ead 의 wrangler.jsonc 는 assets.directory만 설정하며 main 스크립트 없음. 실제 배포 구조와 계정 내 다른 Worker/Functions는 별도 확인.
- tests/open-signup-lab/usage_review.py 는 오프라인 수동 스냅샷 평가 도구. API, 토큰, 계정 ID, 실제 사용자 정보 불필요. 실제 사용량을 자동 수집하거나 가입을 차단하지 않는다.
- 입력 JSON: plans_confirmed_free=true (두 서비스의 실제 플랜을 확인한 경우만), metrics 객체의 키 database_mb, mau, uncached_egress_gb, cached_egress_gb, worker_requests. 각 값은 value, scope, period, observed_at(타임존 포함 ISO 8601). DB: project/current. MAU 및 egress: organization/billing-cycle, cycle_start와 cycle_end 추가. Workers: account/utc-day. 대시보드 표시 단위 MB/GB로 맞춰 입력. 불명확한 지표는 누락 처리하며 0으로 대체하지 않는다. 스냅샷은 Git에 기록하지 않는다.
- 실행: python3 tests/open-signup-lab/usage_review.py /local/snapshot.json ; 테스트: python3 tests/open-signup-lab/usage_review.py --self-test.
- 제안 경고 70%, 가입 중단 검토 90%, 한도 100%. 누락/오래된 정보/범위 불일치는 확장 보류. 수치가 낮아도 출시 승인으로 해석하지 않는다. 실제 일일 급증, DB CPU/RAM 및 지연, 429/오류율, 파일 수/크기, 기타 사용 중인 기능의 한도는 별도 점검한다.
- 대응: 사용자에게 집계 수치와 원인/대안 보고. 신규 가입 일시 차단은 승인 후 Supabase 설정에서 수행. 기존 로그인/일반 검색 유지 검증. 재개 역시 명시 승인. 유료 전환, 서비스 변경, 실제 데이터 삭제 자동 실행 금지.
- 현재 공개 가입 NO-GO. 개인정보 및 연령 정책, 동의, 권리 처리, 실제 Auth 검증은 남아 있다.

## 2026-12-25 운영자 제공 Usage 화면 확인
- 조직 OPPORTUNE Free, All projects, 결제 주기 2026-12-21~2027-01-21. 화면에 무료 한도 초과 없음 및 초과분 과금 대신 제한 가능, 최대 1시간 갱신 지연 표시.
- 화면 표시 집계: DB 0.027/0.5 GB(5%), Log Query 2.516/100 GB(3%), Log Ingestion 0.001/1 GB(<1%), Egress 0.001/5 GB(<1%), MAU 3/50000, Edge Function 20/500000, Cached Egress 0/5 GB, Third-Party MAU 0/50000, Storage 0/1 GB, Realtime peak 0/200, Realtime messages 0/2000000. SSO 및 Image Transformations는 플랜에서 미제공.
- 표시값 기준 모든 확인 항목은 제안 경고 기준 70% 미만. DB는 All projects 화면 표시값이며 프로젝트별 정확한 측정 및 단위 확인은 별도. Cloudflare Workers 실제 사용량 미확인. 전체 자동 평가의 확장 보류 조건은 유지. MAU 3은 등록 회원 총수가 아님. 실제 신규 사용자당 부하와 장래 수용 규모는 추정하지 않음.
- 화면 원본, 계정 식별 정보, 토큰은 저장소에 저장하지 않았다. 운영 설정 및 요금제 변경 없음. 다음: Cloudflare Workers & Pages의 OPPORTUNE 배포 사용량 및 계정 단위 Workers 실행 요청 확인.

## Cloudflare 운영자 제공 Overview 화면 확인 (2026-12-25)
- OPPORTUNE Production 배포 화면에서 static-assets-only Worker이며 해당 요청은 무료로 처리되어 Metrics 미제공이라는 안내 확인. 최신 표시 배포 b38944e8 Ready, main, 데이터 업데이트. Domains 1, 연결 Workers 0, Queues 0, Bindings 0. Workers Logs/Traces Disabled.
- 이 화면은 해당 Worker의 정적 호스팅 구조를 확인하는 증거이며 계정 전체 Workers 실행 요청량 또는 현재 플랜의 모든 사용량을 확인한 것은 아니다. 실행 요청량을 0으로 대체하지 않는다. 계정 단위 사용량과 Workers plans 상태는 별도 확인 필요.
- Supabase 집계 및 Cloudflare 정적 배포 기준 현재 유료 전환 필요 증거 없음. 일반 공개 가입 승인과 장래 부하 수용 규모 판단은 별도. 운영 환경, 요금제 및 배포 변경 없음. 원본 스크린샷 미저장.

## Cloudflare Workers plans 화면 확인 (2026-12-25)
- 운영자 제공 화면에서 Free $0 Current plan 확인. Workers 실행 요청 100,000/day, CPU 10 ms/request, subrequests 50/request, Workers 100 표시. Paid $5/month + usage는 선택하지 않음.
- 앞선 Overview의 static-assets-only 안내와 함께 OPPORTUNE 정적 파일 제공 무료 구조 확인. 계정 전체의 실제 실행 요청량은 plans 화면에 표시되지 않으므로 미확인 상태 유지. 무료 플랜 확인은 완료하되 자동 사용량 평가에 미확인 수치를 0으로 입력하지 않는다.
- Supabase와 Cloudflare 기본 요금제 모두 Free 확인. 현재 확인 범위에서 유료 전환 필요 증거 없음. 운영 설정 변경, 유료 기능 활성화, 신규 가입 개방 없음. 다음 확인: Google OAuth Audience의 게시 상태 및 사용자 유형, 비밀값/테스트 사용자 이메일 제외. 스크린샷 원본 미저장.
