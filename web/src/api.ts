// Mirrors src/plumbline/schema.py (the shared contract).
export type Code = "MATCH" | "SHORT" | "OVER" | "WRONG_LOCATION" | "NOT_APPROVED" | "SPEC_DEVIATION" | "CANNOT_MATCH";
export type Source = "photo" | "po" | "submittal" | "spec" | "drawing" | "ledger";
export interface Evidence { source: Source; ref: string; detail: string; role?: "observed" | "expected" | "derived" }
export interface Finding { code: Code; message: string; evidence: Evidence[] }
export interface ItemVerdict { tag: string | null; po_ref: string | null; status: Code; findings: Finding[]; confidence: number; needs_human: boolean; extraction_confidence?: number | null; match_score?: number | null }
export interface ActionDraft { kind: "HOLD_TAG" | "SHORTAGE_CLAIM" | "BACKORDER_REQUEST" | "RFI"; title: string; body: string; refs: string[] }
export interface CheckResult { check_id: string; room_id: string | null; verdicts: ItemVerdict[]; actions: ActionDraft[]; model: string; cost_usd: number; latency_ms: number }
export interface Room { room_id: string; name: string; level: string }
export interface Project { name: string; rooms: Room[] }

/** The server's access key (PLUMBLINE_API_KEY), typed once by the user and kept in this browser only. */
export const KEY_STORE = "plumbline-key";
export function saveKey(key: string) { try { localStorage.setItem(KEY_STORE, key); } catch { /* private mode: asked again next time */ } }
function auth(extra: Record<string, string> = {}): Record<string, string> {
  let key: string | null = null;
  try { key = localStorage.getItem(KEY_STORE); } catch { /* storage blocked */ }
  return key ? { ...extra, Authorization: `Bearer ${key}` } : extra;
}

/** The server wants an access key, or the one saved here is wrong. */
export class AuthError extends Error {}

async function json<T>(res: Response): Promise<T> {
  const body = await res.json().catch(() => ({}));
  if (res.status === 401) throw new AuthError(body.error ?? "Access key needed.");
  if (!res.ok) throw new Error(body.error ?? `The checker answered ${res.status}.`);
  return body as T;
}

export async function getProject(): Promise<Project> {
  return json(await fetch("/api/project", { headers: auth() }));
}

export async function check(images: { data: string; media_type: string }[], room_id: string | null): Promise<CheckResult> {
  let res: Response;
  try {
    res = await fetch("/api/check", { method: "POST", headers: auth({ "Content-Type": "application/json" }), body: JSON.stringify({ images, room_id }) });
  } catch {
    throw new Error("Lost the connection to the checker. Your photos are still here; check the link and try again.");
  }
  return json(res);
}

/** Shrink a phone photo to 1600 px on the long side as JPEG: fewer tokens, faster upload. */
export async function shrink(file: File): Promise<{ data: string; media_type: string; url: string }> {
  const bmp = await createImageBitmap(file);
  const scale = Math.min(1, 1600 / Math.max(bmp.width, bmp.height));
  const canvas = document.createElement("canvas");
  canvas.width = Math.round(bmp.width * scale);
  canvas.height = Math.round(bmp.height * scale);
  canvas.getContext("2d")!.drawImage(bmp, 0, 0, canvas.width, canvas.height);
  const url = canvas.toDataURL("image/jpeg", 0.85);
  return { data: url.split(",")[1], media_type: "image/jpeg", url };
}

export interface LedgerLine { po_ref: string; model: string; description: string; ordered: number; received: number; status: Code }

export async function getFlags(): Promise<ItemVerdict[]> {
  return json(await fetch("/api/flags", { headers: auth() }));
}

export async function getLedger(): Promise<LedgerLine[]> {
  return json(await fetch("/api/ledger", { headers: auth() }));
}

/** First 8 hex chars of SHA-256 of the uploaded bytes: the server's photo ref is IMG_<these>. Null where crypto.subtle is missing (plain http on a LAN). */
export async function photoRef(b64: string): Promise<string | null> {
  if (!crypto?.subtle) return null;
  const bytes = Uint8Array.from(atob(b64), (c) => c.charCodeAt(0));
  const hash = new Uint8Array(await crypto.subtle.digest("SHA-256", bytes));
  return "IMG_" + [...hash.slice(0, 4)].map((b) => b.toString(16).padStart(2, "0")).join("");
}

export interface StoredCheck extends CheckResult { at: string; worst: Code | null }

export async function getChecks(limit = 50): Promise<StoredCheck[]> {
  return json(await fetch(`/api/checks?limit=${limit}`, { headers: auth() }));
}
