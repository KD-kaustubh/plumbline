import { Camera, ImagePlus, Upload, X } from "lucide-react";
import { useEffect, useRef, useState } from "react";

type Photo = { url: string };

/** Camera, gallery, drag-and-drop and paste in one place, with the photos queued for the check. */
export function UploadZone({ photos, max, scanning = false, onAdd, onRemove }: {
  photos: Photo[]; max: number; scanning?: boolean; onAdd: (files: File[]) => void; onRemove: (i: number) => void;
}) {
  const camera = useRef<HTMLInputElement>(null);
  const gallery = useRef<HTMLInputElement>(null);
  const [over, setOver] = useState(false);
  const full = photos.length >= max;
  const images = (list: FileList | null | undefined) => [...(list ?? [])].filter((f) => f.type.startsWith("image/"));

  useEffect(() => {
    const paste = (e: ClipboardEvent) => { const f = images(e.clipboardData?.files); if (f.length && !full) onAdd(f); };
    window.addEventListener("paste", paste);
    return () => window.removeEventListener("paste", paste);
  }, [full, onAdd]);

  return (
    <div className="upload">
      <div className={`drop${over ? " is-over" : ""}${full ? " is-full" : ""}`}
        onDragOver={(e) => { e.preventDefault(); setOver(true); }} onDragLeave={() => setOver(false)}
        onDrop={(e) => { e.preventDefault(); setOver(false); if (!full) onAdd(images(e.dataTransfer.files)); }}>
        <Upload className="drop__icon" size={28} aria-hidden="true" />
        <p className="drop__title">Photograph the nameplate, packing slip or room sign</p>
        <p className="drop__hint">On a laptop you can drop or paste photos here. JPEG, PNG or WebP, up to {max} per check.</p>
        <div className="drop__actions">
          <button type="button" className="btn btn--primary btn--big" onClick={() => camera.current?.click()} disabled={full}>
            <Camera size={24} aria-hidden="true" /> Take photo
          </button>
          <button type="button" className="btn" onClick={() => gallery.current?.click()} disabled={full}>
            <ImagePlus size={20} aria-hidden="true" /> Choose from gallery
          </button>
        </div>
      </div>
      <input ref={camera} type="file" accept="image/*" capture="environment" hidden onChange={(e) => { onAdd(images(e.target.files)); e.target.value = ""; }} />
      <input ref={gallery} type="file" accept="image/*" multiple hidden onChange={(e) => { onAdd(images(e.target.files)); e.target.value = ""; }} />
      {photos.length > 0 && (
        <>
          <p className="upload__count mono">{photos.length} of {max} photos</p>
          <ul className={scanning ? "strip is-scanning" : "strip"}>
            {photos.map((p, i) => (
              <li key={p.url.slice(-24) + i}>
                <img src={p.url} alt={`Photo ${i + 1}`} />
                {!scanning && (
                  <button type="button" className="strip__x" aria-label={`Remove photo ${i + 1}`} onClick={() => onRemove(i)}>
                    <X size={18} aria-hidden="true" />
                  </button>
                )}
              </li>
            ))}
          </ul>
        </>
      )}
    </div>
  );
}
