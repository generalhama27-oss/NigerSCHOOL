import { useEffect, useState, type FormEvent } from "react";
import { ArrowLeft, Plus, ChevronRight } from "lucide-react";
import { translate } from "./i18n";
import "./school.css";

type Person = { first_name: string; last_name: string };
type Parent = Person & { phone: string };
type Contact = Parent & { id: string; children: number };
type Guardian = {
  parent: string | Parent;
  relationship: string;
  primary: boolean;
  legal: boolean;
};
type Student = Person & {
  id: string;
  matricule: string;
  year: string;
  class_name: string;
  class_id: string;
};
type Folder = Student & {
  birth_date: string | null;
  guardians: Guardian[];
  history: {
    year: string;
    class_name: string;
    enrollment_date: string;
    status: string;
  }[];
};
type Group = {
  id: string;
  name: string;
  year: string;
  capacity: number | null;
  occupied: number;
  is_current: boolean;
};
type Props = {
  lang: string;
  roles: string[];
  request: (path: string, method?: string, body?: unknown) => Promise<any>;
};
const blank = (): Guardian => ({
  parent: { first_name: "", last_name: "", phone: "" },
  relationship: "",
  primary: false,
  legal: true,
});
export function SchoolDesk({ lang, roles, request }: Props) {
  const tr = translate(lang);
  const t = (fr: string, en: string, ha: string) =>
    lang === "en" ? en : lang === "ha" ? ha : fr;
  const secretary = roles.includes("secretariat"),
    direction = roles.includes("direction"),
    family = secretary || direction;
  const [rows, setRows] = useState<Student[]>([]),
    [groups, setGroups] = useState<Group[]>([]),
    [parents, setParents] = useState<Contact[]>([]);
  const [view, setView] = useState("students"),
    [folder, select] = useState<Folder>(),
    [parent, choose] = useState<Contact>(),
    [links, setLinks] = useState<Guardian[]>([]);
  const [year, setYear] = useState(""),
    [cls, setCls] = useState(""),
    [q, search] = useState(""),
    [page, go] = useState(0),
    [busy, wait] = useState(false),
    [error, fail] = useState(""),
    [notice, say] = useState("");
  const [target, pick] = useState("");
  const years = Array.from(new Set(groups.map((g) => g.year)));
  const results = (
    view === "parents"
      ? parents
      : rows.filter((r) => r.year === year && (!cls || r.class_id === cls))
  ).filter((r) =>
    [r.first_name, r.last_name, "phone" in r ? r.phone : r.matricule]
      .join(" ")
      .toLowerCase()
      .includes(q.trim().toLowerCase()),
  );
  const choices = groups.filter(
    (g) => view !== "renew" || !folder?.history.some((h) => h.year === g.year),
  );
  const current = groups.find((g) => g.is_current)?.year;
  const next = (Number(current?.split("-")[0]) || new Date().getFullYear()) + 1;
  function move(v: string) {
    setView(v);
    fail("");
    say("");
    pick("");
    window.scrollTo(0, 0);
  }
  function filter() {
    go(0);
    search("");
    setCls("");
  }
  async function task(fn: () => Promise<void>) {
    if (busy) return;
    wait(true);
    fail("");
    say("");
    try {
      await fn();
    } catch (e) {
      fail(
        e instanceof TypeError ? "Réseau indisponible." : (e as Error).message,
      );
    } finally {
      wait(false);
    }
  }
  async function load() {
    const [students, classes, contacts] = await Promise.all([
      request("students"),
      request("school-classes"),
      family ? request("parents") : Promise.resolve([]),
    ]);
    setRows(students);
    setGroups(classes);
    setParents(contacts);
    setYear(
      (y) =>
        y ||
        classes.find((g: Group) => g.is_current)?.year ||
        classes[0]?.year ||
        "",
    );
  }
  useEffect(() => {
    void task(load);
  }, []);
  const link = (i: number, patch: Partial<Guardian>) =>
    setLinks(
      links.map((l, j) =>
        i === j
          ? { ...l, ...patch }
          : patch.primary
            ? { ...l, primary: false }
            : l,
      ),
    );
  const name = (x: Person) => x.first_name + " " + x.last_name;
  const field = (label: string, key: string, value = "", type = "text") => (
    <label>
      {label}
      <input
        type={type}
        required={key !== "birth_date"}
        name={key}
        defaultValue={value}
      />
    </label>
  );
  const names = (person?: Person) => (
    <div className="grid">
      {field(
        t("Prénom", "First name", "Suna"),
        "first_name",
        person?.first_name,
      )}
      {field(
        t("Nom", "Last name", "Sunan iyali"),
        "last_name",
        person?.last_name,
      )}
    </div>
  );
  function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const data = Object.fromEntries(new FormData(e.currentTarget));
    void task(async () => {
      if (view === "year") {
        const result = await request("school-years", "POST", data);
        await load();
        setYear(result.year);
        filter();
        move("students");
      } else if (view === "parent") {
        await request("parents/" + parent?.id, "PUT", data);
        await load();
        filter();
        move("parents");
      } else {
        const body = {
          student: { ...data, birth_date: data.birth_date || null },
          guardians: links,
        };
        if (
          view !== "renew" &&
          (!links.some((l) => l.primary) || !links.some((l) => l.legal))
        )
          throw Error("invalid_family");
        const saved: Folder =
          view === "edit"
            ? await request("students/" + folder?.id, "PUT", body)
            : await request("enrollments", "POST", {
                class_id: target,
                student: view === "renew" ? folder?.id : body,
              });
        select(saved);
        await load();
        filter();
        setYear(saved.history[0].year);
        move("detail");
      }
      say(
        t(
          "Enregistrement confirmé.",
          "Saved successfully.",
          "An adana bayanai.",
        ),
      );
    });
  }
  const list = view === "students" || view === "parents";
  const back = list
    ? ""
    : view === "parent"
      ? "parents"
      : view === "edit" || view === "renew"
        ? "detail"
        : "students";
  const contacts = t(
    "Parents et tuteurs",
    "Parents and guardians",
    "Iyaye da masu kula",
  );
  const add = t("Nouvelle inscription", "New enrolment", "Sabuwar rajista");
  const renew = t("Réinscrire", "Re-enrol", "Sake rajista");
  const yearTitle = t(
    "Préparer la rentrée",
    "Prepare next year",
    "Shirya sabuwar shekara",
  );
  return (
    <div className="desk" aria-busy={busy}>
      {!list && (
        <button className="plain" disabled={busy} onClick={() => move(back)}>
          <ArrowLeft />
          {tr("Retour")}
        </button>
      )}
      {list && (
        <div className="line">
          <div className="wrap">
            {family &&
              ["students", "parents"].map((v) => (
                <button
                  key={v}
                  className={v === view ? "" : "plain"}
                  onClick={() => {
                    filter();
                    move(v);
                  }}
                >
                  {v === "parents"
                    ? contacts
                    : t("Élèves", "Students", "Ɗalibai")}
                </button>
              ))}
          </div>
          <div className="wrap">
            {direction && (
              <button className="plain" onClick={() => move("year")}>
                {yearTitle}
              </button>
            )}
            {secretary && (
              <button
                onClick={() => {
                  select(undefined);
                  setLinks([{ ...blank(), primary: true }]);
                  move("new");
                  pick(cls);
                }}
              >
                <Plus />
                {add}
              </button>
            )}
          </div>
        </div>
      )}
      {error && <p role="alert">{tr(error)}</p>}
      {notice && <p role="status">{notice}</p>}
      {list ? (
        <section>
          <div className="filters">
            <input
              value={q}
              placeholder={
                view === "students"
                  ? t(
                      "Nom ou matricule",
                      "Name or student ID",
                      "Suna ko lambar ɗalibi",
                    )
                  : t("Nom ou téléphone", "Name or phone", "Suna ko waya")
              }
              onChange={(e) => {
                search(e.target.value);
                go(0);
              }}
            />
            {view === "students" && (
              <>
                <select
                  aria-label={t("Année", "Year", "Shekara")}
                  value={year}
                  onChange={(e) => {
                    setYear(e.target.value);
                    setCls("");
                    go(0);
                  }}
                >
                  {years.map((y) => (
                    <option key={y}>{y}</option>
                  ))}
                </select>
                <select
                  aria-label={t("Classe", "Class", "Aji")}
                  value={cls}
                  onChange={(e) => {
                    setCls(e.target.value);
                    go(0);
                  }}
                >
                  <option value="">
                    {t("Toutes les classes", "All classes", "Dukkan azuzuwa")}
                  </option>
                  {groups
                    .filter((g) => g.year === year)
                    .map((g) => (
                      <option key={g.id} value={g.id}>
                        {g.name}
                      </option>
                    ))}
                </select>
              </>
            )}
          </div>
          <div className="line">
            <strong>
              {results.length} {t("résultat(s)", "result(s)", "sakamako")}
            </strong>
            <div className="wrap">
              <button
                className="plain"
                disabled={!page}
                onClick={() => go(page - 1)}
              >
                ‹ {t("Précédent", "Previous", "Baya")}
              </button>
              {page + 1} / {Math.max(1, Math.ceil(results.length / 20))}
              <button
                className="plain"
                disabled={(page + 1) * 20 >= results.length}
                onClick={() => go(page + 1)}
              >
                {t("Suivant", "Next", "Gaba")} ›
              </button>
            </div>
          </div>
          {results.slice(page * 20, page * 20 + 20).map((r) => (
            <button
              className="entry"
              key={r.id}
              disabled={busy || ("phone" in r && !secretary)}
              onClick={() => {
                if ("phone" in r) {
                  choose(r);
                  move("parent");
                } else
                  void task(async () => {
                    select(await request("students/" + r.id));
                    move("detail");
                  });
              }}
            >
              <b>{name(r)}</b>
              <span>{"phone" in r ? r.phone : r.matricule}</span>
              <span>
                {"phone" in r
                  ? r.children + " " + t("enfant(s)", "child(ren)", "yara")
                  : r.class_name}
              </span>
              <ChevronRight />
            </button>
          ))}
          {!busy && !results.length && <p>{tr("Aucun résultat.")}</p>}
        </section>
      ) : view === "detail" && folder ? (
        <>
          <section>
            <small>{folder.matricule}</small>
            <h2>{name(folder)}</h2>
            <p>{folder.birth_date}</p>
            {secretary && (
              <div className="wrap">
                <button
                  onClick={() => {
                    setLinks(folder.guardians);
                    move("edit");
                  }}
                >
                  {tr("Modifier")}
                </button>
                <button onClick={() => move("renew")}>{renew}</button>
              </div>
            )}
          </section>
          <section>
            <h2>
              {t("Historique scolaire", "Enrolment history", "Tarihin karatu")}
            </h2>
            {folder.history.map((h, i) => (
              <p key={i}>
                {h.year} · {h.class_name} · {h.enrollment_date}
              </p>
            ))}
          </section>
          {family && (
            <section>
              <h2>{contacts}</h2>
              {folder.guardians.map((g, i) => {
                const person = parents.find((p) => p.id === g.parent);
                return (
                  <p key={i}>
                    {person && name(person)} · {g.relationship} ·{" "}
                    {person?.phone}{" "}
                    {g.primary &&
                      " · " +
                        t(
                          "Contact principal",
                          "Primary contact",
                          "Babban abokin tuntuɓa",
                        )}{" "}
                    {g.legal &&
                      " · " +
                        t(
                          "Responsable légal",
                          "Legal guardian",
                          "Mai kula bisa doka",
                        )}
                  </p>
                );
              })}
            </section>
          )}
        </>
      ) : (
        <form onSubmit={submit} key={view}>
          {view === "year" ? (
            <>
              <h2>{yearTitle}</h2>
              <p>
                {t(
                  "Les classes et capacités seront copiées sans changer l’année en cours.",
                  "Classes and capacities will be copied without changing the current year.",
                  "Za a kwafi azuzuwa da adadin kujeru ba tare da canza shekarar yanzu ba.",
                )}
              </p>
              <div className="grid">
                {field(
                  tr("Début de l’année"),
                  "start",
                  next + "-10-01",
                  "date",
                )}
                {field(
                  tr("Fin de l’année"),
                  "end",
                  next + 1 + "-06-30",
                  "date",
                )}
              </div>
            </>
          ) : view === "parent" ? (
            <>
              <h2>{contacts}</h2>
              {names(parent)}
              {field(tr("Téléphone"), "phone", parent?.phone)}
              <p>
                {t(
                  "Cette modification concerne tous les enfants liés.",
                  "This affects all linked children.",
                  "Wannan gyara ya shafi duk yaran da aka haɗa.",
                )}
              </p>
            </>
          ) : (
            <>
              <h2>
                {view === "renew"
                  ? renew + " · " + (folder && name(folder))
                  : view === "new"
                    ? add
                    : folder?.matricule}
              </h2>
              {view !== "edit" && (
                <label>
                  {t("Année et classe", "Year and class", "Shekara da aji")}
                  <select
                    required
                    value={target}
                    onChange={(e) => pick(e.target.value)}
                  >
                    <option value="">
                      {t("Choisir une classe", "Select a class", "Zaɓi aji")}
                    </option>
                    {choices.map((g) => (
                      <option
                        key={g.id}
                        value={g.id}
                        disabled={
                          g.capacity !== null && g.occupied >= g.capacity
                        }
                      >
                        {g.year} · {g.name} ({g.occupied}/{g.capacity ?? "∞"})
                      </option>
                    ))}
                  </select>
                </label>
              )}
              {view === "renew" && !choices.length && (
                <p>
                  {t(
                    "La direction doit préparer la prochaine rentrée.",
                    "Management must prepare the next school year.",
                    "Shugabanci ya shirya sabuwar shekara tukuna.",
                  )}
                </p>
              )}
              {view !== "renew" && (
                <>
                  {names(folder)}
                  {field(
                    t("Date de naissance", "Date of birth", "Ranar haihuwa"),
                    "birth_date",
                    folder?.birth_date || "",
                    "date",
                  )}
                  {links.map((g, i) => (
                    <fieldset key={i}>
                      <legend>
                        {contacts} · {i + 1}
                      </legend>
                      <label>
                        {t("Rattachement", "Link", "Haɗawa")}
                        <select
                          value={typeof g.parent === "string" ? g.parent : ""}
                          onChange={(e) =>
                            link(i, {
                              parent: e.target.value || blank().parent,
                            })
                          }
                        >
                          <option value="">
                            {t(
                              "Nouveau responsable",
                              "New guardian",
                              "Sabon mai kula",
                            )}
                          </option>
                          {parents.map((p) => (
                            <option key={p.id} value={p.id}>
                              {name(p)} · {p.phone}
                            </option>
                          ))}
                        </select>
                      </label>
                      {typeof g.parent !== "string" && (
                        <div className="grid">
                          {(["first_name", "last_name", "phone"] as const).map(
                            (k) => (
                              <label key={k}>
                                {k === "phone"
                                  ? tr("Téléphone")
                                  : k === "first_name"
                                    ? t("Prénom", "First name", "Suna")
                                    : t("Nom", "Last name", "Sunan iyali")}
                                <input
                                  required
                                  value={(g.parent as Parent)[k]}
                                  onChange={(e) =>
                                    link(i, {
                                      parent: {
                                        ...(g.parent as Parent),
                                        [k]: e.target.value,
                                      },
                                    })
                                  }
                                />
                              </label>
                            ),
                          )}
                        </div>
                      )}
                      <label>
                        {t("Lien de parenté", "Relationship", "Dangantaka")}
                        <input
                          required
                          value={g.relationship}
                          onChange={(e) =>
                            link(i, { relationship: e.target.value })
                          }
                        />
                      </label>
                      <div className="wrap">
                        <label className="flag">
                          <input
                            type="radio"
                            checked={g.primary}
                            onChange={() => link(i, { primary: true })}
                          />
                          {t(
                            "Contact principal",
                            "Primary contact",
                            "Babban abokin tuntuɓa",
                          )}
                        </label>
                        <label className="flag">
                          <input
                            type="checkbox"
                            checked={g.legal}
                            onChange={(e) =>
                              link(i, { legal: e.target.checked })
                            }
                          />
                          {t(
                            "Responsable légal",
                            "Legal guardian",
                            "Mai kula bisa doka",
                          )}
                        </label>
                        {links.length > 1 && (
                          <button
                            type="button"
                            className="plain"
                            onClick={() =>
                              setLinks(links.filter((_, j) => i !== j))
                            }
                          >
                            {tr("Retirer")}
                          </button>
                        )}
                      </div>
                    </fieldset>
                  ))}
                  {links.length < 10 && (
                    <button
                      type="button"
                      className="plain"
                      onClick={() => setLinks([...links, blank()])}
                    >
                      <Plus />
                      {t(
                        "Ajouter un responsable",
                        "Add guardian",
                        "Ƙara mai kula",
                      )}
                    </button>
                  )}
                </>
              )}
            </>
          )}
          <footer>
            <button
              type="button"
              className="plain"
              disabled={busy}
              onClick={() => move(back)}
            >
              {tr("Annuler")}
            </button>
            <button disabled={busy || (view === "renew" && !choices.length)}>
              {tr("Enregistrer")}
            </button>
          </footer>
        </form>
      )}
    </div>
  );
}
