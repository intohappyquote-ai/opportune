# Source reuse review — 2026-12-21

This is a development decision log, not legal advice or blanket publication approval.

| Source | Official evidence | Decision |
| --- | --- | --- |
| K-Startup | [Public data catalog 15125364](https://www.data.go.kr/data/15125364/openapi.do) lists free use and no reuse restrictions. The announcement API base and current adapter match. | Prioritize for the first external publication integration. Keep the existing unverified gate until field-level review and operational validation. |
| On-tong Youth | [Public data catalog 15143273](https://www.data.go.kr/data/15143273/openapi.do) lists free use and no reuse restrictions. [Service terms](https://www.youthcenter.go.kr/cmnFooter/termsInfo) include commercial-use restrictions for posted material without prior consent. | Do not assume catalog metadata resolves service-specific terms or third-party rights. Confirm applicability to the approved policy API and production use before publishing. |
| GOV24 | Existing legacy service is already deployed. | Preserve the current site; do not treat this review as new permission for broader redistribution. |

## Publication checklist

- Confirm the exact API and scope of the issued approval, including production access.
- Review the fields to be published: prefer title, institution, factual dates, region, short factual summary and official link. Exclude unnecessary personal contact details, attachments, third-party content and raw payloads.
- Preserve source attribution and official links. Never present AI classification as an eligibility decision.
- Keep internal previews, caches and original external payloads out of public Git history and public Actions artifacts. A hash or derived label alone does not establish permission to redistribute.
- Only change reuseStatus after the applicable scope is established; test the publication index and user interface before production deployment.

No external data is newly published by this review.
