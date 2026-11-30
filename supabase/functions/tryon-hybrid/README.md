# Hybrid try-on backend (prepared, not deployed)

`create` accepts
`{ "action": "create", "outfitId": "UUID", "garmentItemId": "UUID" }`. `status`
accepts `{ "action": "status", "jobId": "UUID" }`. Both require an authenticated
user's Bearer token. Responses contain `jobId`, `status`, optional
`imageUrl`/`error`, and `isCacheHit`. The first version supports one top, bottom
or one-piece, **not a full outfit**. Unknown fields, including client URLs, user
IDs and regeneration variants, are rejected.

The backend verifies the user through Supabase Auth `getUser`'s HTTP endpoint
(it never trusts an unsigned JWT role), verifies outfit/garment ownership and
membership, and selects the user's first body photo. Paths must be
owner-prefixed objects in private `user-media`; arbitrary URLs are not fetched.
Source content hashes, version, paths, category and fixed pipeline settings
identify a reusable job. Signed URLs are created only for authorized reads,
expire after five minutes and are never persisted. Original `source_path` is
used with FASHN's `model` photo type; changing ingestion semantics or adding
flat-lay support must also update the fingerprint version.

Apply `20261130000000_tryon_jobs.sql` to the intended test environment before
enabling this Edge Function. The reservation RPC is service-role-only.
PostgreSQL takes a global transaction advisory lock before checking monthly
global/per-user limits and inserting the unique `(user_id, fingerprint)`
reservation. All attempts, including failed/uncertain ones, consume the monthly
call quota. Users cannot delete the audit ledger; deleting
outfits/prendas/profiles does not erase reservations. Account/data retention
cleanup requires a separate policy that preserves aggregate quota accounting.
These are **call limits**, not a guaranteed monetary cap.

A newly reserved job is launched once with `EdgeRuntime.waitUntil`; the request
returns 202 and the client polls status. Each outbound operation is bounded;
Modal inference has a 95-second HTTP deadline, redirects and retries are
disabled. Timeout/shutdown may mean an already charged inference: it is recorded
as `inference_uncertain`, and an interrupted job becomes failed on status
polling after four minutes. It is never restarted automatically. This favors
avoiding duplicate charges over automatic recovery. The background task is not a
durable external queue and does not extend the Edge worker's wall-clock limit.
Measure actual cold-start/inference time before enabling; if it cannot fit
safely, add a provider-side asynchronous job/callback flow first.

## Secrets/configuration names (server only)

Supabase's `SUPABASE_URL`, `SUPABASE_ANON_KEY`, `SUPABASE_SERVICE_ROLE_KEY`,
plus:

- `TRYON_CLOUD_ENABLED`: disabled unless exactly `true`.
- `TRYON_MODAL_URL`: authenticated endpoint ending in `.modal.run`, HTTPS only.
- `TRYON_MODAL_KEY`, `TRYON_MODAL_SECRET`: Modal proxy authentication
  credentials.
- `TRYON_MONTHLY_USER_LIMIT`: positive integer, at most 1000 calls/month/user.
- `TRYON_MONTHLY_GLOBAL_LIMIT`: positive integer, at most 10000 calls/month
  total.

Set deliberately low limits for a first authorized trial. Never put these values
in the mobile app, Git, logs or chat. Missing configuration returns HTTP 503 for
creates; existing jobs can still be read with authorized status requests. No old
provider is used as a fallback.

## Offline checks

With Deno 2 and Python/Pillow available:

```sh
deno check supabase/functions/tryon-hybrid/index.ts
deno test --allow-env supabase/functions/tryon-hybrid/
deno lint supabase/functions/tryon-hybrid/
python -m unittest discover -s labs/tryon/cloud -p 'test_*.py' -v
```

The controller tests use an in-memory backend; the adapter test runs the real
REST adapter with synthetic env and fetch stand-ins. It checks request filters,
RPC/body serialization, proxy credentials, auth rejection (including forged
service-role claims), private storage upload/signing, provider errors and
malformed outputs. No test calls real Supabase or Modal. These checks establish
local behavior, not live provider, network, billing or deployment compatibility.
The parent SQL integration check uses PGlite against the actual migration; a
deployed PostgreSQL contention trial remains separate from the single-process
mocks.

Official runtime constraints reviewed during implementation:
[Supabase background tasks](https://supabase.com/docs/guides/functions/background-tasks),
[Supabase worker timeouts](https://supabase.com/kb/troubleshooting/edge-functions-worker-timeouts-and-websocket-drops),
[Modal web request timeouts](https://modal.com/docs/guide/webhook-timeouts).
