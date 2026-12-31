import { useState } from "react";
type FileInfo = { id: string; name: string; size_bytes: number };
type Props = {
  path: string;
  readonly?: boolean;
  request: (path: string, method?: string, data?: unknown) => Promise<any>;
  t: (fr: string, en: string, ha: string) => string;
};
export function Attachments({ path, readonly, request, t }: Props) {
  const [items, set] = useState<FileInfo[]>([]),
    [busy, wait] = useState(false),
    [error, fail] = useState("");
  const endpoint = "teaching/documents/" + path;
  async function task(fn: () => Promise<void>) {
    if (busy) return;
    wait(true);
    fail("");
    try {
      await fn();
    } catch (e) {
      fail((e as Error).message);
    } finally {
      wait(false);
    }
  }
  async function load() {
    set(await request(endpoint));
  }
  return (
    <details
      className="attachments"
      onToggle={(e) => {
        if (e.currentTarget.open) void task(load);
      }}
    >
      <summary>{t("Pièces jointes", "Attachments", "Fayiloli")}</summary>
      {!readonly && (
        <label>
          PDF · JPEG · PNG · 4 MiB
          <input
            type="file"
            disabled={busy}
            accept=".pdf,.jpg,.jpeg,.png"
            onChange={(e) => {
              const f = e.target.files?.[0];
              e.target.value = "";
              if (!f) return;
              void task(async () => {
                if (f.size > 4194304) throw Error("4 MiB max.");
                const data = await new Promise<string>((resolve, reject) => {
                  const r = new FileReader();
                  r.onload = () => resolve(String(r.result).split(",")[1]);
                  r.onerror = () => reject(r.error);
                  r.readAsDataURL(f);
                });
                await request(endpoint, "POST", { data, name: f.name });
                await load();
              });
            }}
          />
        </label>
      )}
      {error && <p role="alert">{error}</p>}
      {!busy && !error && !items.length && (
        <small>{t("Aucun fichier", "No files", "Babu fayil")}</small>
      )}
      {items.map((f) => (
        <div key={f.id}>
          <button
            type="button"
            className="plain"
            disabled={busy}
            onClick={() =>
              void task(async () => {
                const url = URL.createObjectURL(
                  await request(endpoint + "/" + f.id),
                );
                const link = document.createElement("a");
                link.href = url;
                link.download = f.name;
                link.click();
                setTimeout(() => URL.revokeObjectURL(url), 30000);
              })
            }
          >
            ↓ {f.name}
          </button>
          {!readonly && (
            <button
              type="button"
              className="plain"
              disabled={busy}
              onClick={() => {
                if (
                  confirm(
                    t("Supprimer ce fichier ?", "Delete file?", "Goge fayil?"),
                  )
                )
                  void task(async () => {
                    await request(endpoint + "/" + f.id, "DELETE");
                    await load();
                  });
              }}
            >
              {t("Supprimer", "Delete", "Goge")}
            </button>
          )}
        </div>
      ))}
    </details>
  );
}
