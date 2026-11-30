// In-memory adapters retain the asynchronous backend interface without network.
// deno-lint-ignore-file require-await
import {
  Backend,
  boundedBytes,
  createHandler,
  fingerprint,
  Job,
  RequestError,
  Sources,
  storagePath,
} from "./service.ts";
const user = "11111111-1111-4111-8111-111111111111",
  outfit = "22222222-2222-4222-8222-222222222222",
  garment = "33333333-3333-4333-8333-333333333333",
  id = "44444444-4444-4444-8444-444444444444";
const assert = (condition: unknown, message = "assertion failed") => {
  if (!condition) throw new Error(message);
};
const request = (body: unknown, auth = true) =>
  new Request("https://local.test", {
    method: "POST",
    headers: {
      ...(auth ? { Authorization: "Bearer test" } : {}),
      "Content-Type": "application/json",
    },
    body: JSON.stringify(body),
  });
function fixture() {
  const jobs = new Map<string, Job>();
  const work: Promise<void>[] = [];
  let calls = 0;
  let reservations = 0;
  let fail = false;
  let denied = false;
  let quota = false;
  const sources: Sources = {
    personPath: user + "/body.png",
    garmentPath: user + "/top.png",
    personHash: "body1",
    garmentHash: "top1",
    category: "tops",
    version: "v1",
  };
  const backend: Backend = {
    enabled: true,
    async authenticate(token) {
      if (token !== "test") throw new RequestError(401, "No");
      return user;
    },
    async sources() {
      if (denied) throw new RequestError(404, "Not found");
      return { ...sources };
    },
    async reserve(owner, _o, _g, key) {
      const existing = jobs.get(key);
      if (existing) return { created: false, job: { ...existing } };
      if (quota) throw new RequestError(429, "Quota");
      reservations++;
      const job = {
        id,
        user_id: owner,
        status: "pending",
        created_at: new Date().toISOString(),
      };
      jobs.set(key, job);
      return { created: true, job: { ...job } };
    },
    async get(owner, jobId) {
      const job = [...jobs.values()].find((j) =>
        j.id === jobId && j.user_id === owner
      );
      if (!job) throw new RequestError(404, "Missing");
      return { ...job };
    },
    async update(jobId, status, result_path, error_code) {
      const j = [...jobs.values()].find((j) => j.id === jobId);
      if (j) Object.assign(j, { status, result_path, error_code });
    },
    async download() {
      return new Uint8Array([1, 2]);
    },
    async infer() {
      calls++;
      if (fail) throw new Error("timeout with token and secret");
      return new Uint8Array([137, 80, 78, 71]);
    },
    async save() {},
    async sign(path) {
      return "https://storage.test/" + path + "?renewed";
    },
  };
  const handler = createHandler(backend, (p) => {
    work.push(p);
  });
  return {
    backend,
    handler,
    jobs,
    work,
    sources,
    calls: () => calls,
    reservations: () => reservations,
    fail: () => {
      fail = true;
    },
    deny: () => {
      denied = true;
    },
    quota: () => {
      quota = true;
    },
  };
}
const create = { action: "create", outfitId: outfit, garmentItemId: garment };
Deno.test("authentication and malformed schemas never reserve or infer", async () => {
  const f = fixture();
  assert((await f.handler(request(create, false))).status === 401);
  for (
    const body of [
      null,
      [],
      { ...create, userId: user },
      { ...create, variant: true },
      { ...create, garmentItemId: "bad" },
      { action: "status", jobId: "bad" },
    ]
  ) assert((await f.handler(request(body))).status === 400);
  assert(f.calls() === 0 && f.reservations() === 0);
});
Deno.test("cloud disabled and ownership failures do not consume quota", async () => {
  const f = fixture();
  f.backend.enabled = false;
  assert((await f.handler(request(create))).status === 503);
  f.backend.enabled = true;
  f.deny();
  assert((await f.handler(request(create))).status === 404);
  assert(f.calls() === 0 && f.reservations() === 0);
});
Deno.test("concurrent identical requests reserve once, successful output is reused and freshly signed", async () => {
  const f = fixture();
  const responses = await Promise.all(
    Array.from({ length: 8 }, () => f.handler(request(create))),
  );
  assert(responses.every((r) => [200, 202].includes(r.status)));
  await Promise.all(f.work);
  assert(f.calls() === 1 && f.reservations() === 1);
  const r = await (await f.handler(request(create))).json();
  assert(
    r.status === "succeeded" && r.isCacheHit && r.imageUrl.includes("?renewed"),
  );
  assert(f.calls() === 1);
});
Deno.test("uncertain timeout stays failed and is never retried automatically", async () => {
  const f = fixture();
  f.fail();
  await f.handler(request(create));
  await Promise.all(f.work);
  const r = await (await f.handler(request(create))).json();
  assert(r.status === "failed" && r.error === "inference_uncertain");
  assert(!JSON.stringify(r).includes("token"));
  assert(f.calls() === 1);
});
Deno.test("status rejects missing foreign job and reports interrupted worker without rerun", async () => {
  const f = fixture();
  assert(
    (await f.handler(request({ action: "status", jobId: id }))).status === 404,
  );
  await f.handler(request(create));
  await Promise.all(f.work);
  const j = [...f.jobs.values()][0];
  j.status = "running";
  j.created_at = new Date(Date.now() - 300_000).toISOString();
  const r = await (await f.handler(request({ action: "status", jobId: id })))
    .json();
  assert(r.status === "failed" && r.error === "inference_uncertain");
  assert(f.calls() === 1);
});
Deno.test("quota failures and bad media ownership never infer", async () => {
  const f = fixture();
  f.quota();
  assert((await f.handler(request(create))).status === 429);
  assert(f.calls() === 0);
  const g = fixture();
  g.sources.personPath = "someone-else/body.png";
  assert((await g.handler(request(create))).status === 400);
  assert(g.reservations() === 0);
});
Deno.test("content changes invalidate hash; path validation rejects traversal, URLs and signed-query inputs", async () => {
  const f = fixture();
  const a = await fingerprint(user, f.sources);
  assert(a.length === 64);
  assert(a !== await fingerprint(user, { ...f.sources, garmentHash: "v2" }));
  assert(storagePath(user + "/valid.png", user) === user + "/valid.png");
  for (
    const path of [
      user + "/../x",
      user + "/%2e%2e/x",
      "https://host/" + user + "/x",
      user + "/x?token=bad",
    ]
  ) {
    let rejected = false;
    try {
      storagePath(path, user);
    } catch {
      rejected = true;
    }
    assert(rejected);
  }
});
Deno.test("stream cap applies without trusting content-length", async () => {
  let rejected = false;
  try {
    await boundedBytes(new Response(new Uint8Array(20)), 10);
  } catch (e) {
    rejected = e instanceof RequestError && e.status === 413;
  }
  assert(rejected);
  assert(
    (await boundedBytes(new Response(new Uint8Array(5)), 10)).length === 5,
  );
});
