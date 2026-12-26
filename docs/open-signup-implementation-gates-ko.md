# 연령 확인·개인정보 실제 도입 인수인계 — 2026-12-25
상태: 제한 베타 유지 / 일반 가입 NO-GO. 이 문서는 운영 변경 승인, 법률 판단 또는 비용 승인 아님.

## 재실행보다 먼저 활용할 기존 근거
- 가입 전 연령 자기 확인, 미달 거절, 일반 검색, 사전 두 항목 확인, 가상 계정 전환: CI 51795176379 성공.
- v2 독립 문서 페이지, 모바일 화면, 가입 전/하단 링크, 원문 SHA-256, 외부 네트워크 없음: 동일 CI 성공. 가상 동의 문서와 실제 검토 문서는 명시적으로 분리.
- 저장량 한도 3(합성 값), 계정 분리, 약관 버전, 비파괴 비활성화, 탈퇴·재가입: CI 51794312852 및 51785250395 성공.
- 탈퇴 서버 의존성의 모의 감사 연동: CI 51794611707, 6/6. 실제 저장소/재요청 멱등성 미검증.
- 미승인 배포 차단: CI 51788971454 성공. DO_NOT_PACKAGE 유지.
- 실제 OAuth 소스: web/account.mjs의 oauthOptions는 provider google 및 redirectTo만 지정. 별도 생년월일 권한 요청 없음. 실제 공급자 데이터/토큰/가입 경계 미검증.

## 고정된 검토 문서 (정식 시행 문서 아님)
| 문서 | 원문 커밋 | SHA-256 (CI 관측) |
| --- | --- | --- |
| 개인정보처리방침 v2 | 76995d0f501c238bb8de10fb9949d84e1e7526bd | 00feb1046c868524fd37604ebbc3eb7e8db044a242b7ac5311ee2cc08f450c82 |
| 이용약관 v2 | 90031406415430b768bc5d0f7c7c05d4907a84ef | 903ede1d41c848d4985de67ca6a4afd4f3f1b66e9903f2b219fb06a932ae1281 |
확인한 SHA-256은 검토 원문 식별용이며 실제 사용자 동의 영수증과 연동하지 않았다. 문안/시행일 변경 시 재생성 및 재검토.

## 실제 도입 순서 (각 단계 별도 승인)
| Gate | 해야 할 일 | 통과 조건 | 현재 |
| --- | --- | --- | --- |
| A 연령 확인 | 회원 정책 만 14세 이상 유지. 실제 연령 확인 수단, 데이터 최소화, 신뢰 가능한 인증 주체 연결 결정 | 연령 미확인/미달 신규 가입을 실제 서버에서 거절; 기존 회원 로그인·비회원 검색 유지 | 수단 미확정. 자기 확인 UI만 통과 |
| B 인증 경계 | 실제 Google OAuth client 연결과 Supabase 신규 가입 설정 확인; 승인된 격리 환경에서 직접 Auth·callback·계정 연결·재로그인 검증 | 새 계정 생성 전에 서버 검사가 작동; 실패 시 거절; 우회·기존 회원 영향 없음 | 운영 화면 일부 확인, 실제 경계 미검증 |
| C 정책·동의 | 개인정보 처리 근거, 필수·선택·국외 이전, 보유기간, 문의·권리 절차, 정식 문안 및 시행일 확정 | 실제 승인 문서와 기록 버전/해시 일치; 선택 거절이 기본 검색을 막지 않음 | v2 화면 검증 완료; 법적·운영 결정 미완료 |
| D 감사·권리 | 독립 보존·키·접근기록 범위·비용 결정 및 실제 환경 검증; 대체 탈퇴·권리 접수와 로그·사본 파기 검토 | 관리자 직접 접근과 서비스 처리 범위 입증, 기록 실패 시 접근 차단, 복구/파기 검증 | 합성 검증 완료; 실제 저장소와 직접 접근 범위 미확정 |
| E 통합·복구 | 승인된 후보의 운영 반영 계획, 무료 사용량과 한도 검토, 배포/복구 연습 | 일반 가입 비활성화 상태에서 안전하게 단계별 검증; 롤백 증거; 운영자 승인 | 배포 가드 유지, 미병합 |
| F 공개 | Google 브랜딩 및 정식 정책 URL, 도메인 소유권/검증, 이용자 베타 | A~E 통과 및 운영자 공개 승인 | NO-GO |

