import { useState, useEffect, type FormEvent } from "react";

type Kind = "homework" | "notice" | "document" | "message";
type Row = {
  id: string;
  kind: Kind;
  child_id: string;
  school_id: string;
  class_name: string;
  first_name: string;
  last_name: string;
  username: string;
  guardian: string;
  title: string;
  body: string;
  published: string;
  due_at: string | null;
  completed_at: string | null;
  filename: string | null;
  replies: { staff: boolean; sent: string; body: string }[];
};
type Board = {
  modules: string[];
  groups: { id: string; name: string; end_date: string }[];
  lessons: { id: string; class_id: string; name: string }[];
  contacts: {
    class_id: string;
    child: string;
    guardian: string;
    label: string;
  }[];
  rows: Row[];
};
type Tools = {
  request: (url: string, method?: string, body?: unknown) => Promise<any>;
  t: (fr: string, en: string, ha: string) => string;
  child?: string;
  school?: string;
};
const stamp = (date: string) =>
  new Date(date).toLocaleDateString(undefined, { timeZone: "Africa/Niamey" });
export function Communications({ request, t, child, school }: Tools) {
  const [data, set] = useState<Board>({
    modules: [],
    groups: [],
    lessons: [],
    contacts: [],
    rows: [],
  });
  const [selected, pick] = useState(""),
    [mode, choose] = useState<Kind>("notice"),
    [busy, lock] = useState(false),
    [error, fail] = useState("");
  const path = child ? "family/communications" : "communications";
  const labels = {
    homework: t("Devoir", "Homework", "Aikin gida"),
    notice: t("Annonce", "Announcement", "Sanarwa"),
    document: t("Document", "Document", "Takarda"),
    message: t("Message privé", "Private message", "Saƙon sirri"),
  };
  const group = data.groups.find((g) => g.id === selected) ?? data.groups[0];
  const lessons = data.lessons.filter((l) => l.class_id === group?.id);
  const contacts = data.contacts.filter((c) => c.class_id === group?.id);
  const enabled = (module: string) => data.modules.includes(module);
  const options = (Object.keys(labels) as Kind[]).filter((k) =>
    k === "homework"
      ? lessons.length
      : k === "document"
        ? enabled("documents")
        : k === "message"
          ? contacts.length
          : enabled("messages"),
  );
  const kind = options.includes(mode) ? mode : options[0];
  async function load() {
    const result = await request(path);
    if (child)
      set((old) => ({
        ...old,
        rows: result.filter(
          (r: Row) => r.child_id === child && r.school_id === school,
        ),
      }));
    else set(result);
  }
  async function run(f: () => Promise<void>) {
    if (busy) return;
    lock(true);
    fail("");
    try {
      await f();
    } catch (e) {
      fail((e as Error).message);
    } finally {
      lock(false);
    }
  }
  useEffect(() => {
    void run(load);
  }, []);
  function send(e: FormEvent<HTMLFormElement>, item?: Row) {
    e.preventDefault();
    const form = e.currentTarget,
      fields = new FormData(form);
    void run(async () => {
      if (item) {
        await request(
          path + "/" + item.id + "/" + (child ?? "reply"),
          "POST",
          item.kind === "homework" ? {} : { reply: fields.get("reply") },
        );
      } else {
        const payload: Record<string, unknown> = {
          kind,
          group: group.id,
          title: fields.get("title"),
          body: fields.get("body"),
        };
        if (kind === "homework") {
          payload.lesson = fields.get("lesson");
          payload.due = fields.get("due");
        }
        if (kind === "message") {
          const c = contacts.find(
            (x) => x.child + x.guardian === fields.get("target"),
          )!;
          payload.child = c.child;
          payload.guardian = c.guardian;
        }
        const f = fields.get("file");
        if (f instanceof File && f.name) {
          if (f.size > 4194304)
            throw Error(t("Maximum 4 Mio", "Maximum 4 MiB", "Iyaka 4 MiB"));
          const url = await new Promise<string>((resolve, reject) => {
            const reader = new FileReader();
            reader.onload = () => resolve(String(reader.result));
            reader.onerror = () => reject(reader.error);
            reader.readAsDataURL(f);
          });
          payload.file = { name: f.name, data: url.split(",")[1] };
        }
        if (
          !confirm(
            t("Envoyer à", "Send to", "Aika zuwa") +
              " " +
              (kind === "message"
                ? form.querySelector<HTMLSelectElement>("[name=target]")
                    ?.selectedOptions[0].text
                : group.name) +
              " ?",
          )
        )
          return;
        await request(path, "POST", payload);
      }
      form.reset();
      await load();
    });
  }
  const threads = new Map<string, Row[]>();
  for (const row of data.rows) {
    if (!threads.has(row.id)) threads.set(row.id, []);
    threads.get(row.id)!.push(row);
  }
  const title = t(
    "Devoirs et échanges",
    "Homework and communication",
    "Aikin gida da saƙonni",
  );
  return (
    <div className="comms">
      <style>
        {
          ".comms section,.comms article{padding:16px;margin:12px 0;border:1px solid #cbdad9;border-radius:12px;overflow-wrap:anywhere}.comms label,.comms textarea,.comms select,.comms input{display:block;width:100%;max-width:100%;margin:6px 0 12px}.comms textarea{font:inherit;padding:10px;border-radius:8px;min-height:70px}.comms p{white-space:pre-line}.comms button{margin:4px;max-width:100%;white-space:normal}"
        }
      </style>
      <strong>
        {title} · {threads.size}
      </strong>{" "}
      <button disabled={busy} onClick={() => run(load)}>
        {t("Actualiser", "Refresh", "Sabunta")}
      </button>
      {error && <p role="alert">{error}</p>}
      {!child && (
        <section>
          <label>
            {t("Classe", "Class", "Aji")}
            <select
              disabled={busy}
              value={group?.id ?? ""}
              onChange={(e) => pick(e.target.value)}
            >
              {data.groups.map((g) => (
                <option key={g.id} value={g.id}>
                  {g.name}
                </option>
              ))}
            </select>
          </label>
          {group && kind ? (
            <>
              <label>
                {t("Publication", "Post type", "Nau'i")}
                <select
                  disabled={busy}
                  value={kind}
                  onChange={(e) => choose(e.target.value as Kind)}
                >
                  {options.map((k) => (
                    <option key={k} value={k}>
                      {labels[k]}
                    </option>
                  ))}
                </select>
              </label>
              <form key={group.id + kind} onSubmit={(e) => send(e)}>
                {kind === "message" && (
                  <label>
                    {t(
                      "Élève et responsable",
                      "Student and guardian",
                      "Ɗalibi da mai kula",
                    )}
                    <select required name="target" defaultValue="">
                      <option value="">—</option>
                      {contacts.map((c) => (
                        <option
                          key={c.child + c.guardian}
                          value={c.child + c.guardian}
                        >
                          {c.label}
                        </option>
                      ))}
                    </select>
                  </label>
                )}
                {kind === "homework" && (
                  <>
                    <label>
                      {t("Matière", "Subject", "Darasi")}
                      <select name="lesson">
                        {lessons.map((l) => (
                          <option key={l.id} value={l.id}>
                            {l.name}
                          </option>
                        ))}
                      </select>
                    </label>
                    <label>
                      {t("À faire pour", "Due date", "Ranar ƙarshe")}
                      <input
                        type="date"
                        name="due"
                        max={group.end_date}
                        required
                      />
                    </label>
                  </>
                )}
                <label>
                  {t("Titre", "Title", "Take")}
                  <input required name="title" maxLength={180} />
                </label>
                <label>
                  {t("Texte", "Text", "Rubutu")}
                  <textarea required name="body" maxLength={3000} />
                </label>
                {enabled("documents") && (
                  <label>
                    PDF, JPG, PNG · 4 MiB
                    <input
                      name="file"
                      type="file"
                      required={kind === "document"}
                      accept=".pdf,.jpg,.jpeg,.png"
                    />
                  </label>
                )}
                <button disabled={busy}>{t("Envoyer", "Send", "Aika")}</button>
              </form>
            </>
          ) : (
            <p>
              {t(
                "Aucune publication disponible pour cette affectation.",
                "No posting available for this assignment.",
                "Babu damar aikawa.",
              )}
            </p>
          )}
        </section>
      )}
      {Array.from(threads.values()).map((rows) => {
        const r = rows[0];
        return (
          <article key={r.id}>
            <small>
              {labels[r.kind]} · {r.class_name} · {stamp(r.published)} ·{" "}
              {r.username}
            </small>
            <h3>{r.title}</h3>
            {!child && r.kind === "message" && (
              <strong>
                {data.contacts.find(
                  (c) => c.child === r.child_id && c.guardian === r.guardian,
                )?.label ?? r.first_name + " " + r.last_name}
              </strong>
            )}
            <p>{r.body}</p>
            {r.filename && (
              <button
                disabled={busy}
                onClick={() =>
                  run(async () => {
                    const a = document.createElement("a");
                    a.href = URL.createObjectURL(
                      await request(path + "/" + r.id + "/file"),
                    );
                    a.download = r.filename!;
                    a.click();
                    setTimeout(() => URL.revokeObjectURL(a.href), 30000);
                  })
                }
              >
                {r.filename}
              </button>
            )}
            {r.due_at && (
              <p>
                {t("À faire pour", "Due date", "Ranar ƙarshe")} ·{" "}
                {stamp(r.due_at)}
              </p>
            )}
            {r.kind === "homework" &&
              (child ? (
                r.completed_at ? (
                  <strong>✓ {stamp(r.completed_at)}</strong>
                ) : (
                  <form onSubmit={(e) => send(e, r)}>
                    <button disabled={busy}>
                      {t("Marquer comme fait", "Mark done", "An gama")}
                    </button>
                  </form>
                )
              ) : (
                <details>
                  <summary>
                    {t("Réalisés", "Completed", "An gama")} ·{" "}
                    {rows.filter((x) => x.completed_at).length}/{rows.length}
                  </summary>
                  {rows.map((x) => (
                    <p key={x.child_id}>
                      {x.completed_at ? "✓" : "○"} {x.first_name} {x.last_name}
                    </p>
                  ))}
                </details>
              ))}
            {r.kind === "message" && (
              <>
                {r.replies.map((x) => (
                  <p key={x.sent}>
                    <b>
                      {x.staff
                        ? r.username
                        : t("Parent", "Guardian", "Mai kula")}{" "}
                      · {stamp(x.sent)}
                    </b>
                    <br />
                    {x.body}
                  </p>
                ))}
                <form onSubmit={(e) => send(e, r)}>
                  <textarea
                    aria-label={t("Réponse", "Reply", "Amsa")}
                    name="reply"
                    required
                    maxLength={3000}
                  />
                  <button disabled={busy}>
                    {t("Répondre", "Reply", "Amsa")}
                  </button>
                </form>
              </>
            )}
          </article>
        );
      })}
    </div>
  );
}
