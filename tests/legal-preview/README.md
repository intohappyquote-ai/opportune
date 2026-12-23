# Review-only legal preview
Run from the repository root on this draft branch:

```sh
python3 tests/legal-preview/render_preview.py --output /tmp/opportune-legal-preview.html
python3 tests/legal-preview/preview_test.py
```

Open the generated file locally. It preserves the two current draft documents, including unresolved items and source references as visible text, and displays a draft warning and source hashes. Layout follows the existing main site's green palette and mobile-friendly typography. The generated file is deliberately not committed, hosted, or added to the production package. This repository is public; "review-only" means unpublished as an operative service policy, not confidential storage. No external assets, consent collection, signup, analytics, network calls or live user data. Source hash is traceability, not approval or authenticity proof. The Markdown subset is deliberately limited; future format changes require tests.

Handoff 2026-12-23: PR #20 CI 51313656440 confirms 12 consent and 13 history tests passed. PR #16 now contains this preview; verify latest CI. Next safe work: integrated synthetic acceptance checks, especially consent replay/version rollback and signup-approval binding, and update the release blockers; actual policy wording, legal basis, provider contracts, age proof, independent audit storage and production deployment remain unapproved. Read latest PRs and commits before writing. Do not merge or deploy.
