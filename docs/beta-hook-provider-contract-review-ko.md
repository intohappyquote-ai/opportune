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
