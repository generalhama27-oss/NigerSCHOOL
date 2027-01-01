import "./communications.css";
import { useState, useEffect, type FormEvent } from "react";
type Paper = {
  id: string;
  student: string;
  description: string;
  created: string;
  updated: string | null;
  seen: string | null;
  note: string;
  status: "pending" | "processing" | "ready" | "refused";
  first_name: string;
  last_name: string;
  matricule: string;
  username: string;
};
type Props = {
  request: (url: string, method?: string, data?: unknown) => Promise<any>;
  t: (fr: string, en: string, ha: string) => string;
  child?: string;
};
export function Papers({ request, t, child }: Props) {
  const [rows, set] = useState<Paper[]>([]),
    [active, enable] = useState(!child),
    [busy, lock] = useState(false),
    [err, fail] = useState("");
  const path = child ? "family/papers" : "papers";
  const labels = {
    pending: t("En attente", "Pending", "Ana jira"),
    processing: t("En traitement", "Processing", "Ana aiki"),
    ready: t("Disponible", "Ready", "An shirya"),
    refused: t("Refusée", "Declined", "An ƙi"),
  };
  async function load() {
    const x = await request(path);
    if (child) enable(x.children.includes(child));
    set(child ? x.rows.filter((r: Paper) => r.student === child) : x);
  }
  useEffect(() => {
    void load().catch((e) => fail(e.message));
  }, [child]);
  async function run(f: () => Promise<void>) {
    if (busy) return;
    lock(true);
    fail("");
    try {
      await f();
      await load();
    } catch (e) {
      fail((e as Error).message);
    } finally {
      lock(false);
    }
  }
  useEffect(() => {
    if (busy) return;
    const refresh = () => {
      if (!document.hidden) void run(async () => {});
    };
    const timer = window.setTimeout(refresh, 60000);
    document.addEventListener("visibilitychange", refresh);
    return () => {
      clearTimeout(timer);
      document.removeEventListener("visibilitychange", refresh);
    };
  }, [busy, child]);
  function submit(e: FormEvent<HTMLFormElement>, row?: Paper) {
    e.preventDefault();
    const form = e.currentTarget;
    const f = new FormData(form);
    void run(async () => {
      if (!row)
        await request(path + "/" + child, "POST", {
          description: f.get("description"),
        });
      else {
        const status = (e.nativeEvent as SubmitEvent).submitter?.getAttribute(
          "value",
        );
        const body: Record<string, unknown> = { status, note: f.get("note") };
        const file = f.get("file");
        if (status === "ready") {
          if (!(file instanceof File) || !file.name || file.size > 4194304)
            throw Error(
              t(
                "Joignez un fichier de 4 Mio maximum.",
                "Attach a file up to 4 MiB.",
                "Zaɓi fayil har 4 MiB.",
              ),
            );
          const url = await new Promise<string>((resolve, reject) => {
            const r = new FileReader();
            r.onload = () => resolve(String(r.result));
            r.onerror = () => reject(r.error);
            r.readAsDataURL(file);
          });
          body.file = { name: file.name, data: url.split(",")[1] };
        }
        if (status === "refused" && !String(body.note).trim())
          throw Error(
            t(
              "Indiquez le motif du refus.",
              "Provide a reason.",
              "Bayyana dalili.",
            ),
          );
        if (
          !confirm(
            labels[status as Paper["status"]] +
              " · " +
              row.matricule +
              " · " +
              row.username +
              " ?",
          )
        )
          return;
        await request(path + "/" + row.id, "POST", body);
      }
      form.reset();
    });
  }
  if (!active && !err) return null;
  const count = rows.filter((r) =>
    child ? r.updated && !r.seen : r.status === "pending",
  ).length;
  return (
    <section className="comms">
      <details open={!child || count > 0}>
        <summary>
          {t("Demandes de documents", "Document requests", "Buƙatun takardu")} ·{" "}
          {count} {t("à consulter", "to review", "a duba")}
        </summary>
        <button disabled={busy} onClick={() => run(async () => {})}>
          {t("Actualiser", "Refresh", "Sabunta")}
        </button>
        {err && <p role="alert">{err}</p>}
        {child && (
          <form onSubmit={(e) => submit(e)}>
            <label>
              {t(
                "Document demandé et précision",
                "Document and details",
                "Takarda da bayani",
              )}
              <textarea
                name="description"
                minLength={2}
                maxLength={600}
                required
              />
            </label>
            <button disabled={busy}>
              {t("Faire la demande", "Request document", "Aika buƙata")}
            </button>
          </form>
        )}
        {rows.map((r) => (
          <article key={r.id}>
            {!child && (
              <h3>
                {r.first_name} {r.last_name} · {r.matricule} · {r.username}
              </h3>
            )}
            <small>{new Date(r.created).toLocaleDateString()}</small> ·{" "}
            <strong>{labels[r.status]}</strong>
            <p>{r.description}</p>
            <p>{r.note}</p>
            {child && r.status === "ready" && (
              <button
                disabled={busy}
                onClick={() =>
                  run(async () => {
                    const blob: Blob = await request(
                      path + "/" + r.id + "/file",
                    );
                    const a = document.createElement("a");
                    a.href = URL.createObjectURL(blob);
                    a.download =
                      "Document-" + r.id + "." + blob.type.split("/")[1];
                    a.click();
                    setTimeout(() => URL.revokeObjectURL(a.href), 30000);
                    await request(path + "/" + r.id + "/read", "POST", {});
                  })
                }
              >
                {t("Télécharger", "Download", "Sauke")}
              </button>
            )}
            {r.seen ? (
              <small>✓ {new Date(r.seen).toLocaleString()}</small>
            ) : (
              child &&
              r.updated && (
                <button
                  disabled={busy}
                  onClick={() =>
                    run(() => request(path + "/" + r.id + "/read", "POST", {}))
                  }
                >
                  {t("Marquer comme lu", "Mark read", "An karanta")}
                </button>
              )
            )}
            {!child && ["pending", "processing"].includes(r.status) && (
              <form onSubmit={(e) => submit(e, r)}>
                <label>
                  {t(
                    "Réponse ou motif du refus",
                    "Response or reason for refusal",
                    "Amsa ko dalili",
                  )}
                  <textarea name="note" maxLength={600} />
                </label>
                <label>
                  PDF, JPEG, PNG · 4 MiB
                  <input
                    name="file"
                    type="file"
                    accept=".pdf,.jpg,.jpeg,.png"
                  />
                </label>
                {r.status === "pending" && (
                  <button disabled={busy} value="processing">
                    {t("Prendre en charge", "Start processing", "Fara aiki")}
                  </button>
                )}
                <button disabled={busy} value="ready">
                  {t(
                    "Remettre le document",
                    "Deliver document",
                    "Aika takarda",
                  )}
                </button>
                <button disabled={busy} value="refused">
                  {t("Refuser", "Decline", "Ƙi")}
                </button>
              </form>
            )}
          </article>
        ))}
      </details>
    </section>
  );
}
