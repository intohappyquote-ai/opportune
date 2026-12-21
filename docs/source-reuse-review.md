# Source reuse review — 2026-12-21

This is a development decision log, not legal advice or blanket publication approval.

| Source | Official evidence | Decision |
| --- | --- | --- |
| K-Startup | [Public data catalog 15125364](https://www.data.go.kr/data/15125364/openapi.do) lists free use and no reuse restrictions. The announcement API base and current adapter match. | Prioritize for the first external publication integration. Minimal metadata development scope approved after the 113-record audit; production deployment and account scope remain pending. Raw records are still unverified. |
| On-tong Youth | [Public data catalog 15143273](https://www.data.go.kr/data/15143273/openapi.do) lists free use and no reuse restrictions. [Service terms](https://www.youthcenter.go.kr/cmnFooter/termsInfo) include commercial-use restrictions for posted material without prior consent. | Do not assume catalog metadata resolves service-specific terms or third-party rights. Confirm applicability to the approved policy API and production use before publishing. |
| GOV24 | Existing legacy service is already deployed. | Preserve the current site; do not treat this review as new permission for broader redistribution. |

## Publication checklist

- Confirm the exact API and scope of the issued approval, including production access.
- Review the fields to be published: prefer title, institution, factual dates, region, short factual summary and official link. Exclude unnecessary personal contact details, attachments, third-party content and raw payloads.
- Preserve source attribution and official links. Never present AI classification as an eligibility decision.
- Keep internal previews, caches and original external payloads out of public Git history and public Actions artifacts. A hash or derived label alone does not establish permission to redistribute.
- Only change reuseStatus after the applicable scope is established; test the publication index and user interface before production deployment.

No external data is newly published by this review.

## Implementation update

- The catalog for API 15125364 was rechecked on 2026-12-21: free, no reuse restrictions, real-time API, matching the current announcement collector.
- The live audit on [run 50793342583](https://github.com/intohappyquote-ai/opportune/actions/runs/50793342583) found 113 records, all passing the proposed metadata projection and date-range check.
- The registry now permits the minimal metadata projection as an internal development decision; this is not a legal determination or confirmation of the account's production approval.
- `scripts/build-kstartup-feed.py` creates an aggregate-only report by default. It writes `publication/kstartup.json` only if `--publish` is requested and the separate deployment status is approved. The audit workflow does not request publication.
- No production merge, raw data publication, or recurring deployment is enabled by this change. On-tong Youth remains blocked.
