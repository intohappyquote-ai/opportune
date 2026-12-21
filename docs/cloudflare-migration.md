# Cloudflare hosting migration — first static MVP

The existing GitHub Pages site remains unchanged. The Cloudflare project is not yet created or deployed.

## Free static hosting configuration

- Worker name: opportune
- Repository: intohappyquote-ai/opportune
- Production branch: main **after the hosting configuration is merged and reviewed**
- Root directory: repository root
- Build command: `python3 scripts/package-static-site.py --output dist`
- Deploy command: `npx wrangler@4 deploy`
- Static asset directory: dist (from wrangler.jsonc)
- No Worker script, paid bindings, custom domain purchase, or API keys required for the static site.
- Leave non-production previews disabled initially. Use Workers Free; do not enable paid plans.

The packager verifies snapshot identity, detail checksums, file count (20,000 maximum), individual asset size (25 MiB maximum), and an explicit asset allowlist. It intentionally excludes external publication data, raw test outputs, private AI state and Git internals. A successful build does not imply rights to distribute any additional data.

## Account setup

1. Sign in at https://dash.cloudflare.com/ and open Workers & Pages.
2. Create application, connect GitHub, and grant access only to the opportune repository.
3. Select the repository and enter the configuration above after the main branch contains the hosting configuration.
4. Check that Workers Free remains selected before saving and deploying.
5. Confirm the assigned workers.dev URL, search, saved management, profiles, detailed data, and update behavior. No DNS change is required to test the free subdomain.
6. Retain the original GitHub Pages site until the new site is verified. Existing localStorage is origin-specific: saved records, profiles and check dates do not automatically transfer to the new domain. Do not copy personal preferences to a public repository.

The Git integration can rebuild the static website after new main commits, including government snapshot updates. The initial release does not enable AI scheduled processing, notifications, authentication, or external data publication.

## References

- https://developers.cloudflare.com/workers/static-assets/billing-and-limitations/
- https://developers.cloudflare.com/workers/platform/limits/
- https://developers.cloudflare.com/workers/ci-cd/builds/
- https://developers.cloudflare.com/workers/ci-cd/builds/configuration/
- https://www.cloudflare.com/service-specific-terms-developer-platform/

Free-tier availability and acceptable-use terms may change. Confirm the current terms and account settings before commercial launch.