## 지금 필요한 결정
1. 연령 확인: 기존 Google 테스트 계정 제한 유지가 기본값. 자기 확인만을 독립적인 연령 증명으로 표시하지 않는다. 무료·서버 검증 가능한 후보를 먼저 검토하되 적절성 확인 전 신규 가입 차단 유지. 유료 본인확인/추가 개인정보 수집은 별도 승인.
2. 개인정보 문안: 기존 v2는 승인 대상이 아닌 내부 검토안. 실제 처리 근거·공급자·보유기간·권리 절차를 확정한 뒤 공개 페이지를 만든다.
3. 감사 보존: 독립 기록·복구·위변조 통제가 입증되지 않으면 공개하지 않는다. 신규 유료 플랜/버킷/키/프로젝트를 자동 생성하지 않는다.
4. 기존 Supabase 화면의 신규 가입 허용 ON과 Google Testing은 별개의 제한이다. 운영자 확인 없이 설정을 바꾸거나 일반 가입이 확실히 차단된다고 주장하지 않는다. 기존 제한 상태 유지.

## 다음 작업 규칙
새로운 증거 없이 같은 가상 가입 테스트를 확장하지 않는다. A/B의 실질적인 연령 증명·서버 차단 후보를 비교하고 승인 필요 사항을 운영자에게 전달한다. 문서 C와 감사 D의 미확정 항목을 병행할 수 있다. 실제 설정 변경, 사용자 생성, 운영 DB, 병합, 배포, 비용은 사전 승인 전 금지.

## 2026-12-26 후속 근거
- Auth 엔진 v2.199.0 (이미지 digest sha256:85c8323c05854ba911a8b2968c513e7e1b4cf7ebf75a30124ae923e7127cf01f) + 일회용 PostgreSQL의 직접 이메일 가입 차단, 기존 로그인/세션 갱신 및 신규 계정 미생성 검증 성공: https://github.com/intohappyquote-ai/opportune/actions/runs/51869998372. 초기 HTTP 500은 auth 검색 경로 지정 후 해소됐다.
- 다음 시험: upstream Auth v2.199.0 소스 커밋 0725a1d90cd9fbbb2a26f3baf18afd400a436f66의 공식 Google OAuth callback 테스트 4개만 별도 실행. 실제 Google 계정/키/운영 프로젝트는 사용하지 않는다. upstream 가상 공급자 응답으로 신규 가입 허용 기준선, 신규 가입 차단, 이메일 누락 거절, 기존 회원 로그인 유지 검증. 실제 Google OIDC 연령 증명, 계정 연결 전반, 관리형 운영 버전과의 일치 또는 PKCE 전 구간의 증거가 아니다. 일반 공개 NO-GO 유지.
- source: https://github.com/supabase/auth/blob/0725a1d90cd9fbbb2a26f3baf18afd400a436f66/internal/api/external_google_test.go

