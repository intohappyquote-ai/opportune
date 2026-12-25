# 일반 가입 전환 검토 — 운영 미적용
2026-12-25. 초대권 개발은 보류하고 기본 Auth 보호 장치 우선 검토. 공개 가입 정책 승인과 실제 설정 변경은 별도.
- https://supabase.com/docs/guides/auth/general-configuration : Allow new users to sign up OFF는 신규 가입을 막고 기존 회원 로그인을 유지한다. 로그인 전체를 끄는 것과 구분한다. Google 테스트 사용자 제한은 그대로 유지한다. 관리형 프로젝트의 현재 값은 미확인.
- https://supabase.com/docs/guides/auth/rate-limits : IP 기반 토큰 버킷 및 429 응답. 문서상 /token (PKCE 등)은 기본 150회/5분/IP이며 변경 가능한 설정이다. OAuth authorize/callback의 전 구간을 동일한 제한으로 보호한다고 가정하지 않는다. 실제 Dashboard 값, 버전 및 각 경로 확인 전 숫자 변경 금지.
- https://supabase.com/docs/guides/auth/debugging/error-codes : signup_disabled 및 over_request_rate_limit 등 구조화 오류를 이용. 신규 격리 클라이언트는 SDK가 직접 반환한 오류만 처리하며, 429 후 브라우저 컨트롤러 단위 30초 재시도 억제(임시값), 자동 재시도 없음. 새로고침, 다른 탭, 직접 API 호출 우회 가능. 서버 보안 장치가 아니며 실제 OAuth 리다이렉트 오류 처리 미검증.
- 실제 연동 확인 순서(별도 승인): 현재 설정 읽기 → 기존 테스트 계정 로그인 확인 → 가입 차단 상태에서 신규 가상/승인 계정 거절 확인 → 직접 Auth 경로 및 Google callback 확인 → 일반 검색 유지 확인. 복구 시 이전 설정값 기록 및 관리자 확인. 운영 부하 테스트, 신규 계정 생성, 외부 서비스, 유료 기능 금지.
- 14세 이상 정책 및 연령 확인, 약관/동의, 감사/개인정보 권리 및 보존, 데이터 한도, 무료 사용량 검증은 여전히 출시 선행 조건. 일반 가입 NO-GO 유지.
- 관련 테스트는 격리 코드와 mock만 실행한다. 운영 환경/비용 변경 없음.
