# Production personal-data access inventory and integration test matrix
2026-12-23. Read-only repository review. No production account, data, console, settings, or keys accessed. Not deployment approval.

## Reviewed revisions
- Main: 62b6cb0ecfc12471dae932ba0560c65ff9ec0e38 (frontend and migrations)
- PR #10, dev/account-release: 2374d2cc6410f871e3192284ebe7aacd1a177e31 (delete-account source; not merged into main). Historical operator-reported deployment v5 and disabled gate are not a fresh live configuration verification.
- PR #17 synthetic lab; no production integration. See production-readiness-review.md.

## Source inventory
| ID | Source/path | Principal, data and operations | Existing source control | Required evidence / audit boundary |
|---|---|---|---|---|
| P01 | web/account.mjs (refresh, signIn, signOut, bootAccount) | Member: Google OAuth, getSession, getUser; id/email displayed; PKCE, browser session, local sign-out | Verified getUser; generation changes clear UI; auth-test convenience gate, not security boundary | Verify Google provider restrictions, actual signup control and OAuth scopes. Ordinary self-auth is distinct from administrator access. No raw tokens in audit. Local sign-out does not imply every session revoked. |
| P02 | web/saved-sync.mjs; supabase/migrations/202612210001_saved_opportunities.sql | Member: paginated SELECT opportunity_id; INSERT and DELETE own user_id/opportunity_id | authenticated SELECT/INSERT/DELETE only, owner RLS; auth.users FK ON DELETE CASCADE; verify identity on read/write | Regression for other-user IDs, anonymous and stale sessions. Preserve self-service behavior; do not log all user searches as administrator access. Check actual deployed grants and policies separately. |
| P03 | web/account-profile.mjs; web/account-interests.mjs; supabase/migrations/202612220001_account_interests.sql and 202612220003_account_profile.sql | Member: read/upsert/delete account_interests (age, gender, income band, province/district, traits, interests, seen_through); older interests module present in source/package but active controller imports profile module | authenticated owner RLS; field allowlists; FK ON DELETE CASCADE; verify identity | Distinguish self settings deletion from whole account deletion. Check two accounts and partial updates. No duplicate raw profile content in audit. Presence of a file is not proof of runtime invocation. |
| P04 | web/account.mjs checkDeletionEligibility/deleteTestAccount; PR #10 supabase/functions/delete-account/handler.mjs, index.ts | Member-initiated request mediated by privileged server: verify JWT/user/claims, session RPC, CHECK_MY_ACCOUNT or DELETE_MY_ACCOUNT; hard delete auth user and cascade | Server flag + test UUID, authenticated non-anonymous identity, recent OAuth AMR, live session, no caller-supplied target; origin/method/body checks | Distinguish member initiator, service actor and any future manual administrator. Determine applicable recording scope; do not equate service role with human administrator. Preserve current gate; separate checks from mutations; record outcome uncertainty without retry. No new general deletion capability. |
| P05 | Supabase Dashboard Auth Users/Table Editor/SQL Editor | Human operator privileged SELECT/UPDATE/DELETE/export; actual usage not observed in this review | Supabase identity/role configuration external to source; postgres may bypass RLS | Unverified direct access. Verify actor, time, origin, subject list and action (including failed/rolled-back access) with synthetic fixture. Application API logs alone cannot cover this. |
| P06 | Supabase direct DB connections, Management API, service-role clients, provider support and backup restore | Privileged identities, automated jobs, provider operations | External settings and credentials not inspected | Inventory and test least privilege, attributable access, bypass and recovery. Restrict unused pathways where feasible only with approval. |
| P07 | scripts/package-static-site.py; wrangler.jsonc; static browser assets | Public opportunity feed and browser bundle; packaging validates public auth key format and explicitly allowlists included assets | No synthetic audit lab included in package allowlist | Regress package exclusion of audit prototypes/docs, credentials and private record artifacts; confirm actual deployment matches package. |
| P08 | Support mailbox and any manual downloads or copies | Operator may process personal-data requests outside the app | Separate operator process not verified | Define identity verification, restricted storage, records/retention/erasure and rights response; never copy real messages into public repo. |

RLS source policy is not proof of deployed database grants or comprehensive privileged access control. A review of repository paths cannot establish the absence of external scripts, service keys, provider tooling, or previously retained logs. Do not record raw tokens, names, email bodies, profile values or complete SQL text as routine audit payloads.

## Proposed integration acceptance matrix (not executed against production)
| Test | Fixture / action | Acceptance requirement | Status |
|---|---|---|---|
| T01 | Anonymous member requests private saved/profile tables | Denied, no data disclosure | Existing source RLS; live retest required |
| T02 | Two synthetic members request each other's saved/profile rows | Read/write/delete isolated; self operations still work | Existing member-isolation tests; integration retest required |
| T03 | Switch identity mid-read/write, stale session | Do not reveal previous account's data or operate as a different user | Integration retest required |
| T04 | Deletion disabled, wrong account, stale/revoked session, eligibility only | No destructive action; existing checks unchanged | Existing handler controls; live test not authorized |
| T05 | Authorized administrative read/update/delete/export of synthetic target | Durable pre-access record; verified operator + service actor + source + target(s) + action + timestamp, scoped reason; outcome linked; no raw payload | Lab only; production integration missing |
| T06 | Start-record storage unavailable or authorization invalid | Reject protected operation before accessing data; no fallback | Lab only |
| T07 | Operation committed but completion record fails or response lost | No success claim or automatic retry; durable pending/uncertain receipt and reconciliation | Lab only; durable idempotency/reconciliation not implemented |
| T08 | Direct DB/Dashboard/Management API read/export; rollback; elevated role | Either proven complete attribution/coverage or access prevented; if neither, release blocked | Unverified; known superuser bypass in lab |
| T09 | Multi-target export, denied attempt, automation and provider access | Distinguish operator/automation/provider, identify affected subjects safely, no unbounded raw payload | Not implemented |
| T10 | Archive encryption, immutable/checkpoint authority, old-backup recovery and disposal | Verify independent custody, latest checkpoint, permitted retention/hold inventory, restore isolation, expiry and no resurrection | Lab only; real independent store/erasure unavailable |
| T11 | Release packaging | Only approved browser files/data; no synthetic audit code, logs, actual member data, secrets or draft legal docs | Source allowlist reviewed; deployment retest required |
| T12 | External support request and manual export | Verified identity, minimum disclosure, response deadline, limited retention, documented privileged handling | Procedure pending |

## Implementation order and approval gate
1. Confirm actual access inventory and legal requirements; document unsupported paths explicitly.
2. Resolve architecture and cost/processing decision: independent retention store, scoped writer/reviewer/recovery roles, independently controlled checkpoint and key authority. No new resource creation or billing without approval.
3. Implement a trusted server boundary on a development branch with synthetic subjects only. Browser cannot write trusted audit events. Preserve public search, RLS and disabled general deletion.
4. Verify managed Supabase paths in an isolated authorized environment; do not run invasive or sensitive queries on production. If direct privileged paths remain uncontrolled, public release remains blocked.
5. Review privacy notices, operation/recovery/purge procedures and production test results. Obtain explicit approval before any main merge, deployment, new cloud service, permission changes, DB migrations, or account access.

Next safe independent work: review the rights-request handling workflow and signup age/consent design, or prepare a source-based test harness for P01–P04 without introducing a new architecture. No unapproved implementation on the production path.