## 2026-12-26 연령 증거 도입 후보
실제 before-create Hook 차단 성공 (https://github.com/intohappyquote-ai/opportune/actions/runs/51870722003), Google Hook 결속 시험은 진행 중. 실제 공급자 비교 및 필수 연동 계약은 age-proof-provider-decision-ko.md 참조. 무료 독립 연령 증거 미확인, 계약 및 비용 승인 전 신규 공개 가입 금지 유지.

## 2026-12-26 실제 Auth 및 개인정보 API 검증
- Google callback/Hook 결속 시험 2/2 성공: https://github.com/intohappyquote-ai/opportune/actions/runs/51871141874. 독립 연령 증거 공급자 및 긍정 가입 경로 미확정.
- 실제 Auth JWT + PostgREST + 기존 RLS 및 가상 약관 확인 통합 성공: https://github.com/intohappyquote-ai/opportune/actions/runs/51871677469. 위조 토큰, 비회원, 계정 교차 접근, 확인 전 쓰기, 중복 확인 기록 차단. 실제 운영 Auth 및 정식 약관 증거 아님.
- 추가 검증: 동일 격리 환경에서 정책 버전 변경 후 읽기/삭제 유지, 쓰기 제한, 새 확인 기록과 기존 기록 보존. 결과 확인 전 완료로 표시하지 않는다. 정식 보존 기간, 처리 근거 및 운영 적용 미승인.

## 2026-12-26 실제 JWT 정책 변경 및 탈퇴 경계
- 정책 개정 후 기존 읽기/삭제 유지, 이전 정책 재확인 거절, 새 정책 확인 회원만 저장/수정 복구 및 기록 이력 보존: https://github.com/intohappyquote-ai/opportune/actions/runs/51872034446 성공.
- 추가 검증: 실제 로컬 Auth 관리자 API hard delete와 FK cascade, 기존 발급 JWT의 잔존 유효기간 중 데이터 접근 차단, refresh 실패, 다른 회원 데이터 보존 및 동일 이메일 재가입의 신규 ID/확인 기록. 이는 운영 탈퇴 endpoint 전체 검증이나 백업·외부 로그 파기 증거가 아니다. 정책 확인 기록 파기/보존 기간은 실제 법적 근거와 승인 필요. 결과 확인 전 완료 표시 금지.

## 2026-12-26 관리자 접근기록의 실제 Auth 내장 범위
- 실제 탈퇴/세션 검증 성공: https://github.com/intohappyquote-ai/opportune/actions/runs/51872281147 및 https://github.com/intohappyquote-ai/opportune/actions/runs/51872568792. 정상 OAuth 탈퇴 전체/운영 배포 및 백업 파기 미확인.
- Auth v2.199.0 고정 소스 adminUserDelete와 NewAuditLogEntry는 삭제 대상 ID/email/phone, actor ID/username 등을 기록한다. 서비스 역할은 개별 운영자 신원과 같지 않다. 따라서 회원 행 삭제만으로 내장 감사 로그의 개인정보까지 제거된다고 주장할 수 없다. 출처: https://github.com/supabase/auth/blob/0725a1d90cd9fbbb2a26f3baf18afd400a436f66/internal/api/admin.go 및 https://github.com/supabase/auth/blob/0725a1d90cd9fbbb2a26f3baf18afd400a436f66/internal/models/audit_log_entry.go
- 추가 격리 시험은 내장 DB 감사행의 탈퇴 후 잔존, 서비스 역할 귀속, 관리자 GET/list 및 postgres 읽기의 내장 감사행 누락 여부만 검사한다. 플랫폼 외부 로그/pgAudit/관리형 Dashboard 범위는 검증하지 않는다. 실제 법적 보존/파기 및 독립 기록 저장 구조를 승인하기 전 운영 적용 금지. 새 시험 결과 확인 전 통과로 기록하지 않는다.

## 2026-12-26 감사 범위 및 회원 자체 열람
- 내장 Auth DB 감사기록 범위 시험 성공: https://github.com/intohappyquote-ai/opportune/actions/runs/51872892053. 실제 로컬 Auth 삭제 기록에 탈퇴 회원 ID/email 잔존, 서비스 역할 귀속; 관리자 GET/list와 직접 DB 조회에는 내장 Auth 감사행 추가 없음. 관리형 서비스 전체 로그/pgAudit의 부재를 뜻하지 않는다.
- 독립 감사 저장소 및 법적 보존 기간은 미승인. 동일 감사 시제품을 반복하는 대신 관리자 중개가 필요 없는 회원 자체 데이터 열람용 RPC를 격리 추가. SECURITY INVOKER, auth.uid(), 기존 RLS, 명시적 필드, 조회 전용, 단일 SQL statement snapshot, 다른 사용자 ID 인자 없음, 1000건 합성 상한 초과 시 부분 결과 대신 실패. 미확인 정책에도 열람 가능해야 한다. 계정 데이터 전체 열람권 응답이나 Auth 로그, 영수증/외부 사본, 브라우저 다운로드 UI, 운영 권한 설정을 포괄하지 않는다. 시험 성공 전 완료로 표시하지 않는다.

## 2026-12-26 회원 자체 열람 클라이언트 연결
- 실제 Auth JWT + 자체 열람 RPC 성공: https://github.com/intohappyquote-ai/opportune/actions/runs/51873194119. 미확인 정책 중 본인 열람, 다른 계정/비회원/위조 토큰 차단 및 데이터 불변 검증.
- 모바일 다운로드 UI 브라우저 시험: https://github.com/intohappyquote-ai/opportune/actions/runs/51873485783 (결과 별도 확인). 가상 세션 및 응답 사용.
- 실제 로컬 Auth 및 PostgREST에 동일 다운로드 컨트롤러를 연결한 Node 시험 추가. 응답 지연, 중복 클릭, 계정 전환 이벤트 및 이벤트 이전 SDK 세션 변경, 로그아웃, 위조 토큰과 예상 외 응답 필드 검사. 다운로드 handoff는 메모리 검증용; 실제 브라우저 전 구간, 운영 환경 및 iPad Safari를 검증한 것은 아니다. 운영 적용/정식 개인정보 전체 열람 절차 승인 전 금지.

## 2026-12-26 다운로드 브라우저·서버 연결
- 가상 세션 모바일 브라우저 시험 성공: https://github.com/intohappyquote-ai/opportune/actions/runs/51873485783.
- 실제 로컬 Auth/REST 다운로드 컨트롤러 시험 성공: https://github.com/intohappyquote-ai/opportune/actions/runs/51873693379. 다운로드 handoff는 메모리 검사.
- 동일 컨트롤러/브라우저 다운로드 동작을 내부 Docker 네트워크의 실제 Auth 및 PostgREST와 연결하는 격리 Chromium 시험을 추가. 제한된 테스트 프록시, 합성 이메일 인증, 메모리 세션 및 UI 로그아웃 시 초기화, 실제 JSON 파일 읽기, 지연 응답 계정 전환 차단. 운영 SDK, Google OAuth, 실제 iPad Safari 또는 배포된 사이트의 종단간 시험은 아님. 결과 확인 전 성공 표시 금지.

## 2026-12-26 실제 My Page 통합 후보
- Chromium 다운로드 종단간 시험 성공: https://github.com/intohappyquote-ai/opportune/actions/runs/51874100520. 실제 로컬 Auth/PostgREST, 합성 계정 2개, JSON 파일 및 계정전환/로그아웃 초기화 검증. 운영 OAuth 및 iPad Safari 미검증.
- 기존 web/account.mjs bootAccount의 명시적 격리 주입 옵션과 실제 index.html myPrivacyPanel 내부에 장착하는 held 모듈 추가. 기본 동작은 미장착, 운영 API/설정 없음. 같은 계정의 상태 재통지는 다운로드를 초기화하지 않고 계정/로그아웃 전환은 즉시 무효화. 기존 맞춤 삭제·탈퇴 안내 유지. 실제 My Page 마크업 일부와 실제 계정 부팅, 모의 SDK를 사용하는 브라우저 회귀시험 결과 확인 전 완료 표시 금지. DO_NOT_PACKAGE 유지.

## 2026-12-26 My Page 정책 확인 통합
- 마이페이지 다운로드 장착 및 기존 계정 회귀 8/8, 모바일 브라우저 검증 성공: https://github.com/intohappyquote-ai/opportune/actions/runs/51874570733.
- 실제 account.mjs 이벤트 경계에 격리 mountHeldPolicy 주입을 추가. 시험용 두 항목 확인 전 신규 공고 저장·프로필 및 기준일 수정 차단, 삭제 및 다운로드 유지. 혼합 저장/삭제 요청은 신규 저장만 제한. 기본 운영 호출에는 주입이 없고 동작 변경 없음. 서버 RLS가 실제 보안 경계이며 이 UI 제한은 직접 API 우회 방지 증거가 아니다.
- 기존 마이페이지 실제 개인정보 영역의 마크업 일부와 모의 SDK/전송을 사용해 회귀 실행. 실서비스 약관/개인정보 수집 근거, 연령 증명, 운영 관리자 감사 및 실제 마이페이지 전체 UI/운영 연동은 미승인. 배포 차단 유지. 새 시험 결과 확인 전 통과로 표시하지 않는다.

## 2026-12-26 My Page 약관 통합 회귀 수정
- CI 51875739120 실패: 기존 계정 8/8 및 다운로드 장착은 통과했으나 새 브라우저 시험에서 #myPrivacyPanel summary 선택자가 내부 시험용 약관/방침 펼침 메뉴까지 포함해 strict mode 위반. 새 회원 기능 통합 시험은 미완료.
- 직접 자식 summary로 범위를 좁히고 실제 sync 상태 이벤트의 ready/idle을 기다리는 방식으로 보강. 확인 기준일 갱신도 미확인 차단 및 확인 후 허용을 검사. 운영 코드·설정 변경 없음. 재실행 결과 확인 전 통과 표시 금지.

## 2026-12-26 전체 My Page 회귀
- 수정된 약관·다운로드 장착 CI 51876296436 성공(기존 계정 8/8, 두 브라우저 검증). https://github.com/intohappyquote-ai/opportune/actions/runs/51876296436
- 기존 index.html의 navigateAfterSave는 저장 이벤트 전 설정되므로 held 정책이 요청을 차단하면 후속 프로필 삭제/재조회 때 추천 화면 이동을 잘못 유발할 수 있는 소스상 위험 발견. 차단 이벤트로 이동 예약을 지우고 개인정보 관리 영역을 안내하도록 후보 수정. 전체 index.html, 해당 브랜치의 공공 데이터 스냅샷, 합성 SDK/정책/다운로드 전송의 브라우저 검증 추가. 시험에서 자동 부팅 한 줄과 스크립트 진입만 명시적 격리 주입으로 대체한다. 결과 확인 전 통과로 기록하지 않는다. 운영 설정/DB/인증/배포 및 새 서비스 변경 없음.

## 2026-12-26 전체 회원 UI 완료 및 실제 pgAudit 범위 실험
- 전체 index.html과 브랜치 공공데이터 스냅샷·가상 인증 통합 CI 51876836858 성공. 기존 계정 8/8, 마이페이지 2개 및 전체 화면 브라우저 시험. https://github.com/intohappyquote-ai/opportune/actions/runs/51876836858
- 별도 감사 저장소 도입 전 PostgreSQL 17 + 실제 pgAudit 패키지의 로컬 범위 확인을 추가. 직접 조회 및 rollback, relation/접속 역할/IP, shared role과 caller-selected application_name, 반환값 미포함 여부, parameter off에도 SQL 리터럴이 남는지, 일반 역할의 설정 변경 거절 및 superuser의 감사 비활성화 가능성을 시험한다. Docker 이미지와 PGDG 패키지의 정확한 설치 버전은 실행에서 확인하며 관리형 Supabase 버전/설정과 동일하다고 가정하지 않는다. 실행 결과 확인 전 통과 표시 금지.
- 문서 근거: https://github.com/pgaudit/pgaudit 및 https://access.crunchydata.com/documentation/pgaudit/17.0/ . 로컬 stderr 기록은 독립 장기 보존, 실제 관리자 귀속, 대상 회원 전체 식별, 기록 실패 시 접근 차단, 운영 Dashboard/API 범위의 증거가 아니다. 실제 회원자료/운영 DB/신규 서비스/비용/배포 변경 없음. 원래 공개 NO-GO와 DO_NOT_PACKAGE 유지.

## 2026-12-26 감사 결과 및 미승인 배포 차단 강화
- 실제 PostgreSQL 17/pgAudit 17.2 격리 시험 성공: https://github.com/intohappyquote-ai/opportune/actions/runs/51878491420. 일반 역할의 설정 변경 거절, 직접 조회/롤백 기록, SQL/관계/역할/접속지 기록 확인. 반환값 미기록, 공유 역할 귀속 한계, SQL 리터럴 잔존, superuser 우회 가능 확인. 관리형 Supabase(이전 화면 default_version 17.1), 독립 보존 및 실제 작업자 귀속 미검증. 감사 저장소 선택/비용/운영 변경 보류.
- 전체 UI 통합 이후 추가된 mountHeldExport/mountHeldPolicy/held-write-blocked 등 미승인 코드 식별자를 기존 정적 패키저 차단 목록에 추가. 브랜치 hold 표시가 누락되고 일부 파일만 반영되는 경우에도 시험용 UI/API가 패키지화되지 않도록 보강. 실제 후보 index.html/account.mjs 각각을 복사한 오프라인 시험, 인증 활성 설정에서도 SDK 다운로드 전 차단 및 기존 패키지 보존 검증 추가. 문자열 검사와 기존 hold는 방어 계층이며 임의 변조나 모든 배포 경로에 대한 완전한 보안 보증은 아니다. 운영 배포/병합 및 hold 제거 금지. 새 CI 확인 전 성공 표시 금지.

## 2026-12-26 운영 인수인계 및 권리 행사
- 배포 차단 강화 CI 51878760427 성공: 일반/최적화 모드 각 29개 통과. https://github.com/intohappyquote-ai/opportune/actions/runs/51878760427
- 기존 #18 상태 모델을 고정 재사용한 합성 권리 요청 triage 및 운영 인수인계 검토안 추가. 최초 시각·중복 검토·이벤트 이력·통지 실패·내부 목표 경보 검사. 운영 저장소/본인확인/메일/감사/법정 처리기한은 미검증. 새 시험 통과 전 완료 표시 금지.

## 2026-12-26 권리 요청 검증과 로그인 중 정책 개정 대응
- 권리 행사 기존 8개 및 신규 6개(일반/최적화 각) 통과: https://github.com/intohappyquote-ai/opportune/actions/runs/51879325305. 실제 권리 요청 처리/보존은 미승인.
- 기존 확인 후 서버 정책이 바뀌면 쓰기 실패가 일반 동기화 오류로 남아 자기 정보 삭제를 방해할 수 있는 후보 UX를 보완. held 정책에서 실패한 신규 쓰기에 한하여 동일 계정/세대의 정책 상태 재검증, 이전 확인이 더 이상 유효하지 않으면 최신 문서 준비 전 기존 문서 재확인 차단, 기존 읽기 복구 및 삭제/다운로드 유지. 자동 쓰기 재실행 없음. 정책이 유효하거나 재조회가 실패하면 일반 오류를 정책 개정으로 단정하지 않음. 실제 서버 RLS가 여전히 최종 경계. 전체 화면 합성 SDK 회귀 시험 결과 확인 전 완료 표시 금지. 운영 변경 없음.

## 2026-12-26 검색·추천 개선의 격리 통합
- 로그인 중 약관 변경 대응 및 전체 화면 CI 51879777783 성공: https://github.com/intohappyquote-ai/opportune/actions/runs/51879777783. 실제 서버 정책 배포와 법률 승인 아님.
- #25 기반 #28 최종 head 530ce57d78ba0c31043b4fed89158d06827f5ef0의 검색 코드 및 테스트 3개, #26 head 6b726aee132ac3f7bc4fa4cc2a81f9575155e1e8의 추천 코드 및 테스트 2개를 현재 held 브랜치로 정확한 blob 단위 반영. 기존 5개 blob은 현재 main cfdfa6680c9f79aba3b481d301ec929fa76fef59와 일치. 다른 PR의 workflow/외부 데이터/설정은 반영하지 않음. #28에 #25가 포함되어 중복 적용하지 않음. 통합 후보 검색 및 추천 단위 시험, 기존 모바일 화면·전체 회원 화면 및 약관 개정 회귀를 함께 실행 예정. 결과 확인 전 통과 표시 금지. main 병합, PR 종료, 운영 배포, 공개 가입, 비용 추가 및 DO_NOT_PACKAGE 제거 없음.

## 2026-12-26 외부 공고 검토 및 중복 검사의 격리 통합
- 검색·추천·회원 통합 CI 51880053361 성공: https://github.com/intohappyquote-ai/opportune/actions/runs/51880053361. 신규 검색/추천 단위 및 기존 계정, 모바일 브라우저, 전체 회원 화면 통과. 운영 배포 증거 아님.
- #23(7216df0a39e0eefe81e4e78fb9bc8dea5c280a73) 출처·라이선스 검증 코드/테스트 3개, #24(1faf6f32da12762987405c7d3e500df4b96de612) 중복 후보 및 검토 코드/테스트 3개, #27(16678f323828c3f08d8a517320a89c8c7f5a9c64) 패키지 시험 1개를 기존 파일 SHA와 출처 SHA를 확인해 통합. 실제 출처 레지스트리·승인 상태, 데이터, 자동 수집 workflow, 운영 설정 변경 없음. 새 공고 공개 또는 중복 삭제/그룹 승인 없음. 격리 오프라인 시험 결과 확인 전 통과 표기 금지. DO_NOT_PACKAGE 유지.

## 2026-12-26 외부 데이터 통합 결과와 공통 인덱스 배포 경계
- CI 51880294398 성공: 이용 조건 14, 중복 25(일반/최적화), 패키지 29(일반/최적화). https://github.com/intohappyquote-ai/opportune/actions/runs/51880294398
- 공통 build-unified-search.py CLI는 기존 K-Startup 전용 CLI와 달리 deploymentStatus를 검사하지 않았음. 메모리 내 메타데이터 검토와 파일 공개 생성 분리: CLI --publish에서 포함 출처마다 별도 배포 승인 확인, 빈 공개 결과 차단, 실패 시 기존 파일 보존 및 임시 파일 정리, 내부 모드의 publication 경로 출력 금지. 임시 합성 레지스트리로 정상/거절 검증, 실제 레지스트리는 변경하지 않는다. 모든 파일 경로/직접 배포를 통제하는 장치가 아니며 운영 패키저와 DO_NOT_PACKAGE 유지. 실제 Youth 이용 조건은 미확정, K-Startup deploymentStatus=pending 유지. 테스트 결과 확인 전 성공 표시 금지.
