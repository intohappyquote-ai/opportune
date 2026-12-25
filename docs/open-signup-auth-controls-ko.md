# 일반 가입 전환 검토 — 운영 미적용
2026-12-25. 초대권 개발은 보류하고 기본 Auth 보호 장치 우선 검토. 공개 가입 정책 승인과 실제 설정 변경은 별도.
- https://supabase.com/docs/guides/auth/general-configuration : Allow new users to sign up OFF는 신규 가입을 막고 기존 회원 로그인을 유지한다. 로그인 전체를 끄는 것과 구분한다. Google 테스트 사용자 제한은 그대로 유지한다. 2026-12-25 운영자 제공 화면에서 현재 ON 확인. Google 테스트 제한의 실제 상태는 별도 확인 필요.
- https://supabase.com/docs/guides/auth/rate-limits : IP 기반 토큰 버킷 및 429 응답. 문서상 /token (PKCE 등)은 기본 150회/5분/IP이며 변경 가능한 설정이다. OAuth authorize/callback의 전 구간을 동일한 제한으로 보호한다고 가정하지 않는다. 2026-12-25 운영자 제공 Rate Limits 화면에서 150회/5분/IP 확인. 실제 Auth 버전 및 각 경로별 적용은 미검증이며 현재 숫자 변경하지 않음.
- https://supabase.com/docs/guides/auth/debugging/error-codes : signup_disabled 및 over_request_rate_limit 등 구조화 오류를 이용. 신규 격리 클라이언트는 SDK가 직접 반환한 오류만 처리하며, 429 후 브라우저 컨트롤러 단위 30초 재시도 억제(임시값), 자동 재시도 없음. 새로고침, 다른 탭, 직접 API 호출 우회 가능. 서버 보안 장치가 아니며 실제 OAuth 리다이렉트 오류 처리 미검증.
- 실제 연동 확인 순서(별도 승인): 현재 설정 읽기 → 기존 테스트 계정 로그인 확인 → 가입 차단 상태에서 신규 가상/승인 계정 거절 확인 → 직접 Auth 경로 및 Google callback 확인 → 일반 검색 유지 확인. 복구 시 이전 설정값 기록 및 관리자 확인. 운영 부하 테스트, 신규 계정 생성, 외부 서비스, 유료 기능 금지.
- 14세 이상 정책 및 연령 확인, 약관/동의, 감사/개인정보 권리 및 보존, 데이터 한도, 무료 사용량 검증은 여전히 출시 선행 조건. 일반 가입 NO-GO 유지.
- 관련 테스트는 격리 코드와 mock만 실행한다. 운영 환경/비용 변경 없음.

## 2026-12-25 운영자 화면 확인 (읽기 전용)
- Supabase OPPORTUNE / main PRODUCTION / Free. 신규 가입 허용 ON, 수동 계정 연결 OFF, 익명 로그인 OFF, Confirm email ON. 화면에 표시된 Email, Phone, SAML 2.0, Web3 Wallet은 Disabled. Google provider 및 Google Cloud 게시 상태는 이 화면에서 확인되지 않음.
- Rate Limits: 이메일 2건/시간/프로젝트, SMS 30건/시간/프로젝트, 로그인(PKCE/password/ID token) 및 토큰 갱신 150회/5분/IP, OTP/magic link 토큰 검증 30회/5분/IP, 익명 로그인 30회/시간/IP, 이메일/전화 가입 및 OTP/magic link 로그인/복구/재발송/사용자 갱신 30회/5분/IP(각 endpoint별), Web3 30회/5분/IP, Custom SMTP 구성 시 동일 사용자 이메일 최소 간격 60초. 화면상 설정값이며 각 기능의 활성화나 실제 제한 작동을 입증하지 않음.
- 신규 가입 허용 ON은 공개 가입 안전성을 입증하지 않음. Google 테스트 제한에 의존할 가능성이 있으나 실제 외부 가입 가능 여부를 테스트하지 않음. 신규 가입 중단 검토 및 설정 변경은 운영자 승인 필요. IP별 제한은 전체 사용량 상한이 아님.
- 이번 확인은 설정 변경이나 실제 Auth 호출 없이 진행. 사용자 정보/이미지/비밀 키를 저장소에 기록하지 않음. 다음 확인: Attack Protection의 현재 설정(비밀 값 제외) 및 무료 플랜 집계 사용량.

