import { corsHeaders } from "../_shared/cors.ts";

export class RequestError extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}
export type Job = {
  id: string;
  user_id: string;
  status: string;
  result_path?: string;
  error_code?: string;
  created_at: string;
};
export type Sources = {
  personPath: string;
  garmentPath: string;
  personHash: string;
  garmentHash: string;
  category: string;
  version: string;
};
export interface Backend {
  authenticate(token: string): Promise<string>;
  sources(user: string, outfit: string, garment: string): Promise<Sources>;
  reserve(
    user: string,
    outfit: string,
    garment: string,
    fingerprint: string,
  ): Promise<{ created: boolean; job: Job }>;
  get(user: string, job: string): Promise<Job>;
  update(
    job: string,
    status: string,
    path?: string,
    error?: string,
  ): Promise<void>;
  download(path: string): Promise<Uint8Array>;
  infer(
    person: Uint8Array,
    garment: Uint8Array,
    category: string,
  ): Promise<Uint8Array>;
  save(path: string, image: Uint8Array): Promise<void>;
  sign(path: string): Promise<string>;
  enabled: boolean;
}
const uuid =
  /^[0-9a-f]{8}-[0-9a-f]{4}-[1-5][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i;
export const MAX_IMAGE = 15 * 1024 * 1024;
export async function boundedBytes(
  response: Response,
  limit: number,
): Promise<Uint8Array> {
  if (Number(response.headers.get("content-length")) > limit) {
    throw new RequestError(413, "Image too large");
  }
  if (!response.body) throw new RequestError(400, "Empty response");
  const reader = response.body.getReader();
  const chunks: Uint8Array[] = [];
  let size = 0;
  try {
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      size += value.length;
      if (size > limit) throw new RequestError(413, "Input too large");
      chunks.push(value);
    }
  } finally {
    await reader.cancel();
    reader.releaseLock();
  }
  const bytes = new Uint8Array(size);
  let offset = 0;
  for (const c of chunks) {
    bytes.set(c, offset);
    offset += c.length;
  }
  return bytes;
}
export function storagePath(value: unknown, user: string): string {
  if (
    typeof value !== "string" || !value.startsWith(user + "/") ||
    value.split("/").some((p) => !p || p === "." || p === "..") ||
    /[%\\?#]/.test(value) || Array.from(value).some((c) => c.charCodeAt(0) < 32)
  ) {
    throw new RequestError(400, "Invalid media path");
  }
  return value;
}
export async function fingerprint(
  user: string,
  sources: Sources,
): Promise<string> {
  const bytes = new TextEncoder().encode(
    JSON.stringify([user, sources, "fashn-v1.5-7720683-pipeline1", 30, 42]),
  );
  return Array.from(
    new Uint8Array(await crypto.subtle.digest("SHA-256", bytes)),
    (b) => b.toString(16).padStart(2, "0"),
  ).join("");
}
export function createHandler(
  backend: Backend,
  waitUntil: (work: Promise<void>) => void,
) {
  const json = (body: unknown, status = 200) =>
    new Response(JSON.stringify(body), {
      status,
      headers: { ...corsHeaders, "Content-Type": "application/json" },
    });
  async function present(job: Job, cached = false) {
    // A dead worker is an uncertain result, never permission to charge again.
    const expired = ["pending", "running"].includes(job.status) &&
      Date.now() - Date.parse(job.created_at) > 240_000;
    if (expired) {
      await backend.update(job.id, "failed", undefined, "inference_uncertain");
      job = { ...job, status: "failed", error_code: "inference_uncertain" };
    }
    return {
      jobId: job.id,
      status: job.status,
      isCacheHit: cached,
      ...(job.status === "succeeded" && job.result_path
        ? { imageUrl: await backend.sign(job.result_path) }
        : {}),
      ...(job.error_code ? { error: job.error_code } : {}),
    };
  }
  async function run(job: Job, sources: Sources) {
    try {
      await backend.update(job.id, "running");
      const [person, garment] = await Promise.all([
        backend.download(sources.personPath),
        backend.download(sources.garmentPath),
      ]);
      const image = await backend.infer(person, garment, sources.category);
      const path = job.user_id + "/hybrid/" + job.id + ".png";
      await backend.save(path, image);
      await backend.update(job.id, "succeeded", path);
    } catch {
      await backend.update(job.id, "failed", undefined, "inference_uncertain")
        .catch(() => {});
    }
  }
  return async (req: Request): Promise<Response> => {
    if (req.method === "OPTIONS") return json({});
    try {
      if (req.method !== "POST") throw new RequestError(405, "POST required");
      const auth = req.headers.get("authorization");
      if (!auth?.startsWith("Bearer ") || auth.length > 8192) {
        throw new RequestError(401, "Authentication required");
      }
      const user = await backend.authenticate(auth.slice(7));
      if (!uuid.test(user)) {
        throw new RequestError(401, "Authentication required");
      }
      let body: Record<string, unknown>;
      try {
        body = JSON.parse(
          new TextDecoder().decode(
            await boundedBytes(
              new Response(req.body, { headers: req.headers }),
              4096,
            ),
          ),
        );
      } catch (e) {
        if (e instanceof RequestError) throw e;
        throw new RequestError(400, "Invalid JSON");
      }
      if (!body || typeof body !== "object" || Array.isArray(body)) {
        throw new RequestError(400, "Invalid request");
      }
      if (body.action === "status") {
        if (
          Object.keys(body).some((k) => !["action", "jobId"].includes(k)) ||
          typeof body.jobId !== "string" || !uuid.test(body.jobId)
        ) throw new RequestError(400, "Invalid job");
        return json(await present(await backend.get(user, body.jobId)));
      }
      if (
        body.action !== "create" || Object.keys(body).some((k) =>
          !["action", "outfitId", "garmentItemId"].includes(k)
        ) ||
        typeof body.outfitId !== "string" || !uuid.test(body.outfitId) ||
        typeof body.garmentItemId !== "string" || !uuid.test(body.garmentItemId)
      ) {
        throw new RequestError(
          400,
          "Select one outfit and one supported garment",
        );
      }
      if (!backend.enabled) {
        throw new RequestError(503, "Cloud try-on is not enabled");
      }
      const sources = await backend.sources(
        user,
        body.outfitId,
        body.garmentItemId,
      );
      storagePath(sources.personPath, user);
      storagePath(sources.garmentPath, user);
      const reservation = await backend.reserve(
        user,
        body.outfitId,
        body.garmentItemId,
        await fingerprint(user, sources),
      );
      if (reservation.created) {
        waitUntil(run(reservation.job, sources));
      }
      return json(
        await present(reservation.job, !reservation.created),
        reservation.created ? 202 : 200,
      );
    } catch (e) {
      return json({
        error: e instanceof RequestError ? e.message : "Try-on unavailable",
      }, e instanceof RequestError ? e.status : 503);
    }
  };
}
