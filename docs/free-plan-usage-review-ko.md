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