## Attack Protection 화면 확인 (2026-12-25)
- 운영자 제공 화면: Enable Captcha protection OFF, Prevent use of leaked passwords Disabled. Email/Phone provider는 앞선 화면에서 Disabled. Google OAuth 전체 경로가 CAPTCHA로 보호된다고 가정하지 않는다.
- 공식 안내 https://supabase.com/docs/guides/auth/auth-captcha : hCaptcha/Cloudflare Turnstile 지원, 프런트엔드 및 captchaToken 연동 필요. https://developers.cloudflare.com/turnstile/plans/ : Free 지원. 실제 OAuth authorize/callback/PKCE 경로 적용 범위 미검증. 단순 UI 위젯으로 직접 Auth 요청을 차단할 수 있다고 주장하지 않는다.
- 현재 설정 변경 없음. 별도 CAPTCHA 리소스 생성, 비밀 키 저장, 운영 보호 설정 활성화는 하지 않는다. 다음 우선 확인은 Google OAuth 게시 상태 및 무료 플랜 실제 집계 사용량.

## Google Auth Platform Audience 화면 확인 (2026-12-25)
- 운영자 제공 My First Project 화면에서 게시 상태 Testing, 사용자 유형 External, OAuth 사용자 한도 100명, 표시된 사용자 2명(테스트 2명, 기타 0명) 확인.
- 앱 게시 버튼 비활성화, 브랜딩 페이지 구성 완료 필요 안내 확인. Google Cloud 무료 체험 배너는 OAuth 게시 요건과 구분하며 유료 계정 전환하지 않는다.
- 이전 Supabase 신규 가입 허용 ON과 함께 보면 현재 Google OAuth 테스트 제한이 유지됨. 단 실제 Supabase OAuth client binding 및 다른 인증 경로는 미검증. 일반 공개 가입 가능 여부를 직접 테스트하지 않았다.
- 다음 확인은 Branding 페이지의 앱 이름/지원 이메일/홈페이지/개인정보처리방침/서비스 약관 URL/승인된 도메인 구성 상태. 비밀 값 및 테스트 사용자 이메일 저장 금지. 정식 문서와 도메인 소유권 확인 전 URL 임의 등록이나 앱 게시 금지. 화면 원본 미저장, 운영 설정 변경 없음.

## Google OAuth Branding 화면 확인 (2026-12-25)
- 운영자 제공 화면: 앱 이름 OPPORTUNE, 지원 이메일 설정됨(기존 운영 전용 문의 메일과 다름), 로고 입력 없음, 홈페이지/개인정보처리방침/서비스 약관 입력란 비어 있음. 테스트 상태. 승인된 도메인 및 개발자 연락처 영역은 화면 아래에 있어 아직 확인하지 않음.
- Google 공식 정책 https://developers.google.com/identity/protocols/oauth2/policies 및 https://support.google.com/cloud/answer/13807376 : 실제 공개 홈페이지, 개인정보처리방침 및 약관 링크와 검증 가능한 도메인 필요. https://support.google.com/cloud/answer/13464321 : 브랜드 인증 시 Search Console 소유권 검증. https://developers.google.com/identity/verification/authentication-policy-compliance : 공유 도메인 공급자 사용 시 자체 도메인 구성 권장. 현재 workers.dev 서브도메인 및 Supabase callback 도메인에 대한 승인 가능성은 미검증. 유료 도메인 구입/유료 Supabase custom domain 도입을 결정하지 않음.
- 실제 정책 페이지를 먼저 확정하고 공개해야 하며, 존재하지 않는 URL/미승인 초안을 등록하지 않는다. 지원 이메일 변경은 선택 목록 및 권한 확인 필요. 운영 설정/게시 변경 없음. 다음 읽기 전용 확인: 브랜딩 화면 하단 승인된 도메인 목록 및 개발자 연락처 설정 여부(주소 가림).

## Google OAuth Branding 하단 확인 (2026-12-25)
- 운영자 제공 화면에서 기존 Cloudflare workers.dev 계정 서브도메인 및 Supabase 프로젝트 서브도메인이 Authorized domains에 등록됨. 개발자 연락처 설정됨. 홈페이지, 개인정보처리방침, 서비스 약관 링크는 비어 있음.
- Authorized domains 등록은 Search Console 소유권 확인이나 Google 브랜드 인증 완료를 입증하지 않는다. 현재 무료 도메인 유지, 별도 구매 미승인. 기존 지원 이메일과 개발자 연락처는 역할이 다르므로 임의 변경하지 않는다. 개인 이메일과 화면 원본은 저장하지 않는다.
- 읽기 전용 콘솔 1차 점검 종료. 다음 개발: 가입 전에 접근 가능한 실제 정책 페이지 후보 및 홈페이지 링크 준비, 기존 문서 미확정 항목 검토, 공개 승인 전 배포 금지. 제안 경로 /privacy.html 및 /terms.html (현재 존재/배포를 보장하지 않음). Search Console 검증과 Google 게시 여부는 별도 승인 및 실제 확인 필요. 운영 설정 변경 없음.
