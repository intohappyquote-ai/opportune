# 일반 가입 출시 결정표 — 2026-12-25
상태: NO-GO. 승인 요청용이며 정식 약관/법률 검토/운영 적용 완료를 의미하지 않는다.

## 검증된 개발 증거
- 저장 제한 및 동시 요청: https://github.com/intohappyquote-ai/opportune/actions/runs/51785250395
- 가입 흐름 단위 검증: https://github.com/intohappyquote-ai/opportune/actions/runs/51788022367
- 통합 브라우저: https://github.com/intohappyquote-ai/opportune/actions/runs/51788285075
- 통합 SQL 설치 및 비파괴 비활성화: https://github.com/intohappyquote-ai/opportune/actions/runs/51788606501
- 미승인 배포 차단: https://github.com/intohappyquote-ai/opportune/actions/runs/51788971454
모두 격리 검증. 운영 인증, 실제 사용량, 실제 데이터 처리 근거를 입증하지 않는다.

## 실제 문서 검토 기준 고정
PR #16 head db66f2d2285e7267929aeeac5107b771cb609582:
- docs/privacy-policy-release-draft-ko.md blob 4c49d859c11dae5c7b5e25ea217d11c1b59f0026
- docs/terms-of-service-draft-ko.md blob 4c93b7f2eb1e8af8e907fa799d5721d3646a0dfc
- docs/age-verification-options-ko.md blob 9bbf6ac1174a0b4b0b7c7ce511abf6cbd24fff9b
- docs/retention-deletion-policy-draft-ko.md blob f19dcb83afb241c3b0ed8e51932230a48d06af08
이는 Git blob 식별자이며 최종 공개 문서의 SHA-256 확인 기록이 아니다. 원문 변경 후 새 버전 검토 필요.

## 가입 흐름 불일치와 수정 제안
1. 약관 제2조는 가입 전 약관 제공을 명시하지만 현재 통합 시제품은 Google 인증 후 약관 확인을 배치한다. 공개 전 로그인 버튼 앞에서 약관 원문 및 중요 조건, 개인정보 처리방침, 필요한 수집/이전 안내를 제공하는 방식으로 수정한다. 로그인 후 서버 확인 기록만으로 최초 Auth 계정 생성 전 의무를 대체하지 않는다.
2. 개인정보 처리방침 확인과 개인정보 처리 동의는 동일하지 않다. 계약, 동의 없는 처리 근거, 필요한 동의, 선택 동의를 항목별로 결정한다. 선택 항목 거절만으로 기본 서비스 이용을 차단하지 않는다. 실제 동의가 필요한 경우 목적, 항목, 보유기간, 거부권 및 불이익 등 적절한 고지 제공.
3. 만 14세 이상 자기 확인은 사용자 진술에 불과하다. 개인정보 보호법 제22조의2는 법에 따른 동의가 필요한 만 14세 미만의 처리에 법정대리인 동의 및 확인을 요구한다. 모든 서비스에 특정 유료 본인확인 수단을 강제한다는 의미는 아니며, 반대로 자기 확인의 충분성도 입증되지 않았다. 직접 Auth 호출을 차단하지 못하는 현 UI는 일반 공개의 근거가 아니다.
4. 실제 회원 탈퇴/권리 요청 경로와 관리자 감사 및 공급자 로그 보유기간, 국외 이전 법적 근거가 미확정이다. 시행일을 임의 확정하지 않는다. 기존 업무 이메일 발송/수신/회신은 운영자 확인 완료; 보안·대체 접수·처리 절차만 추가 확인한다.
공식 근거: https://www.law.go.kr/LSW/lsInfoP.do?ancYnChk=0&chrClsCd=010202&efYd=20260911&lsiSeq=283839 (개인정보 보호법 제15,22,22의2,30조 등), https://www.law.go.kr/법령/약관의규제에관한법률 (제3조 등). 개별 적용은 검토 필요.

