# 가입 Hook 실제 계약 검토 (격리 개발)

공식 근거: https://supabase.com/docs/guides/auth/auth-hooks/before-user-created-hook (2026-12-24 확인).

- 신규 사용자 INSERT 전에 실행되며 metadata와 user 객체를 받는다. user는 아직 DB에 없다.
- metadata.name은 before-user-created이며 user.app_metadata.provider로 공급자를 구분할 수 있다. identities 배열의 존재만으로 검증된 Google subject가 전달된다고 단정할 수 없다.
- 성공은 빈 객체, 거절은 error.http_code와 message. 기존 fixture의 kind 및 trusted_fixture_subject는 실제 계약 필드가 아니다.
- user_metadata, 이메일 또는 공급자 이름만으로 초대 대상의 신원을 승인하지 않는다. 검증된 subject의 출처가 확인되지 않으면 거절한다.
- 실제 Auth 버전에서 Google 신규 가입, 기존 로그인, 계정 연결, 직접 가입, 위조 metadata, 빈 identities, 실패 후 재시도, 동시 가입 및 INSERT 실패 시 초대 상태를 격리 검증해야 한다.
- Hook과 계정 INSERT의 원자성은 문서만으로 확정하지 않는다. 실제 검증 전 초대 소비 및 운영 활성화 금지.
- 연령 자기 확인은 연령 증명이 아니다. 무료 비공개 베타 범위 유지.

CI 51549590858 성공: 가상 가입 승인 36개 테스트. 실제 Supabase 인증 통합을 입증하지 않는다. 운영 변경 없음.

## 공개 Auth 소스 추가 검토 (2026-12-24)

근거: https://github.com/supabase/auth/blob/master/internal/api/external.go 의 internalExternalProviderCallback 및 createAccountFromExternalIdentity. 공개 master와 관리형 운영 버전이 동일하다고 가정하지 않는다.

- 일반 OAuth callback에서 before-hook 호출 후 별도의 db.Transaction으로 계정 생성/연결을 수행한다. Hook에서 초대권을 즉시 소비하면 이후 INSERT 실패 시 초대권만 소진될 위험이 있다. Hook과 회원 생성의 원자성을 전제로 하지 않는다.
- 실제 계정 모델은 createAccountFromExternalIdentity에서 생성된다. Hook user.id와 실제 생성 ID의 일치 및 별도 인증 흐름과 Hook request UUID의 연결은 미입증 상태다.
- 링크 대상 또는 기본 Auth invite token 경로는 일반 before-hook 호출 분기를 지나지 않는다. 기존 로그인과 기타 계정 생성 경로의 별도 검증이 필요하다.
- https://supabase.com/docs/guides/auth/auth-hooks 의 Hook 자체 트랜잭션 설명은 전체 OAuth 가입과의 원자성을 보장하지 않는다.
- 현재 shape fixture의 FixtureBinding은 실제 신원 증명이 아니다. 운영 배포 NO-GO. 신뢰 가능한 subject 및 초대 예약/확정/실패 복구의 보안성을 입증하기 전 활성화 금지. 운영 환경과 기존 로그인은 변경하지 않는다.
