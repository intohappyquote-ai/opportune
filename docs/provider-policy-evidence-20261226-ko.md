# 공급자 공식 정책 및 실제 코드 대조 — 2026-12-26
- Supabase 공식 FAQ (2026-10-06): https://supabase.com/legal/privacy-resources/data-residency-and-transfers-faq — 기본 DB/Auth/Storage는 선택 리전, 기타 처리 가능. 주 처리 수탁자 Supabase Pte. Ltd. (Singapore), 미국 Supabase Inc. 지원·운영 가능. 실제 프로젝트 계약 적용 여부 미확인.
- DPA: https://supabase.com/legal/customer-resources/data-processing-addendum — 제6절 지역 외 로그·메타데이터·지원 처리 가능. 실제 적용 버전 및 한국법상 이전 근거 미확정.
- Google: https://developers.google.com/identity/protocols/oauth2/policies 및 https://developers.google.com/identity/gsi/web/guides/get-google-api-clientid — 최소 권한, 기본 로그인 scope openid/email/profile, 개인정보처리방침 링크, 이용약관 링크는 해당 설정 안내상 선택. 실제 프로젝트 설정 미확인.
- 실제 web/account.mjs (commit cbf77a61b248f14ccd7ad84ebf53d72101dad80c): oauthOptions는 provider google, redirectTo origin + /#profile만 명시. SDK/Auth 서버 최종 scope 미확인. 실제 요청의 scope만 확인하고 전체 URL, 토큰, state, 계정 정보는 저장하지 않는다.
- Cloudflare: https://www.cloudflare.com/privacypolicy/ — 2025-11-04 시행본 및 한국 부칙, 2027-01-15 개정 예정. 실제 Workers 계약·로그 범위 미확인.
- 공개 정책은 공급자 일반 문서에 대한 증거이며 개별 계약·실제 설정·한국법상 적법성 증명이 아니다. 게시 게이트 유지.
