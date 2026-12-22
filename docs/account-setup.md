# Account authentication (opt-in Google test before general release)

1. Create a Supabase project on the Free plan; use a strong database password and keep it private.
2. Review and apply the migration in supabase/migrations/202612210001_saved_opportunities.sql to that project only. Check RLS with two distinct test accounts. The schema is prepared for future saved-opportunity sync; the current UI does not write to it.
3. Create a Google OAuth web application in Google Cloud Console. Configure its authorized redirect URI to the exact callback URL shown in the Supabase Google provider settings. Enter the Google client ID and secret in Supabase, not in GitHub or chat.
4. In Supabase Auth URL Configuration, use https://opportune.handong0928.workers.dev as Site URL and allow the exact app redirect. The frontend uses the root URL with #profile; allow the root URL and test callback behavior before release.
5. Use only the project URL and sb_publishable_ key in web/auth-config.json. Do not use a secret key, service_role key, database password, or Google client secret.
6. A configured test build exposes the login controls only after visiting https://opportune.handong0928.workers.dev/?auth-test=1#profile in the same browser tab. This is a UI convenience gate, not access control. Keep Google OAuth in Testing and restrict the test-user allowlist. Before general release review actual RLS with two accounts, test sign-in/out and rejected redirects, prepare the privacy notice, terms and account deletion procedure, and verify data retention. Disable other signup providers that are not required.
7. The packager copies the pinned Supabase browser SDK from npm only when auth is enabled. No external CDN scripts are loaded by the browser. Test the actual enabled build and verify the SDK provenance and package integrity. Never publish the secret key. The browser account panel does not yet synchronize any local data.

Local preferences and saved opportunities remain on-device in this version. No automatic data transfer or account-level sync is implemented. User identity is obtained via Supabase Auth; the browser must not be treated as an authorization boundary.

References:
- https://supabase.com/docs/guides/auth/social-sign-in/auth-google
- https://supabase.com/docs/guides/auth/redirect-urls
- https://supabase.com/docs/guides/database/postgres/row-level-security
- https://supabase.com/docs/guides/getting-started/api-keys
