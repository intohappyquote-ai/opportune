# 관리자 개인정보 접근기록 설계 검토 (2026-12-23)

내부 설계 문서. 구현, 법적 적합성 또는 출시 승인 아님. 현재 무료 비공개 베타 및 제한된 테스트 계정 상태 유지.

## 근거 및 현재 제약
- 개인정보의 안전성 확보조치 기준 제2조 및 제8조: 정보주체 본인 외 접속자의 식별자, 접속일시, 접속지 정보, 처리한 정보주체 정보, 수행업무 등을 기록하며 원칙적으로 1년 이상, 해당 법정 요건에서는 2년 이상 보관. 적용 범위·조건을 정식 출시 전에 검토하고 점검 주기·방법·사후조치 및 위변조·분실 방지 수단을 마련한다.
- Supabase 가격표: Free API/DB 로그 1일. 조직 Platform Audit Logs는 Team/Enterprise 제공. 계정 단위 Account Audit Logs는 조직 감사 기록과 별도이고 실제 개인정보 행 조회까지 확인되는지 미검증. Auth Audit Logs는 회원 인증 기록이므로 이 요건의 대체 수단이 아님.
- pgAudit은 지정 역할/객체의 SQL 접근을 기록할 수 있지만 기본적으로 반환 행을 기록하지 않고 로그 보존 및 관리자 식별에 한계가 있다. 광범위 SQL 로그는 개인정보 및 비밀값을 노출할 수 있으므로 무작정 활성화하지 않는다.
- https://www.law.go.kr/LSW/admRulLsInfoP.do?admRulSeq=2100000281400
- https://supabase.com/pricing
- https://supabase.com/docs/guides/security/platform-audit-logs
- https://supabase.com/docs/guides/database/extensions/pgaudit
- https://supabase.com/docs/guides/database/postgres/roles

## 접근 경로와 설계 후보
| 경로 | 후보 통제 | 검증 필요 |
| --- | --- | --- |
| 일반 회원 자신의 데이터 접근 | 기존 RLS, 본인 인증 | 정보주체 본인과 관리자/서비스 역할 분리 |
| 관리자 개인정보 조회·정정·삭제·다운로드 | 전용 서버 업무 API, 업무 전 인증·권한 확인, 업무 이벤트 기록, 실패 시 접근 차단 | 조회 결과 제공 전에 기록 성공 검증, 변경 및 기록의 트랜잭션/결과 정합성 |
| 삭제 Edge Function 등 서비스 역할 | 회원 자신의 요청과 운영자 대행 및 자동 작업 구분, 작업별 최소 권한 | 기존 삭제 제한 유지, 이벤트 누락 및 개인정보 과다 기록 방지 |
| Dashboard Users/Table/SQL Editor, 직접 DB 연결 및 Management API | 평시 개인정보 접근을 업무 경로로 제한하는 설계, 비상 접근에 별도 증적·권한·검토, pgAudit 및 계정 로그의 실제 포착 여부 조사 | Owner의 우회 경로를 자체 테이블로 통제할 수 있다고 단정하지 않음; 직접 SELECT/다운로드/실패 및 작업자 귀속의 누락 검증 |
| 지원업체 접근, 백업 복구 | 계약상 접근 기록 및 통지 범위 확인 | 공급자 역할·접근 국가·기록 및 복구 범위 확인 |

## 이벤트 최소 필드 후보
서버 생성 event_id, UTC timestamp, 인증된 actor 식별자 및 역할, 신뢰 가능한 접속지 정보, 대상 회원 식별자 또는 안전한 대상 목록 참조, 작업 종류, 업무 사유 코드, 결과 상태, correlation_id. 대상이 여러 명인 조회·다운로드도 대상 추적이 가능해야 한다. IP 및 식별자도 개인정보이므로 접근통제 및 별도 파기 근거 필요. 비밀번호, JWT, OAuth 코드, 이메일 본문, 원본 회원 정보, SQL 전체를 자체 감사 레코드에 넣지 않는다. 클라이언트가 임의 제출한 관리자 식별자나 IP를 신뢰하지 않는다.

## 저장과 무결성
- 회원용 공개 API에 노출하지 않는 별도 스키마 또는 저장소 후보. 일반 회원과 공개 키의 읽기/쓰기 차단, 전용 최소 권한 기록 경로, 조회·수정·삭제 권한 분리. 서비스 역할이 RLS를 우회한다는 점도 검증한다.
- 추가 전용 기록, 업무 기록 실패 시 개인정보 접근 차단, 관리자 임의 수정 검출 및 통제. 동일 DB의 Owner가 수정 가능한 로그나 해시 체인만으로 위변조 방지가 충분하다고 주장하지 않는다.
- 독립된 접근 제한 저장소에 암호화된 정기 보관·무결성 검증을 검토. 기존 무료 자원으로 안전한 보존·복구가 가능한지 확인한 뒤 구현한다. 공개 GitHub 저장소/Actions 로그에는 실제 회원 접근기록을 저장하지 않는다.
- 법정 보존기한을 충족하고 기간 종료 및 추가 법적 보존 필요성 소멸 후 파기. 월 1회 점검을 운영상 제안하며 실제 점검·다운로드 사유 확인·사고 대응 절차는 확정 필요.
- 모든 비용 및 무료 한도 검토 전 신규 저장소·유료 기능·수집 설정 변경 금지.

