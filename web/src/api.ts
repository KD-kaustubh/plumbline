// Mirrors src/plumbline/schema.py (the shared contract).
export type Code = "MATCH" | "SHORT" | "OVER" | "WRONG_LOCATION" | "NOT_APPROVED" | "SPEC_DEVIATION" | "CANNOT_MATCH";
export type Source = "photo" | "po" | "submittal" | "spec" | "drawing" | "ledger";
export interface Evidence { source: Source; ref: string; detail: string }
export interface Finding { code: Code; message: string; evidence: Evidence[] }
export interface ItemVerdict { tag: string | null; po_ref: string | null; status: Code; findings: Finding[]; confidence: number; needs_human: boolean }
export interface ActionDraft { kind: "HOLD_TAG" | "SHORTAGE_CLAIM" | "BACKORDER_REQUEST" | "RFI"; title: string; body: string; refs: string[] }
export interface CheckResult { check_id: string; room_id: string | null; verdicts: ItemVerdict[]; actions: ActionDraft[]; model: string; cost_usd: number; latency_ms: number }
export interface Room { room_id: string; name: string; level: string }
export interface Project { name: string; rooms: Room[] }

async function json<T>(res: Response): Promise<T> {
  const body = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(body.error ?? `The checker answered ${res.status}.`);
  return body as T;
}

export async function getProject(): Promise<Project> {
  return json(await fetch("/api/project"));
}

export async function check(images: { data: string; media_type: string }[], room_id: string | null): Promise<CheckResult> {
  return json(await fetch("/api/check", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ images, room_id }) }));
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
  return json(await fetch("/api/flags"));
}

export async function getLedger(): Promise<LedgerLine[]> {
  return json(await fetch("/api/ledger"));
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
  return json(await fetch(`/api/checks?limit=${limit}`));
}
