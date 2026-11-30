import { createHandler } from "./service.ts";
const user = "11111111-1111-4111-8111-111111111111",
  outfit = "22222222-2222-4222-8222-222222222222",
  garment = "33333333-3333-4333-8333-333333333333",
  id = "44444444-4444-4444-8444-444444444444";
const assert = (ok: unknown) => {
  if (!ok) throw new Error("HTTP adapter contract mismatch");
};
Deno.test("real REST adapter serializes auth, owner queries, RPC, Modal auth and private storage against fetch stand-ins", async () => {
  const env = {
    SUPABASE_URL: "https://supabase.test",
    SUPABASE_SERVICE_ROLE_KEY: "synthetic-service-key",
    SUPABASE_ANON_KEY: "synthetic-anon",
    TRYON_MODAL_URL: "https://synthetic.modal.run",
    TRYON_MODAL_KEY: "synthetic-key",
    TRYON_MODAL_SECRET: "synthetic-secret",
    TRYON_MONTHLY_USER_LIMIT: "2",
    TRYON_MONTHLY_GLOBAL_LIMIT: "3",
    TRYON_CLOUD_ENABLED: "true",
  };
  const old = Object.fromEntries(
    Object.keys(env).map((k) => [k, Deno.env.get(k)]),
  );
  for (const [k, v] of Object.entries(env)) Deno.env.set(k, v);
  const originalFetch = globalThis.fetch;
  let providerCalls = 0;
  let authDenied = false;
  let quota = false;
  let providerFails = false;
  let stored = false;
  const job = {
    id,
    user_id: user,
    status: "pending",
    created_at: new Date().toISOString(),
    result_path: null as string | null,
    error_code: null as string | null,
  };
  const png = Uint8Array.from(
    atob(
      "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAIAAACQd1PeAAAADElEQVR4nGP4z8AAAAMBAQDJ/pLvAAAAAElFTkSuQmCC",
    ),
    (c) => c.charCodeAt(0),
  );
  let output = btoa(String.fromCharCode(...png));
  let missingLink = false;
  let category = "top";
  const json = (x: unknown, status = 200) =>
    new Response(JSON.stringify(x), {
      status,
      headers: { "Content-Type": "application/json" },
    });
  globalThis.fetch = (input, init) => {
    const address = String(input), headers = new Headers(init?.headers);
    if (address === "https://supabase.test/auth/v1/user") {
      assert(headers.get("authorization")?.startsWith("Bearer "));
      return Promise.resolve(
        json(authDenied ? {} : { id: user }, authDenied ? 401 : 200),
      );
    }
    if (address.startsWith("https://supabase.test/")) {
      assert(headers.get("authorization") === "Bearer synthetic-service-key");
    }
    if (address.includes("/rest/v1/outfits?")) {
      assert(address.includes("user_id=eq." + user));
      return Promise.resolve(json([{ id: outfit }]));
    }
    if (address.includes("/rest/v1/wardrobe_items?")) {
      assert(address.includes("user_id=eq." + user));
      return Promise.resolve(
        json([{
          id: garment,
          category,
          source_path: user + "/top.png",
          content_hash: "g1",
          updated_at: "v1",
        }]),
      );
    }
    if (address.includes("/rest/v1/outfit_items?")) {
      return Promise.resolve(json(missingLink ? [] : [{ outfit_id: outfit }]));
    }
    if (address.includes("/rest/v1/user_photos?")) {
      return Promise.resolve(
        json([{ storage_path: user + "/body.png", content_hash: "p1" }]),
      );
    }
    if (address.endsWith("/rest/v1/rpc/reserve_tryon_job")) {
      const b = JSON.parse(String(init?.body));
      assert(
        b.p_user_id === user && b.p_user_limit === 2 &&
          b.p_global_limit === 3 && b.p_fingerprint.length === 64,
      );
      return Promise.resolve(
        quota
          ? json({ message: "TRYON_QUOTA_EXCEEDED" }, 400)
          : json({ created: true, job }),
      );
    }
    if (address.includes("/rest/v1/tryon_jobs?")) {
      if (init?.method === "PATCH") {
        Object.assign(job, JSON.parse(String(init.body)));
        return Promise.resolve(new Response(null, { status: 204 }));
      }
      assert(address.includes("user_id=eq." + user));
      return Promise.resolve(json([job]));
    }
    if (address.includes("/storage/v1/object/authenticated/user-media/")) {
      return Promise.resolve(new Response(png));
    }
    if (address === "https://synthetic.modal.run") {
      assert(
        headers.get("Modal-Key") === "synthetic-key" &&
          headers.get("Modal-Secret") === "synthetic-secret",
      );
      const b = JSON.parse(String(init?.body));
      assert(
        ["tops", "one-pieces"].includes(b.category) && b.steps === 30 &&
          typeof b.person_b64 === "string" && b.garment_photo_type === "model",
      );
      providerCalls++;
      return Promise.resolve(
        providerFails
          ? json({ error: "upstream private details" }, 500)
          : json({ image_png_b64: output }),
      );
    }
    if (address.includes("/storage/v1/object/sign/generated/")) {
      return Promise.resolve(
        json({
          signedURL: "/object/sign/generated/" + user + "/hybrid/" + id +
            ".png?token=synthetic",
        }),
      );
    }
    if (address.includes("/storage/v1/object/generated/")) {
      assert(
        init?.method === "POST" && headers.get("Content-Type") === "image/png",
      );
      stored = true;
      return Promise.resolve(json({ Key: "generated" }));
    }
    throw new Error("Unexpected HTTP dependency request");
  };
  try {
    const { backend } = await import("./index.ts?adapter-test");
    const work: Promise<void>[] = [];
    const handler = createHandler(backend, (p) => work.push(p));
    const req = (body: unknown) =>
      new Request("https://function.test", {
        method: "POST",
        headers: { Authorization: "Bearer caller" },
        body: JSON.stringify(body),
      });
    const create = {
      action: "create",
      outfitId: outfit,
      garmentItemId: garment,
    };
    assert((await handler(req(create))).status === 202);
    await Promise.all(work);
    assert(providerCalls === 1 && stored && job.status === "succeeded");
    const status = await (await handler(req({ action: "status", jobId: id })))
      .json();
    assert(
      status.imageUrl.startsWith(
        "https://supabase.test/storage/v1/object/sign/generated/",
      ),
    );
    missingLink = true;
    assert((await handler(req(create))).status === 404);
    missingLink = false;
    category = "one_piece";
    assert(
      (await backend.sources(user, outfit, garment)).category === "one-pieces",
    );
    category = "top";
    Deno.env.delete("TRYON_CLOUD_ENABLED");
    const disabled = await import("./index.ts?disabled-test");
    assert(!disabled.backend.enabled);
    Deno.env.set("TRYON_CLOUD_ENABLED", "true");
    for (
      const corrupt of [
        "!!!!",
        btoa(String.fromCharCode(137, 80, 78, 71, 13, 10, 26, 10)),
        btoa("not a PNG"),
      ]
    ) {
      output = corrupt;
      let rejected = false;
      try {
        await backend.infer(png, png, "tops");
      } catch {
        rejected = true;
      }
      assert(rejected);
    }
    output = btoa(String.fromCharCode(...png));
    const beforeFailures = providerCalls;
    authDenied = true;
    let forgedRejected = false;
    try {
      await backend.authenticate(
        "header." + btoa(JSON.stringify({ role: "service_role", sub: user })) +
          ".unsigned",
      );
    } catch {
      forgedRejected = true;
    }
    assert(forgedRejected);

    assert((await handler(req(create))).status === 401);
    authDenied = false;
    quota = true;
    assert((await handler(req(create))).status === 429);
    quota = false;
    assert(providerCalls === beforeFailures);
    providerFails = true;
    await handler(req(create));
    await Promise.all(work);
    assert(
      job.status === "failed" && job.error_code === "inference_uncertain" &&
        providerCalls === beforeFailures + 1,
    );
  } finally {
    globalThis.fetch = originalFetch;
    for (const [k, v] of Object.entries(old)) {
      if (v === undefined) Deno.env.delete(k);
      else Deno.env.set(k, v);
    }
  }
});
