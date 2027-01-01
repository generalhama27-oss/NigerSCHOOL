import { Annual, Permissions } from "./annual";
import { useEffect, useState, type FormEvent } from "react";
type RequestFn = (
  path: string,
  method?: string,
  data?: unknown,
) => Promise<any>;
type Props = {
  request: RequestFn;
  roles: string[];
  t: (fr: string, en: string, ha: string) => string;
};
type Lesson = {
  id: string;
  class_id: string;
  class_name: string;
  subject: string;
  teacher: string;
  mode: string;
  scale: number;
  coefficient: number;
};
type Mark = {
  exception?: string;
  student: string;
  score?: number;
  level?: string;
  note?: string;
};
type Sheet = {
  id: string;
  period: string;
  stage: string;
  title: string;
  domain: string;
  maximum: number;
  coefficient: number;
  assessed_on: string;
  marks: Mark[];
  reason: string;
  feedback: string;
  proposal: Mark[] | null;
};
type Board = {
  students: { id: string; name: string; matricule: string }[];
  periods: {
    id: string;
    name: string;
    start_date: string;
    end_date: string;
    is_locked: boolean;
  }[];
  sheets: Sheet[];
};
type Card = {
  student_id: string;
  academic_period_id: string;
  id: string;
  version: number;
  class_rank: number | null;
  general_average: number | null;
  class_id: string;
};
export async function downloadCard(
  request: RequestFn,
  path: string,
  id: string,
  v: number,
) {
  const url = URL.createObjectURL(await request(path + "/" + id + ".pdf"));
  const a = document.createElement("a");
  a.href = url;
  a.download = "Bulletin-" + id.slice(0, 8) + "-v" + v + ".pdf";
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 30000);
}
export function Results({ roles, request, t }: Props) {
  const [lessons, list] = useState<Lesson[]>([]),
    [board, set] = useState<Board>(),
    [cards, store] = useState<Card[]>([]),
    [lid, choose] = useState(""),
    [pid, period] = useState(""),
    [sid, pick] = useState(""),
    [editing, edit] = useState(false),
    [busy, wait] = useState(false),
    [error, fail] = useState(""),
    [msg, say] = useState("");
  const teacher = roles.includes("teacher"),
    reviewer = roles.includes("cycle_manager"),
    head = roles.includes("direction");
  const lesson = lessons.find((l) => l.id === lid),
    skill = lesson?.mode === "competency";
  const active = board?.periods.find((p) => p.id === pid),
    sheet = board?.sheets.find((s) => s.id === sid);
  const stages: Record<string, string> = {
    draft: t("Brouillon", "Draft", "Daftari"),
    submitted: t("Soumis", "Submitted", "An miƙa"),
    validated: t("Validé", "Validated", "An tabbatar"),
    published: t("Publié", "Published", "An wallafa"),
  };
  const levels: Record<string, string> = {
    absent: t("Absent", "Absent", "Bai zo ba"),
    exempt: t("Dispensé", "Exempt", "An keɓe"),
    acquired: t("Acquis", "Acquired", "Ya iya"),
    in_progress: t("En cours", "In progress", "Yana koya"),
    not_acquired: t("Non acquis", "Not acquired", "Bai iya ba"),
  };
  const states: Record<string, string> = {
    submit: t("Soumettre", "Submit", "Miƙa"),
    validate: t("Valider", "Validate", "Tabbatar"),
    return: t("Renvoyer", "Send back", "Mayar"),
    publish: t(
      "Publier et générer les PDF",
      "Publish and generate PDFs",
      "Wallafa PDF",
    ),
  };
  async function task(fn: () => Promise<void>) {
    if (busy) return;
    wait(true);
    fail("");
    say("");
    try {
      await fn();
    } catch (e) {
      fail((e as Error).message);
    } finally {
      wait(false);
    }
  }
  async function load(id: string, keep = false) {
    const b: Board = await request("results/" + id);
    const reports = reviewer || head ? await request("report-cards") : [];
    store(reports);
    set(b);
    choose(id);
    edit(false);
    if (!keep) {
      period(b.periods[0]?.id || "");
      pick("");
    }
  }
  useEffect(() => {
    void task(async () => {
      const rows: Lesson[] = await request("results");
      list(rows);
      if (rows.length) await load(rows[0].id);
    });
  }, []);
  function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const data = new FormData(e.currentTarget);
    const marks = board!.students.flatMap((s) => {
      const value = data.get(s.id);
      const exception = skill ? value : data.get("exception" + s.id);
      const skip = exception === "absent" || exception === "exempt";
      if (!value && !skip) return [];
      return [
        {
          student: s.id,
          ...(skip
            ? { exception }
            : skill
              ? { level: value }
              : { score: value }),
          note: data.get("note" + s.id) || null,
        },
      ];
    });
    void task(async () => {
      if (!marks.length)
        throw Error(
          t(
            "Saisissez au moins un résultat.",
            "Enter a result.",
            "Shigar da sakamako.",
          ),
        );
      const saved = sheet
        ? await request("results/" + sid, "PUT", {
            marks,
            reason: data.get("reason") || null,
          })
        : await request("results", "POST", {
            lesson: lid,
            period: pid,
            day: data.get("day"),
            title: data.get("title"),
            maximum: data.get("maximum"),
            coefficient: data.get("coefficient"),
            domain: data.get("domain"),
            marks,
          });
      await load(lid, true);
      pick(saved.id);
      say(stages.draft);
    });
  }
  function action(action: string) {
    const feedback =
      action === "return"
        ? prompt(t("Motif du retour", "Reason for return", "Dalili"))
        : null;
    if (action === "return" && !feedback) return;
    if (
      action === "publish" &&
      !confirm(
        t(
          "Publier les résultats et les bulletins aux familles ?",
          "Release reports to families?",
          "Wallafa wa iyaye?",
        ),
      )
    )
      return;
    void task(async () => {
      const r = await request("results/" + sid + "/step", "POST", {
        action,
        feedback,
      });
      await load(lid, true);
      say(stages[r.stage]);
    });
  }
  const reports = cards.filter(
    (c) => c.class_id === lesson?.class_id && c.academic_period_id === pid,
  );
  return (
    <div className="desk teaching">
      {error && <p role="alert">{error}</p>}
      {msg && <p role="status">{msg}</p>}
      {head && (
        <fieldset disabled={busy}>
          <Permissions request={request} task={task} t={t} say={say} />
        </fieldset>
      )}
      {!busy && !lessons.length && !error && (
        <section>
          {t(
            "Aucune affectation. La direction doit d’abord en créer dans Cours et présences.",
            "Create a teaching assignment first.",
            "A fara da raba darussa.",
          )}
        </section>
      )}
      {lesson && board && active && (
        <fieldset disabled={busy}>
          <section className="teachform">
            <label>
              {t("Classe et matière", "Class and subject", "Aji da darasi")}
              <select
                value={lid}
                onChange={(e) => void task(() => load(e.target.value))}
              >
                {lessons.map((l) => (
                  <option key={l.id} value={l.id}>
                    {l.class_name} · {l.subject} · {l.teacher}
                  </option>
                ))}
              </select>
            </label>
            <label>
              {t("Période", "Period", "Lokaci")}
              <select
                value={pid}
                onChange={(e) => {
                  period(e.target.value);
                  pick("");
                  edit(false);
                  fail("");
                  say("");
                }}
              >
                {board.periods.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.name}
                  </option>
                ))}
              </select>
            </label>
          </section>
          {(head || reviewer) && !editing && (
            <Annual
              key={lid + pid + cards.map((c) => c.id).join()}
              request={request}
              task={task}
              t={t}
              say={say}
              head={head}
              cid={lesson.class_id}
              pid={pid}
              refresh={() => load(lid, true)}
              download={(id, v) => downloadCard(request, "report-cards", id, v)}
            />
          )}
          <section>
            <div className="line">
              <h2>
                {skill
                  ? t("Compétences", "Skills", "Ƙwarewa")
                  : t("Évaluations", "Assessments", "Jarrabawa")}
              </h2>
              {teacher && !active.is_locked && (
                <button
                  onClick={() => {
                    edit(true);
                    pick("");
                    fail("");
                    say("");
                  }}
                >
                  + {t("Créer", "Create", "Ƙirƙira")}
                </button>
              )}
            </div>
            {!skill && (
              <p>
                {t("Échelle du cycle", "Cycle scale", "Ma’auni")} /{" "}
                {Number(lesson.scale)} ·{" "}
                {t("Coefficient matière", "Subject weight", "Nauyin darasi")} ×{" "}
                {Number(lesson.coefficient)}
              </p>
            )}
            {active.is_locked && (
              <p>
                {t("Période verrouillée", "Locked period", "An kulle lokaci")}
              </p>
            )}
            {board.sheets
              .filter((s) => s.period === pid)
              .map((s) => (
                <button
                  className="entry"
                  key={s.id}
                  onClick={() => {
                    pick(s.id);
                    edit(false);
                    say("");
                    fail("");
                  }}
                >
                  <b>{s.title}</b>
                  <span>{s.assessed_on}</span>
                  <span>{stages[s.stage]}</span>›
                </button>
              ))}
          </section>
          {(sheet || editing) && (
            <section>
              <form key={sid + pid + String(editing)} onSubmit={submit}>
                {sheet ? (
                  <>
                    <h2>{sheet.title}</h2>
                    <p>
                      {sheet.domain ||
                        "/ " + sheet.maximum + " · × " + sheet.coefficient}{" "}
                      · {stages[sheet.stage]}
                    </p>
                    {sheet.feedback && <p>{sheet.feedback}</p>}
                    {sheet.reason && <p>{sheet.reason}</p>}
                  </>
                ) : (
                  <div className="teachform">
                    {skill && (
                      <label>
                        {t("Domaine", "Domain", "Fanni")}
                        <input name="domain" maxLength={120} required />
                      </label>
                    )}
                    <label>
                      {t("Intitulé", "Title", "Suna")}
                      <input name="title" maxLength={180} required />
                    </label>
                    <label>
                      {t("Date", "Date", "Rana")}
                      <input
                        type="date"
                        name="day"
                        min={active.start_date}
                        max={active.end_date}
                        defaultValue={active.start_date}
                        required
                      />
                    </label>
                    {!skill && (
                      <>
                        <label>
                          {t("Barème", "Maximum", "Ma’auni")}
                          <input
                            name="maximum"
                            type="number"
                            min=".01"
                            max="9999.99"
                            step=".01"
                            required
                            defaultValue={lesson.scale}
                          />
                        </label>
                        <label>
                          {t("Coefficient", "Weight", "Nauyi")}
                          <input
                            name="coefficient"
                            type="number"
                            min=".01"
                            max="9999.99"
                            step=".01"
                            required
                            defaultValue="1"
                          />
                        </label>
                      </>
                    )}
                  </div>
                )}
                {editing &&
                  (sheet?.stage === "published" || sheet?.proposal) && (
                    <label>
                      {t(
                        "Motif de correction",
                        "Correction reason",
                        "Dalilin gyara",
                      )}
                      <input
                        name="reason"
                        required
                        minLength={3}
                        maxLength={60}
                        defaultValue={sheet.reason || ""}
                      />
                    </label>
                  )}
                {board.students.map((s) => {
                  const m = sheet?.marks.find((r) => r.student === s.id);
                  if (
                    !m &&
                    (!editing ||
                      sheet?.stage === "published" ||
                      sheet?.proposal)
                  )
                    return null;
                  return (
                    <div className="teachrow" key={s.id}>
                      <strong>
                        {s.name}
                        <br />
                        <small>{s.matricule}</small>
                      </strong>
                      {editing ? (
                        <>
                          {skill ? (
                            <select
                              name={s.id}
                              aria-label={s.matricule}
                              defaultValue={m?.exception || m?.level || ""}
                            >
                              <option value="">—</option>
                              {Object.entries(levels).map(([k, v]) => (
                                <option key={k} value={k}>
                                  {v}
                                </option>
                              ))}
                            </select>
                          ) : (
                            <>
                              <select
                                aria-label={
                                  t("Situation", "Status", "Matsayi") +
                                  " " +
                                  s.matricule
                                }
                                name={"exception" + s.id}
                                defaultValue={m?.exception || ""}
                                onChange={(e) => {
                                  const input =
                                    e.currentTarget.form?.elements.namedItem(
                                      s.id,
                                    ) as HTMLInputElement;
                                  input.disabled = !!e.target.value;
                                }}
                              >
                                <option value="">
                                  {t("Noté", "Graded", "Maki")}
                                </option>
                                <option value="absent">{levels.absent}</option>
                                <option value="exempt">{levels.exempt}</option>
                              </select>
                              <input
                                disabled={!!m?.exception}
                                aria-label={s.matricule}
                                type="number"
                                min="0"
                                max={sheet?.maximum || 9999.99}
                                step=".01"
                                name={s.id}
                                defaultValue={m?.score ?? ""}
                              />
                            </>
                          )}
                          <input
                            name={"note" + s.id}
                            maxLength={500}
                            placeholder={t("Observation", "Comment", "Bayani")}
                            defaultValue={m?.note || ""}
                          />
                        </>
                      ) : (
                        <>
                          <b>
                            {m?.exception
                              ? levels[m.exception]
                              : skill
                                ? levels[m?.level || ""]
                                : m?.score}
                          </b>
                          <span>{m?.note}</span>
                        </>
                      )}
                    </div>
                  );
                })}
                {!active.is_locked && (
                  <div className="wrap">
                    {editing ? (
                      <>
                        <button>
                          {t(
                            "Enregistrer le brouillon",
                            "Save draft",
                            "Ajiye daftari",
                          )}
                        </button>
                        <button
                          type="button"
                          className="plain"
                          onClick={() => edit(false)}
                        >
                          {t("Annuler", "Cancel", "Soke")}
                        </button>
                      </>
                    ) : (
                      sheet && (
                        <>
                          {teacher &&
                            ["draft", "published"].includes(sheet.stage) && (
                              <button type="button" onClick={() => edit(true)}>
                                {t("Corriger", "Edit", "Gyara")}
                              </button>
                            )}
                          {(teacher && sheet.stage === "draft"
                            ? ["submit"]
                            : reviewer && sheet.stage === "submitted"
                              ? ["return", "validate"]
                              : head && sheet.stage === "validated"
                                ? ["publish"]
                                : []
                          ).map((k) => (
                            <button
                              key={k}
                              type="button"
                              onClick={() => action(k)}
                            >
                              {states[k]}
                            </button>
                          ))}
                        </>
                      )
                    )}
                  </div>
                )}
              </form>
            </section>
          )}
          {!!reports.length && (
            <section>
              <h2>{t("Bulletins publiés", "Published reports", "Sakamako")}</h2>
              {reports.map((r) => (
                <div className="teachrow" key={r.id}>
                  <strong>
                    {board.students.find((s) => s.id === r.student_id)?.name ||
                      "—"}
                  </strong>
                  {r.general_average !== null && (
                    <b>
                      {r.general_average} / {lesson.scale}{" "}
                      {r.class_rank &&
                        " · " +
                          t("Rang", "Rank", "Matsayi") +
                          " " +
                          r.class_rank}
                    </b>
                  )}
                  <button
                    onClick={() =>
                      void task(() =>
                        downloadCard(request, "report-cards", r.id, r.version),
                      )
                    }
                  >
                    PDF · V{r.version}
                  </button>
                </div>
              ))}
            </section>
          )}
        </fieldset>
      )}
    </div>
  );
}
