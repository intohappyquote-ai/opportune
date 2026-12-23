# Synthetic pgAudit experiment

Runs only in disposable PostgreSQL 17 on a GitHub-hosted runner. No production credentials, Supabase connections, customer data, exposed ports or stored artifacts. Docker network is disabled for the database. The image build downloads public packages; the repository is public, and only synthetic values are printed.

The test checks SQL command capture (SELECT, UPDATE, COPY, DELETE), rollback logging, suppression of fixture field values, the gap across sessions when logging is only session-scoped, and database-role attribution. Row counts are enabled but not a replacement for identifying the affected individuals. Logging a statement does not prove it committed. Test uses upstream PostgreSQL, not managed Supabase or its actual dashboard role settings. No claims regarding admin identity, all access paths, durable retention, failure handling, legal compliance or production readiness. Follow-up: separate application audit event schema and transactional access gate, synthetic tests for privileges and fail-closed behavior; independently verify managed dashboard/SQL/backup access and retention.

Run: `bash tests/audit-lab/run.sh` on a Linux environment with Docker, Python 3 and network access for public package retrieval. Do not run this against production. GitHub public hosted runner usage is the selected test environment, not a paid Supabase upgrade.