## 구현 전 점검 및 합격 기준
1. 운영 DB는 읽기 전용으로 pgAudit 설치 여부, 역할별 로깅 설정 및 접근 경로 목록만 확인. 회원 데이터, 키 또는 토큰 조회 금지.
2. 별도 테스트 환경 또는 합성 데이터로 허용/차단, 정상 조회/수정/삭제/다운로드, 관리자 귀속, 대상 추적, 로그 실패 시 차단을 시험.
3. Dashboard·SQL·직접 연결·서비스 역할 등 우회 접근이 누락되는지 검증. 불충분하면 관리 경로 변경/추가 수단 또는 플랜 검토. 무료 조건만으로 해결되지 않으면 운영자에게 선택지를 제시하고 출시 보류.
4. 독립 보관·무결성·복원·보존 종료 파기·접근기록 점검 검증. 실제 시행 가능한 운영 절차로 확정.

현재까지 조사 및 설계만 수행. Supabase/Cloudflare 설정, 회원 탈퇴 플래그, 운영 브랜치 또는 비용 변경 없음.

## 운영 DB 읽기 전용 점검 결과 (운영자 제공 SQL Editor 화면)
- pg_available_extensions: pgaudit 사용 가능 true, pg_extension 설치 여부 false.
- 현재 세션 pgaudit.log = none, pgaudit.role = 빈 값, log_connections = off, current_user = postgres.
- 해당 세션 및 확장 메타데이터 확인 결과이며 모든 역할/접속 경로의 설정을 검증한 것은 아님. 설치, 권한 변경, 로깅 활성화 없음.
- 다음: 확장 버전, preload 여부 및 pg_settings 설정 context 확인. 실제 회원 정보 조회 없이 진행. 장기 보존 및 관리자 직접 조회 감사 범위는 여전히 미검증.

### 2차 읽기 전용 점검 (운영자 제공 SQL Editor 화면)
- shared_preload_libraries에 pgaudit 포함, context=postmaster. 확장 설치 여부와 라이브러리 사전 로드는 구별한다. 첫 번째 SELECT의 버전 결과는 화면에 표시되지 않아 미확인.
- 현재 세션 pgaudit.log=none, pgaudit.log_parameter=off, pgaudit.log_relation=off, pgaudit.log_statement=on, pgaudit.role 빈 값 (각 context=superuser); log_connections=off (superuser-backend).
- Supabase 공식 pgAudit 문서는 역할 단위 설정을 안내하고 쿼리 결과 행은 기본적으로 기록하지 않으며 pgaudit.log_parameter 설정 변경은 지원하지 않는다고 명시한다. Dashboard SQL Editor는 postgres 역할로 실행되고 사용자 UUID 등 주석이 추가될 수 있으나 Table Editor/Auth Users 등 모든 직접 접근의 귀속과 대상 행 추적까지 증명하지 않는다.
- 다음 점검: 확장 버전과 관련 역할별 감사 설정을 한 결과로 읽기 전용 확인. 실제 회원 자료 조회, 확장 설치, 역할 변경, 감사 로그 활성화 없음. 무료 로그 장기 보존 및 우회 경로 검증 미완료.
- 근거: https://supabase.com/docs/guides/database/extensions/pgaudit ; https://supabase.com/kb/troubleshooting/tracking-postgres-role-activity-to-specific-dashboard-users-8d3715

### 3차 읽기 전용 점검 (운영자 제공 SQL Editor 화면)
- pgAudit default_version=17.1, installed_version=NULL. postgres, service_role, authenticator, supabase_auth_admin의 pg_roles.rolconfig에서 pgaudit.* 설정 없음. 데이터베이스별 설정이나 다른 역할의 설정까지 확인한 것은 아니다.
- 사전 환경 점검 3회 완료. 운영 DB의 확장 설치, 역할 변경, 로깅 변경은 수행하지 않았다.
- 다음 단계는 별도 테스트 환경의 합성 데이터로 감사 기록의 실제 포착 범위 및 설정 가능 여부 검증. 기존 Free 프로젝트와 분리된 실험 환경을 확보하기 전 운영 DB에 광범위한 감사를 활성화하지 않는다. SQL 로그는 조회된 행·대상 회원·실제 작업자 귀속을 항상 증명하지 않으며 장기 보존·위변조 방지·직접 접근 통제는 미검증이다. 무료 프로젝트 추가 가능 여부 및 비용을 확인한 뒤 생성 여부를 결정한다.