## 운영자가 확인해야 할 최소 첫 단계 (읽기 전용)
Supabase Dashboard > OPPORTUNE 프로젝트 > Authentication > Sign In / Providers (또는 General Configuration)에서 Allow new users to sign up의 현재 ON/OFF 및 Google provider 활성화 여부만 확인. 메뉴 이름은 버전에 따라 다를 수 있다. 변경/저장 금지. 스크린샷은 토큰, client secret, 이메일, 실제 사용자 목록을 가리고 제공하거나 두 설정 상태를 텍스트로 알려준다.
이 확인은 현재 서버 상태를 파악하기 위한 것이며 가입 개방 승인이 아니다. Google OAuth 테스트 사용자 제한은 별도 설정이며 Supabase 설정과 혼동하지 않는다.
이후 사용량/요청 제한 및 Google OAuth 설정, 실제 인증 경계, 문서 확정, 감사/권리 절차를 순차 확인. 실제 가입, 새 리소스, 유료 서비스, 마이그레이션, 병합, 배포는 각각 승인 전 금지.

## 다음 독립 작업
운영 설정 확인 대기 중에는 위 문서-UI 불일치를 수정하는 격리 작업 또는 기존 기능 검증만 진행한다. 동일 가상 가입 시제품의 무한 확장을 피한다.

## 2026-12-25 22:28 KST 갱신 — 운영 점검 및 문서 v2
- Supabase Free, Cloudflare Free/정적 파일 전용, Supabase 사용량 모든 표시 항목 경고 기준 미만, Google OAuth Testing/External 및 승인된 도메인 목록 등록 확인. 실제 Google client binding/도메인 소유권 검증/계정 전체 Worker 요청량 미확인. 자세한 관측은 free-plan-usage-review-ko.md 및 open-signup-auth-controls-ko.md 참조.
- 별도 정책 페이지 브라우저 성공 51792030147; 사전 확인 UI/브라우저 성공 51792309595; 단위 회귀 성공 51792314601. 모두 실제 Auth 미연동.
- 개정 검토안 v2: privacy-policy-review-v2-ko.md (commit 76995d0f501c238bb8de10fb9949d84e1e7526bd), terms-of-service-review-v2-ko.md (commit 90031406415430b768bc5d0f7c7c05d4907a84ef). 원래 #16 문서 및 렌더러 pin 유지. v2는 아직 페이지 렌더링/법률 검토/정식 게시 승인 대상이 아님. 공개용 문서의 미확정 표시를 제거하지 않는다.
- 공식 피해구제 안내 확인: https://pipc.go.kr/np/default/page.do?mCode=F020000000, https://www.privacy.go.kr/front/main/main.do (118, 1833-6972). 운영자 이메일 발송·수신·회신 확인은 12-23 보고에 근거, 안전한 권리 행사 절차 확인과 구별.
- 남은 결정: (1) 실제 연령 확인 및 사전 가입 차단 방식 (2) 필수/선택/국외 이전 항목별 처리 근거와 공급자 적용 계약·보존 (3) 일반 문의 보존 상한 30일 제안 및 권리 요청의 별도 처리 (4) 실제 관리자 감사·탈퇴 및 대체 접수 검증 (5) 최종 문안·시행일·공개 승인. 비용, 운영 인증 설정, DB, 배포 변경 없음. 일반 공개 NO-GO 유지.

## 2026-12-25 후속 갱신 — v2 문서 및 탈퇴 검증
- 개인정보·약관 v2 독립 페이지 및 가입 전 링크, 모바일·원문 식별 검증 성공: https://github.com/intohappyquote-ai/opportune/actions/runs/51795176379. 검토 문서와 가상 동의는 분리 유지.
- 탈퇴/재가입 통합 및 모의 감사 연동 성공: https://github.com/intohappyquote-ai/opportune/actions/runs/51794312852 및 https://github.com/intohappyquote-ai/opportune/actions/runs/51794611707.
- 실제 운영 도입 순서와 남은 결정은 open-signup-implementation-gates-ko.md 참조. 이전 화면 확인 요청 중 완료된 항목을 반복하지 않는다. 일반 공개 NO-GO, 배포 제한 유지.
