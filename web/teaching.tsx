import { Attachments } from "./attachments";
import { useState, useEffect, type FormEvent } from "react";
import "./teaching.css";
type Item = { id: string; name: string };
type Person = Item & {
  status: string;
  kind: string;
  number: string;
  title: string;
  hire_date: string;
  username: string;
};
type Subject = Item & { code: string };
type Lesson = {
  id: string;
  class_id: string;
  class_name: string;
  subject: string;
  teacher: string;
  weekly_hours: number;
  coefficient: number;
};
type Slot = {
  id: string;
  lesson: string;
  day: number;
  start: string;
  finish: string;
  room: string;
};
type Overview = {
  year: string;
  current: boolean;
  archived: boolean;
  years: { id: string; label: string; is_current: boolean; status: string }[];
  classes: Item[];
  people?: Person[];
  subjects?: Subject[];
  lessons: Lesson[];
  slots: Slot[];
  start: string;
  end: string;
};
type Mark = {
  record_id: string | null;
  id: string;
  first_name: string;
  last_name: string;
  matricule: string;
  status: string;
  minutes: number | null;
  reason: string | null;
  decision: string | null;
};
type HistoryRow = Pick<Mark, "id" | "first_name" | "last_name" | "matricule"> &
  Record<"present" | "absent" | "late" | "excused" | "minutes", number> & {
    daily: boolean;
    events: {
      record_id: string;
      date: string;
      status: string;
      time: string | null;
      subject: string | null;
      minutes: number | null;
      reason: string | null;
      decision: string | null;
    }[];
  };
