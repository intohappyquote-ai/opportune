# OPPORTUNE 국외 이전 및 보유기간 검토표

2026-12-26 · [개인정보처리방침 v4](privacy-policy-review-v4-ko.md) 보충 자료 · 내부 검토 전용

v4에 기록된 운영자 콘솔 관찰과 공급자의 공개 문서를 대조했다. 실제 계약본, 운영 로그, 백업 파일을 직접 열람하지 않았다. 공개 승인 상태를 변경하지 않는다.

## 데이터 흐름별 확인 결과

| 흐름 | 시점·방법 및 목적 | 위치·보유 기준 | 남은 확인 |
|---|---|---|---|
| Supabase Auth 및 DB | 로그인·저장 시 인증 정보와 회원별 저장 공고·맞춤 조건을 API로 처리 | 기존 콘솔 기록상 기본 DB는 일본 도쿄. 활성 회원 데이터는 탈퇴·목적 소멸 시 파기하는 운영 기준 | 인증·지원·로그별 국가와 재위탁, 일반 탈퇴 경로 및 잔존 사본 |
| Supabase 로그 | 인증 및 API·DB 사용 중 감사·운영 기록 생성 | Free 요금표상 인증 감사 로그 24시간, API·DB 로그 1일 | 외부 로그 저장과 선택적 DB 기록 구분. 기존 DB 기록, 별도 내보내기, 내부 보안 기록의 범위와 파기 일정 |
| Cloudflare | 사이트 요청을 전달하는 과정에서 IP 등 접속 정보 처리 가능 | 기존 콘솔 기록상 Workers Observability 비활성. 활성화 시 참고할 Workers 데이터셋 기본값은 7일 | 실제 로그 수집 경로, 네트워크·보안 기록의 처리 국가 및 기간. 비회원 요청과 검색어 포함 여부 |
| Google 로그인 | 로그인 시 Google 인증을 거쳐 Supabase로 계정 정보 전달. 화면상 이름·이메일·프로필 사진 안내 | Google 자체 보관 기준은 정보 유형에 따라 다름 | 최종 요청 권한, 각 당사자의 역할, 송수신 방향별 실제 이전 항목·국가 및 기간 |
| 업무용 메일 | 문의 수신·답변 시 발신 주소, 본문 및 첨부 처리 가능 | 일반 문의는 목적 달성 시 지체 없이 파기. 사유 기록 시에만 완료 후 최대 30일 | 메일 계약·처리 국가, 보낸편지함·휴지통·다운로드 사본 및 복구 기간. 권리 행사·분쟁 기록은 별도 검토 |

## 보유기간을 적용할 때의 구분

- [Supabase 요금표](https://supabase.com/pricing)와 [인증 감사 로그](https://supabase.com/docs/guides/auth/audit-logs) 기준으로 DB 추가 기록을 꺼도 외부 로그 저장 경로는 남는다. 플랜 표시 기간을 모든 사본의 파기 기한으로 약속하지 않는다.
- [Free 백업 안내](https://supabase.com/kb/faqs/platform/free-plan-backups)에 따르면 자동 일일 백업이 제공되지 않는다. 수동 내보내기 및 내부 복구 사본 유무는 별도 확인한다.
- [Supabase DPA](https://supabase.com/legal/customer-resources/data-processing-addendum) 6절은 프로젝트 메타데이터·시스템 로그·지원 기록 등의 리전 외 처리를 허용한다. 11.2절의 30일 삭제 기준은 프로젝트 삭제 또는 Supabase 고객 계정 삭제·종료 시 적용된다. 시스템 로그는 해당 사건 후 최대 365일, 법률상 더 긴 보존 의무는 별도 예외다. 개별 OPPORTUNE 회원 탈퇴에는 이 수치를 적용하지 않는다.
- [Cloudflare 데이터셋](https://developers.cloudflare.com/observability/logs/datasets/)과 [요금 안내](https://developers.cloudflare.com/observability/pricing/)의 Workers 기본 기간은 해당 데이터셋에 한정한다. [공개 DPA](https://www.cloudflare.com/cloudflare-customer-dpa/)의 계약 종료 또는 처리 필요성 소멸 기준은 실제 적용 계약을 대조한다.
- [Google 일반 보관 안내](https://policies.google.com/technologies/retention?hl=ko)만으로 로그인 기록이나 업무 메일의 삭제일을 산정할 수 없다. [문의 파기 절차](privacy-retention-operations-ko.md)는 합성 문의로 검증한다.

## 정식 문안 확정 전 확인표

[개인정보 보호법 제28조의8](https://www.law.go.kr/lsLinkCommonInfo.do?chrClsCd=010202&lsJoLnkSeq=1029334869)에 따라 각 흐름이 국외 제공·위탁·보관에 해당하는지, 어떤 이전 근거가 적용되는지 개별 검토한다. 계약 체결·이행에 필요한 위탁·보관 근거를 검토할 때는 필요성과 공개 또는 고지 요건을 함께 확인한다.

각 수령자별로 ① 이전 항목 ② 국가·시기·방법 ③ 법인명·연락처 ④ 목적·보유 및 이용 기간 ⑤ 거부 방법·절차·효과를 계약과 설정에 대조한다. 공급자 전체 소재지 목록을 실제 이전 국가로 옮기지 않는다. 확인 근거에는 문서 버전과 설정 확인일만 남기고 원본 회원 정보나 인증 토큰을 기록하지 않는다.

검토 상태는 [게시 점검표](beta-privacy-publication-gates.json)의 provider-transfers, guest-logs, retention-implementation 등 기존 보류 상태를 유지한다.
