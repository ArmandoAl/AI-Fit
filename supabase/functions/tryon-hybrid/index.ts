import {
  Backend,
  boundedBytes,
  createHandler,
  Job,
  MAX_IMAGE,
  RequestError,
  Sources,
  storagePath,
} from "./service.ts";

declare const EdgeRuntime: { waitUntil(work: Promise<void>): void };
const env = (name: string) => Deno.env.get(name) || "";
const url = env("SUPABASE_URL").replace(/\/$/, "");
const serviceKey = env("SUPABASE_SERVICE_ROLE_KEY");
const anon = env("SUPABASE_ANON_KEY");
const modalUrl = env("TRYON_MODAL_URL");
const userLimit = Number(env("TRYON_MONTHLY_USER_LIMIT"));
const globalLimit = Number(env("TRYON_MONTHLY_GLOBAL_LIMIT"));
const limit = (n: number, max: number) =>
  Number.isInteger(n) && n > 0 && n <= max;
const configured = env("TRYON_CLOUD_ENABLED") === "true" && !!serviceKey &&
  !!url && !!anon &&
  /^https:\/\/[^/]+\.modal\.run(?:\/[^?#]*)?$/.test(modalUrl) &&
  !!env("TRYON_MODAL_KEY") && !!env("TRYON_MODAL_SECRET") &&
  limit(userLimit, 1000) && limit(globalLimit, 10000);
const headers = {
  apikey: serviceKey,
  Authorization: "Bearer " + serviceKey,
  "Content-Type": "application/json",
};
type Row = Record<string, string>;
async function api<T = Row[]>(
  path: string,
  method = "GET",
  body?: unknown,
): Promise<T> {
  const r = await fetch(url + path, {
    method,
    headers,
    body: body === undefined ? undefined : JSON.stringify(body),
    signal: AbortSignal.timeout(15_000),
  });
  if (!r.ok) {
    const text = await r.text();
    if (text.includes("TRYON_QUOTA_EXCEEDED")) {
      throw new RequestError(429, "Monthly try-on quota reached");
    }
    if (text.includes("TRYON_NOT_FOUND")) {
      throw new RequestError(404, "Outfit or garment not found");
    }
    throw new Error("Storage or database unavailable");
  }
  return r.status === 204 ? undefined as T : await r.json() as T;
}
const q = (value: string) => encodeURIComponent(value);
function b64(bytes: Uint8Array): string {
  let s = "";
  for (let i = 0; i < bytes.length; i += 8192) {
    s += String.fromCharCode(...bytes.subarray(i, i + 8192));
  }
  return btoa(s);
}
function unb64(value: unknown): Uint8Array {
  if (
    typeof value !== "string" || !value ||
    value.length > Math.ceil(MAX_IMAGE / 3) * 4 ||
    !/^(?:[A-Za-z0-9+/]{4})*(?:[A-Za-z0-9+/]{2}==|[A-Za-z0-9+/]{3}=)?$/.test(
      value,
    )
  ) throw new Error("Invalid generated image");
  const b = Uint8Array.from(atob(value), (c) => c.charCodeAt(0));
  if (
    b.length > MAX_IMAGE || b.length < 45 ||
    b.slice(0, 8).join(",") !== "137,80,78,71,13,10,26,10"
  ) throw new Error("Invalid PNG");
  const view = new DataView(b.buffer, b.byteOffset, b.byteLength);
  if (
    view.getUint32(8) !== 13 ||
    String.fromCharCode(...b.slice(12, 16)) !== "IHDR" ||
    view.getUint32(16) < 1 || view.getUint32(20) < 1 ||
    view.getUint32(16) > 4096 || view.getUint32(20) > 4096 ||
    b.slice(-12).join(",") !== "0,0,0,0,73,69,78,68,174,66,96,130"
  ) throw new Error("Invalid PNG dimensions or structure");
  return b;
}
export const backend: Backend = {
  enabled: configured,
  async authenticate(token: string) {
    if (!url || !anon) {
      throw new RequestError(503, "Authentication unavailable");
    }
    const r = await fetch(url + "/auth/v1/user", {
      headers: { apikey: anon, Authorization: "Bearer " + token },
      signal: AbortSignal.timeout(10_000),
    });
    if (!r.ok) throw new RequestError(401, "Authentication required");
    const user = await r.json();
    return user.id;
  },
  async sources(
    user: string,
    outfit: string,
    garment: string,
  ): Promise<Sources> {
    const [looks, items, links, photos] = await Promise.all([
      api(
        "/rest/v1/outfits?id=eq." + q(outfit) + "&user_id=eq." + q(user) +
          "&select=id",
      ),
      api(
        "/rest/v1/wardrobe_items?id=eq." + q(garment) + "&user_id=eq." +
          q(user) + "&select=id,category,source_path,content_hash,updated_at",
      ),
      api(
        "/rest/v1/outfit_items?outfit_id=eq." + q(outfit) +
          "&wardrobe_item_id=eq." + q(garment) + "&select=outfit_id",
      ),
      api(
        "/rest/v1/user_photos?user_id=eq." + q(user) +
          "&kind=eq.body&order=position.asc,created_at.asc&limit=1&select=storage_path,content_hash",
      ),
    ]);
    if (looks.length !== 1 || items.length !== 1 || links.length !== 1) {
      throw new RequestError(404, "Outfit or garment not found");
    }
    const w = items[0], p = photos[0];
    const category: Record<string, string> = {
      top: "tops",
      bottom: "bottoms",
      "one-piece": "one-pieces",
      one_piece: "one-pieces",
    };
    if (!category[w.category]) {
      throw new RequestError(
        400,
        "Only a top, bottom or one-piece is supported",
      );
    }
    if (!p?.content_hash || !w.content_hash) {
      throw new RequestError(
        400,
        "A body photo and garment photo are required",
      );
    }
    return {
      personPath: storagePath(p.storage_path, user),
      garmentPath: storagePath(w.source_path, user),
      personHash: p.content_hash,
      garmentHash: w.content_hash,
      category: category[w.category],
      version: w.updated_at,
    };
  },
  async reserve(user, outfit, garment, fingerprint) {
    return await api<{ created: boolean; job: Job }>(
      "/rest/v1/rpc/reserve_tryon_job",
      "POST",
      {
        p_user_id: user,
        p_outfit_id: outfit,
        p_garment_item_id: garment,
        p_fingerprint: fingerprint,
        p_user_limit: userLimit,
        p_global_limit: globalLimit,
      },
    );
  },
  async get(user, id) {
    const rows = await api<Job[]>(
      "/rest/v1/tryon_jobs?id=eq." + q(id) + "&user_id=eq." + q(user) +
        "&select=*",
    );
    if (rows.length !== 1) throw new RequestError(404, "Job not found");
    return rows[0] as Job;
  },
  async update(id, status, path, error) {
    await api("/rest/v1/tryon_jobs?id=eq." + q(id), "PATCH", {
      status,
      result_path: path || null,
      error_code: error || null,
      updated_at: new Date().toISOString(),
    });
  },
  async download(path) {
    const r = await fetch(
      url + "/storage/v1/object/authenticated/user-media/" +
        path.split("/").map(q).join("/"),
      { headers, signal: AbortSignal.timeout(15_000) },
    );
    if (!r.ok) throw new Error("Photo unavailable");
    return await boundedBytes(r, MAX_IMAGE);
  },
  async infer(person, garment, category) {
    const r = await fetch(modalUrl, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "Modal-Key": env("TRYON_MODAL_KEY"),
        "Modal-Secret": env("TRYON_MODAL_SECRET"),
      },
      body: JSON.stringify({
        person_b64: b64(person),
        garment_b64: b64(garment),
        category,
        steps: 30,
        seed: 42,
        garment_photo_type: "model",
      }),
      signal: AbortSignal.timeout(95_000),
      redirect: "error",
    });
    if (!r.ok) throw new Error("Provider unavailable");
    const response = JSON.parse(
      new TextDecoder().decode(
        await boundedBytes(r, Math.ceil(MAX_IMAGE / 3) * 4 + 4096),
      ),
    );
    return unb64(response.image_png_b64);
  },
  async save(path, image) {
    const r = await fetch(
      url + "/storage/v1/object/generated/" + path.split("/").map(q).join("/"),
      {
        method: "POST",
        headers: {
          ...headers,
          "Content-Type": "image/png",
          "x-upsert": "false",
        },
        body: new Uint8Array(image),
        signal: AbortSignal.timeout(15_000),
      },
    );
    if (!r.ok) throw new Error("Result unavailable");
  },
  async sign(path) {
    const r = await api<{ signedURL: string }>(
      "/storage/v1/object/sign/generated/" + path.split("/").map(q).join("/"),
      "POST",
      { expiresIn: 300 },
    );
    return url + "/storage/v1" + r.signedURL;
  },
};
if (import.meta.main) {
  Deno.serve(createHandler(backend, (work) => EdgeRuntime.waitUntil(work)));
}