type Props = {
  t: (fr: string, en: string, ha: string) => string;
  roles: string[];
  request: (path: string, method?: string, data?: unknown) => Promise<any>;
};
export function Teaching({ t, roles, request }: Props) {
  const admin = roles.includes("direction"),
    review = admin || roles.includes("supervisor");
  const [info, set] = useState<Overview>(),
    [tab, open] = useState("slots"),
    [edit, pick] = useState<Person | Subject>(),
    [group, choose] = useState(""),
    [date, setDate] = useState(
      new Date(Date.now() + 3600000).toISOString().slice(0, 10),
    ),
    [slot, select] = useState(""),
    [weekday, filter] = useState(""),
    [history, report] = useState<HistoryRow[]>(),
    [marks, mark] = useState<Mark[]>([]),
    [busy, wait] = useState(false),
    [error, fail] = useState(""),
    [message, say] = useState("");
  const days = t(
    "Lundi Mardi Mercredi Jeudi Vendredi Samedi Dimanche",
    "Monday Tuesday Wednesday Thursday Friday Saturday Sunday",
    "Litinin Talata Laraba Alhamis Juma’a Asabar Lahadi",
  ).split(" ");
  const tabs: Record<string, string> = {
    slots: t("Emploi du temps", "Timetable", "Jadawali"),
    roll: t("Appel", "Attendance", "Halarta"),
    history: t("Bilan", "Summary", "Takaitawa"),
    people: t("Personnel", "Staff", "Ma’aikata"),
    subjects: t("Matières", "Subjects", "Darussa"),
    lessons: t("Affectations", "Assignments", "Rarrabawa"),
  };
  const states: Record<string, string> = {
    present: t("Présent", "Present", "Ya zo"),
    absent: t("Absent", "Absent", "Bai zo ba"),
    late: t("Retard", "Late", "Ya makara"),
    excused: t("Excusé", "Excused", "Da uzuri"),
  };
  const teacher = t("Enseignant", "Teacher", "Malami"),
    classLabel = t("Classe", "Class", "Aji"),
    subject = t("Matière", "Subject", "Darasi"),
    save = t("Enregistrer", "Save", "Ajiye");
  const term = info && review ? "?term=" + info.year : "";
  async function load(param = term) {
    set(await request("teaching" + param));
  }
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
  useEffect(() => {
    void task(load);
  }, []);
  function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const form = e.currentTarget;
    const data = Object.fromEntries(
      Array.from(new FormData(form), ([k, v]) => [k, v || null]),
    );
    void task(async () => {
      await request("teaching/" + tab + term, "POST", {
        ...data,
        id: edit?.id,
      });
      pick(undefined);
      form.reset();
      await load();
      say(t("Enregistré", "Saved", "An ajiye"));
    });
  }
  function remove(id: string) {
    if (
      confirm(t("Retirer cet élément ?", "Remove this item?", "Cire wannan?"))
    )
      void task(async () => {
        await request("teaching/" + tab + "/" + id + term, "DELETE");
        await load();
      });
  }
  function reset() {
    select("");
    mark([]);
    report(undefined);
    fail("");
    say("");
  }
  function update(i: number, patch: Partial<Mark>) {
    mark(marks.map((m, j) => (i === j ? { ...m, ...patch } : m)));
    say("");
  }
  function options(items: Item[] = []) {
    return items.map((i) => (
      <option key={i.id} value={i.id}>
        {i.name}
      </option>
    ));
  }
  function field(
    name: string,
    label: string,
    initial = "",
    type = "text",
    required = true,
  ) {
    return (
      <label>
        {label}
        <input
          name={name}
          type={type}
          required={required}
          defaultValue={initial || ""}
        />
      </label>
    );
  }
  function dropdown(name: string, label: string, items: Item[]) {
    return (
      <label>
        {label}
        <select required name={name}>
          <option value="">—</option>
          {options(items)}
        </select>
      </label>
    );
  }
  const caption = (a: Lesson) =>
    [a.class_name, a.subject, a.teacher].join(" · ");
  const person = edit as Person | undefined;
  const lesson = (s: Slot) => info?.lessons.find((a) => a.id === s.lesson);
  const slots =
    info?.slots.filter(
      (s) => lesson(s) && (!group || lesson(s)?.class_id === group),
    ) || [];
  const time = (s: Slot) => s.start.slice(0, 5) + " – " + s.finish.slice(0, 5);
  const query =
    "teaching/roll?group=" +
    group +
    "&day=" +
    date +
    (slot ? "&slot=" + slot : "");
  const locked = (m: Mark) =>
    !review && ["accepted", "rejected"].includes(m.decision || "");
  const actions = marks.filter((m) => !locked(m) && m.status);
  const dayOptions = days.map((day, i) => (
    <option key={i} value={i + 1}>
      {day}
    </option>
  ));
  return (
    <div className="desk teaching">
      {error && <p role="alert">{error}</p>}
      {message && <p role="status">{message}</p>}
      {info && (
        <fieldset disabled={busy}>
          {review && (
            <label className="term">
              {t("Année scolaire", "School year", "Shekarar makaranta")}
              <select
                value={info.year}
                onChange={(e) => {
                  const value = e.target.value;
                  void task(async () => {
                    await load("?term=" + value);
                    reset();
                    choose("");
                    filter("");
                    pick(undefined);
                    open(
                      info.years.find((y) => y.id === value)?.status ===
                        "archived"
                        ? "history"
                        : "slots",
                    );
                  });
                }}
              >
                {info.years.map((y) => (
                  <option key={y.id} value={y.id}>
                    {y.label} ·{" "}
                    {y.is_current
                      ? t("En cours", "Current", "Yanzu")
                      : y.status === "archived"
                        ? t("Archives", "Archive", "Tarihi")
                        : t("Préparation", "Planning", "Shiri")}
                  </option>
                ))}
              </select>
            </label>
          )}
          <div className="wrap">
            {Object.keys(tabs)
              .slice(0, admin ? 6 : review ? 3 : 2)
              .filter(
                (k) =>
                  info.current ||
                  (info.archived
                    ? k === "history"
                    : ["slots", "lessons"].includes(k)),
              )
              .map((k) => (
                <button
                  key={k}
                  className={tab === k ? "" : "plain"}
                  onClick={() => {
                    open(k);
                    pick(undefined);
                    reset();
                  }}
                >
                  {tabs[k]}
                </button>
              ))}
          </div>
          {admin && tab !== "roll" && tab !== "history" && (
            <section>
              <form
                className="teachform"
                key={info.year + tab + (edit?.id || "")}
                onSubmit={submit}
              >
                {tab === "people" && (
                  <>
                    <label>
                      {t("Profil", "Profile", "Nau’i")}
                      <select name="kind" defaultValue={person?.kind}>
                        {["teacher", "staff"]
                          .filter((k) => !person || k === person.kind)
                          .map((k) => (
                            <option value={k} key={k}>
                              {k === "teacher"
                                ? teacher
                                : t(
                                    "Autre personnel",
                                    "Other staff",
                                    "Sauran ma’aikata",
                                  )}
                            </option>
                          ))}
                      </select>
                    </label>
                    {field(
                      "number",
                      t("Matricule", "Employee ID", "Lamba"),
                      person?.number,
                    )}
                    {field(
                      "name",
                      t("Nom complet", "Full name", "Cikakken suna"),
                      edit?.name,
                    )}
                    {field(
                      "title",
                      t("Fonction ou spécialité", "Job or specialty", "Aiki"),
                      person?.title,
                    )}
                    {field(
                      "hire_date",
                      t("Embauche", "Hire date", "Ranar aiki"),
                      person?.hire_date,
                      "date",
                      false,
                    )}
                    {field(
                      "username",
                      t("Compte existant", "Existing account", "Asusu"),
                      person?.username,
                      "text",
                      false,
                    )}
                  </>
                )}
                {tab === "subjects" && (
                  <>
                    {field(
                      "code",
                      t("Code", "Code", "Lamba"),
                      (edit as Subject)?.code,
                    )}
                    {field("name", subject, edit?.name)}
                  </>
                )}
                {tab === "lessons" && (
                  <>
                    {dropdown(
                      "teacher",
                      teacher,
                      info.people
                        ?.filter(
                          (p) => p.kind === "teacher" && p.status === "active",
                        )
                        .map((p) => ({
                          ...p,
                          name:
                            p.number +
                            " · " +
                            (p.name || p.username || p.title || ""),
                        })) || [],
                    )}
                    {dropdown("group", classLabel, info.classes)}
                    {dropdown("subject", subject, info.subjects || [])}
                    <label>
                      {t("Coefficient", "Weight", "Nauyi")}
                      <input
                        name="coefficient"
                        type="number"
                        required
                        defaultValue="1"
                        min=".01"
                        step=".01"
                        max="999"
                      />
                    </label>
                    <label>
                      {t("Heures par semaine", "Weekly hours", "Sa’o’i a mako")}
                      <input
                        name="hours"
                        type="number"
                        required
                        min=".1"
                        step=".1"
                        max="168"
                      />
                    </label>
                  </>
                )}
                {tab === "slots" && (
                  <>
                    {dropdown(
                      "lesson",
                      tabs.lessons,
                      info.lessons.map((a) => ({ id: a.id, name: caption(a) })),
                    )}
                    <label>
                      {t("Jour", "Day", "Rana")}
                      <select name="day">{dayOptions}</select>
                    </label>
                    {field("start", t("Début", "Start", "Fara"), "", "time")}
                    {field("finish", t("Fin", "End", "Ƙarshe"), "", "time")}
                    {field("room", t("Salle", "Room", "Ɗaki"))}
                  </>
                )}
                <button>{save}</button>
                {edit && (
                  <button
                    type="button"
                    className="plain"
                    onClick={() => pick(undefined)}
                  >
                    {t("Annuler", "Cancel", "Soke")}
                  </button>
                )}
              </form>
            </section>
          )}
          <section>
            {["slots", "roll"].includes(tab) && (
              <div className="teachform">
                <label>
                  {classLabel}
                  <select
                    value={group}
                    onChange={(e) => {
                      choose(e.target.value);
                      reset();
                    }}
                  >
                    <option value="">—</option>
                    {options(info.classes)}
                  </select>
                </label>
                {tab === "slots" ? (
                  <label>
                    {t("Jour", "Day", "Rana")}
                    <select
                      value={weekday}
                      onChange={(e) => filter(e.target.value)}
                    >
                      <option value="">{t("Semaine", "Week", "Mako")}</option>
                      {dayOptions}
                    </select>
                  </label>
                ) : (
                  <>
                    <label>
                      {t("Date", "Date", "Rana")}
                      <input
                        type="date"
                        min={info.start}
                        max={info.end}
                        value={date}
                        onChange={(e) => {
                          setDate(e.target.value);
                          reset();
                        }}
                      />
                    </label>
                    <label>
                      {t("Séance", "Session", "Darasi")}
                      <select
                        value={slot}
                        onChange={(e) => {
                          reset();
                          select(e.target.value);
                        }}
                      >
                        <option value="">
                          {review ? t("Journée", "Full day", "Yini") : "—"}
                        </option>
                        {slots
                          .filter(
                            (s) =>
                              group &&
                              s.day === (new Date(date).getUTCDay() || 7),
                          )
                          .map((s) => (
                            <option key={s.id} value={s.id}>
                              {time(s)} · {lesson(s)?.subject}
                            </option>
                          ))}
                      </select>
                    </label>
                    <button
                      disabled={!group || !date || (!slot && !review)}
                      onClick={() =>
                        void task(async () => {
                          const rows = await request(query);
                          mark(rows);
                          if (!rows.length)
                            say(
                              t("Aucun élève", "No students", "Babu ɗalibai"),
                            );
                        })
                      }
                    >
                      {t("Charger la liste", "Load roster", "Buɗe jerin")}
                    </button>
                  </>
                )}
              </div>
            )}
            {tab === "slots" &&
              days.map((d, i) => {
                const list = slots.filter(
                  (s) =>
                    s.day === i + 1 && (!weekday || s.day === Number(weekday)),
                );
                return list.length ? (
                  <article key={d}>
                    <h3>{d}</h3>
                    {list.map((s) => (
                      <div className="teachrow" key={s.id}>
                        <b>{time(s)}</b>
                        <span>{caption(lesson(s)!)}</span>
                        <strong>{s.room}</strong>
                        {admin && (
                          <button
                            className="plain"
                            onClick={() => remove(s.id)}
                          >
                            ×
                          </button>
                        )}
                      </div>
                    ))}
                  </article>
                ) : null;
              })}
            {tab === "slots" &&
              !slots.some((s) => !weekday || s.day === Number(weekday)) && (
                <p>
                  {t(
                    "Aucune séance planifiée.",
                    "No sessions scheduled.",
                    "Babu jadawali.",
                  )}
                </p>
              )}
            {tab === "lessons" &&
              info.lessons.map((a) => (
                <div className="teachrow" key={a.id}>
                  {caption(a)} · ×{a.coefficient} · {a.weekly_hours} h
                  <button className="plain" onClick={() => remove(a.id)}>
                    ×
                  </button>
                </div>
              ))}
            {(tab === "people"
              ? info.people
              : tab === "subjects"
                ? info.subjects
                : []
            )?.map((p) => (
              <div className="teachrow" key={p.id}>
                <b>{"number" in p ? p.number : p.code}</b>
                {p.name || "—"} {"title" in p && p.title}
                {"kind" in p && (
                  <>
                    <select
                      aria-label={p.number}
                      className="staff-status"
                      value={p.status}
                      onChange={(e) => {
                        const status = e.target.value;
                        if (
                          status !== "active" &&
                          !confirm(
                            t(
                              "Suspendre aussi l’accès au compte lié ?",
                              "Also suspend linked account access?",
                              "Dakatar da asusu?",
                            ),
                          )
                        )
                          return;
                        void task(async () => {
                          await request(
                            "teaching/people/" + p.id + "/status",
                            "PUT",
                            { kind: p.kind, status },
                          );
                          pick(undefined);
                          await load();
                        });
                      }}
                    >
                      <option value="active">
                        {t("Actif", "Active", "Yana aiki")}
                      </option>
                      <option value="inactive">
                        {t("Inactif", "Inactive", "Ba ya aiki")}
                      </option>
                      <option value="archived">
                        {t("Archivé", "Archived", "A tarihi")}
                      </option>
                    </select>
                    <Attachments
                      path={p.kind + "/" + p.id}
                      request={request}
                      t={t}
                    />
                  </>
                )}
                <button
                  disabled={"status" in p && p.status !== "active"}
                  className="plain"
                  onClick={() => {
                    pick(p);
                    window.scrollTo(0, 0);
                  }}
                >
                  {t("Modifier", "Edit", "Gyara")}
                </button>
              </div>
            ))}
            {tab === "history" && (
              <>
                <div className="teachform">
                  <label>
                    {classLabel}
                    <select
                      value={group}
                      onChange={(e) => {
                        choose(e.target.value);
                        reset();
                      }}
                    >
                      <option value="">—</option>
                      {options(info.classes)}
                    </select>
                  </label>
                  <button
                    disabled={!group}
                    onClick={() =>
                      void task(async () =>
                        report(
                          await request("teaching/history?group=" + group),
                        ),
                      )
                    }
                  >
                    {t("Afficher le bilan", "Show summary", "Duba bayani")}
                  </button>
                </div>
                {history?.length === 0 && (
                  <p>
                    {t(
                      "Aucun appel enregistré.",
                      "No attendance recorded.",
                      "Babu bayanai.",
                    )}
                  </p>
                )}
                {history?.map((row) => (
                  <details key={row.id + row.daily}>
                    <summary>
                      {row.first_name} {row.last_name} · {row.matricule} ·{" "}
                      {row.daily
                        ? t("Journées", "Days", "Kwanaki")
                        : t("Séances", "Sessions", "Darussa")}
                    </summary>
                    <p>
                      {states.present} {row.present} · {states.absent}{" "}
                      {row.absent} · {states.late} {row.late} ({row.minutes}{" "}
                      min) · {states.excused} {row.excused}
                    </p>
                    {row.events.map((e, i) => (
                      <div key={i} className="teachrow">
                        {e.date} {e.time?.slice(0, 5)} {e.subject} ·{" "}
                        {states[e.status]} {e.minutes && e.minutes + " min"}{" "}
                        {e.reason}{" "}
                        {e.status !== "present" && (
                          <Attachments
                            path={"attendance/" + e.record_id}
                            readonly={info.archived}
                            request={request}
                            t={t}
                          />
                        )}
                        {e.decision &&
                          (
                            {
                              pending: t("En attente", "Pending", "Ana jira"),
                              accepted: t("Accepté", "Accepted", "An karɓa"),
                              rejected: t("Refusé", "Rejected", "An ƙi"),
                            } as Record<string, string>
                          )[e.decision]}
                      </div>
                    ))}
                  </details>
                ))}
              </>
            )}
            {tab === "roll" && marks.length > 0 && (
              <>
                <p>
                  {Object.keys(states)
                    .map(
                      (k) =>
                        states[k] +
                        " " +
                        marks.filter((m) => m.status === k).length,
                    )
                    .join(" · ")}
                </p>
                <button
                  className="plain"
                  onClick={() =>
                    mark(
                      marks.map((m) =>
                        m.status ? m : { ...m, status: "present" },
                      ),
                    )
                  }
                >
                  {t(
                    "Marquer les autres présents",
                    "Mark remaining present",
                    "Sauran sun zo",
                  )}
                </button>
                {marks.map((m, i) => (
                  <div className="teachrow" key={m.id}>
                    <strong>
                      {m.first_name} {m.last_name}
                      <br />
                      <small>{m.matricule}</small>
                    </strong>
                    {review && m.record_id && m.status !== "present" && (
                      <Attachments
                        key={m.record_id}
                        path={"attendance/" + m.record_id}
                        request={request}
                        t={t}
                      />
                    )}
                    <select
                      aria-label={m.matricule}
                      disabled={locked(m)}
                      value={m.status || ""}
                      onChange={(e) =>
                        update(i, {
                          status: e.target.value,
                          minutes: null,
                          reason: null,
                          decision: null,
                        })
                      }
                    >
                      <option value="" disabled>
                        —
                      </option>
                      {Object.keys(states)
                        .filter((k) => review || k !== "excused" || locked(m))
                        .map((k) => (
                          <option key={k} value={k}>
                            {states[k]}
                          </option>
                        ))}
                    </select>
                    {m.status === "late" && (
                      <input
                        disabled={locked(m)}
                        type="number"
                        min="1"
                        max="720"
                        placeholder="min"
                        value={m.minutes || ""}
                        onChange={(e) =>
                          update(i, { minutes: Number(e.target.value) || null })
                        }
                      />
                    )}
                    {m.status && m.status !== "present" && (
                      <input
                        disabled={locked(m)}
                        placeholder={t("Justificatif", "Reason", "Dalili")}
                        value={m.reason || ""}
                        onChange={(e) =>
                          update(i, {
                            reason: e.target.value || null,
                            decision: null,
                          })
                        }
                      />
                    )}
                    {review && m.reason && m.status !== "excused" && (
                      <select
                        value={m.decision || "pending"}
                        onChange={(e) =>
                          update(i, { decision: e.target.value })
                        }
                      >
                        <option value="pending">
                          {t("En attente", "Pending", "Ana jira")}
                        </option>
                        <option value="accepted">
                          {t("Accepté", "Accepted", "An karɓa")}
                        </option>
                        <option value="rejected">
                          {t("Refusé", "Rejected", "An ƙi")}
                        </option>
                      </select>
                    )}
                  </div>
                ))}
                <button
                  disabled={!actions.length}
                  onClick={() =>
                    void task(async () => {
                      await request("teaching/roll", "POST", {
                        group,
                        slot: slot || null,
                        day: date,
                        marks: actions.map(
                          ({ id, status, minutes, reason, decision }) => ({
                            id,
                            status,
                            minutes,
                            reason,
                            decision,
                          }),
                        ),
                      });
                      mark(await request(query));
                      say(
                        t("Appel enregistré", "Attendance saved", "An ajiye"),
                      );
                    })
                  }
                >
                  {save} ({actions.length})
                </button>
              </>
            )}
          </section>
        </fieldset>
      )}
    </div>
  );
}
