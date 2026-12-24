# Audit lab exit review and production decision gate (2026-12-23)

Status: synthetic lab verified, production NO-GO. This document neither authorizes deployment nor determines legal compliance.

Evidence: PR #17 head e39b5299f050521b1e326779d665b73cf56537b0, CI https://github.com/intohappyquote-ai/opportune/actions/runs/51292308061 completed successfully; 41 PASS output groups (not 41 independent security guarantees). Covered fixture SQL audit, role isolation, start/finish recording, fault handling, archive integrity/recovery, retention review, restore quarantine, AES-GCM, and conflicting SQLite inserts/completion identity. Deliberate limitations remain: owner bypass, no independent trusted checkpoint/key custody, no production identity or coverage, no real storage/erasure. No production credentials or data were used.

## Storage alternatives — candidates, not selected infrastructure

| Candidate | Benefit | Blocker |
| --- | --- | --- |
| Existing Supabase Free only | no new subscription | API/database logs 1 day; same administrative trust domain; platform audit logs not available; insufficient by itself |
| Cloudflare R2 Standard | separate object storage with retention lock rules and bucket-scoped credentials | subscription checkout and metered overage; authorized configuration admin can remove lock rules; independent checkpoint/key custody, data location and processing terms not established; no proof of dashboard access capture |
| Operator-controlled encrypted offline backup | no new cloud subscription if existing suitable equipment | manual collection/availability, device loss, independent custody, recovery, retention and deletion must be tested; not a substitute for continuous access recording |
| Supabase Team/Enterprise audit tooling | platform audit event coverage and audit drains | paid plan, exact target/actor/row-level coverage and independent retention remain unverified; no approval |

R2 standard allowance: 10 GB-month storage, 1 million Class A and 10 million Class B operations per month. Shared account usage, billing rounding, growth, recovery tests and retries count; not a hard cost cap. Official pricing page also announces rate changes in 2027. Do not enable subscription, enter payment details, provision buckets or create tokens without explicit approval. Bucket lock is configurable retention protection, not irrevocable WORM against an account owner. A bucket-scoped object read/write token is not inherently append-only. Do not assume a separate service under the same sole operator creates independent custody.

Illustration only: 100 administrator operations/day, 2 events/operation, 2 KiB/event, 730 days gives roughly 0.30 GB decimal raw events (292,000 KiB), excluding envelopes, metadata, duplicates, copies, checkpoint and index overhead. One PUT per event yields ~6,000 writes per 30 days; actual workload and costs unknown. Prefer incremental immutable batches with defined maximum loss window and independently verified checkpoints; avoid repeatedly archiving full growing snapshots. Real records must never be written to public GitHub or Actions artifacts.

Official references checked 2026-12-23:
- https://supabase.com/pricing
- https://supabase.com/docs/guides/security/platform-audit-logs
- https://developers.cloudflare.com/r2/pricing/
- https://developers.cloudflare.com/r2/get-started/
- https://developers.cloudflare.com/r2/buckets/bucket-locks/
- https://developers.cloudflare.com/r2/api/tokens/

## Before selecting architecture or provisioning
- Obtain explicit operator approval of cost exposure, storage provider, data flow and key custody; no paid changes or new services automatically.
- Establish actual legal retention period and scope, cross-border processing notice, legal holds, deletion procedure, and monthly review; no assumption that fixture policy is approved.
- Inventory production access paths (Dashboard Users/Table/SQL, direct DB, service role, management API, support, backup). Verify human attribution, target identifiers, source, operations and failures; do not treat pgAudit statement logs as complete evidence.
- Design least privilege and independent recovery authority; define durable write acknowledgement before releasing data, checkpoint freshness, replay/duplicate handling, and failure reconciliation.
- Use only isolated synthetic tests initially. Verify actual access path coverage, retention rule changes, credential scope, tamper detection, key rotation, restore and irreversible expiry; document limits and no-go criteria.
- No merging, deployment, production settings changes, public registration or deletion activation without approval. Leave the deletion gate disabled.
- If zero-cost operation is mandatory and safe coverage cannot be demonstrated, keep private beta restricted; continue independent legal/user-rights work or other non-production tasks rather than claiming the audit issue is resolved.

## Next safe step
Review actual repository access paths and prepare a test matrix for a proposed production integration without secrets or member data. Await operator decision before introducing a new storage service or architecture. Existing prototype can remain draft for review.
