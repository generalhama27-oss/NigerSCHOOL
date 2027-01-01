import { useState } from "react";
type Tools = {
  request: (url: string, method?: string, data?: unknown) => Promise<any>;
  task: (f: () => Promise<void>) => Promise<void>;
  t: (fr: string, en: string, ha: string) => string;
  say: (s: string) => void;
};
type Access = {
  cycles: { id: string; name: string }[];
  users: { id: string; username: string; cycles: string[] }[];
};
export function Permissions({ request, task, t, say }: Tools) {
  const [access, set] = useState<Access>();
  return (
    <section>
      <details
        onToggle={(e) => {
          if (e.currentTarget.open)
            void task(async () => set(await request("reviewers")));
        }}
      >
        <summary>
          {t(
            "Droits des responsables de cycle",
            "Cycle manager access",
            "Izinin masu kula",
          )}
        </summary>
        {access?.users.map((u) => (
          <form
            key={u.id}
            className="teachrow"
            onSubmit={(e) => {
              e.preventDefault();
              const cycles = new FormData(e.currentTarget).getAll("cycle");
              void task(async () => {
                await request("reviewers/" + u.id, "PUT", { cycles });
                set(await request("reviewers"));
                say(t("Droits enregistrés", "Access saved", "An ajiye izini"));
              });
            }}
          >
            <b>{u.username}</b>
            {access.cycles.map((c) => (
              <label key={c.id}>
                <input
                  style={{ width: "auto" }}
                  name="cycle"
                  type="checkbox"
                  defaultChecked={u.cycles.includes(c.id)}
                  value={c.id}
                />{" "}
                {c.name}
              </label>
            ))}
            <button>{t("Enregistrer", "Save", "Ajiye")}</button>
          </form>
        ))}
      </details>
    </section>
  );
}
type AnnualCard = {
  id: string;
  version: number;
  decision: string;
  general_average: number | null;
  class_rank: number | null;
};
type Row = {
  id: string;
  name: string;
  matricule: string;
  total: number | null;
  rank: number | null;
  parts: (AnnualCard | null)[];
  previous: AnnualCard | null;
  changed: boolean;
  complete: boolean;
  sources: string[];
};
type Summary = {
  students: Row[];
  periods: { id: string; name: string }[];
  scale: number;
  numeric: boolean;
  count: number;
};
type Props = Tools & {
  cid: string;
  pid: string;
  head: boolean;
  refresh: () => Promise<void>;
  download: (id: string, v: number) => Promise<void>;
};
export function Annual({
  cid,
  pid,
  head,
  request,
  task,
  t,
  say,
  refresh,
  download,
}: Props) {
  const [data, set] = useState<Summary>();
  const path = "classes/" + cid + "/";
  const decisions: Record<string, string> = {
    promote: t("Passage", "Promote", "Zai wuce"),
    repeat: t("Redoublement", "Repeat", "Maimaita"),
    defer: t("Décision différée", "Deferred", "An ɗage"),
  };
  const read = async () => set(await request(path + "annual"));
  const rank = t("Rang", "Rank", "Matsayi");
  return (
    <section>
      <div className="wrap">
        {head && (
          <button
            onClick={() => {
              if (
                confirm(
                  t(
                    "Publier toutes les fiches validées de cette classe pour la période sélectionnée ?",
                    "Publish all validated sheets for this class and period?",
                    "Wallafa sakamakon ajin?",
                  ),
                )
              )
                void task(async () => {
                  const r = await request(path + "publish/" + pid, "POST");
                  await refresh();
                  say(
                    t("Fiches publiées", "Sheets published", "An wallafa") +
                      " · " +
                      r.sheets,
                  );
                });
            }}
          >
            {t("Publier la période", "Publish period", "Wallafa lokaci")}
          </button>
        )}
        <button className="plain" onClick={() => void task(read)}>
          {t(
            "Classement et bilan annuel",
            "Ranking and annual summary",
            "Matsayi da sakamakon shekara",
          )}
        </button>
      </div>
      {data && (
        <form
          onSubmit={(e) => {
            e.preventDefault();
            const f = new FormData(e.currentTarget);
            const choices = data.students
              .filter((r) => r.complete && f.get(r.id))
              .map((r) => ({
                student: r.id,
                sources: r.sources,
                decision: f.get(r.id),
                version: r.previous?.version || 0,
              }));
            if (!choices.length) {
              say(
                t(
                  "Sélectionnez une décision.",
                  "Select a decision.",
                  "Zaɓi shawara.",
                ),
              );
              return;
            }
            if (
              confirm(
                t(
                  "Publier les bulletins annuels sélectionnés ?",
                  "Publish selected annual reports?",
                  "Wallafa sakamakon shekara?",
                ) +
                  " (" +
                  choices.length +
                  ")",
              )
            )
              void task(async () => {
                await request(path + "annual", "POST", { decisions: choices });
                await read();
                say(
                  t(
                    "Bulletins annuels publiés",
                    "Annual reports published",
                    "An wallafa sakamakon shekara",
                  ),
                );
                e.target instanceof HTMLFormElement && e.target.reset();
              });
          }}
        >
          <h3>{t("Conseil de classe", "Class council", "Majalisar aji")}</h3>
          {data.students.map((r) => (
            <div key={r.id} className="teachrow">
              <strong>
                {r.name}
                <br />
                <small>{r.matricule}</small>
              </strong>
              <span>
                {data.periods.map((p, i) => (
                  <div key={p.id}>
                    {p.name} ·{" "}
                    {r.parts[i]?.general_average ?? (r.parts[i] ? "✓" : "—")}{" "}
                    {r.parts[i]?.class_rank &&
                      " · " + rank + " " + r.parts[i]?.class_rank}
                  </div>
                ))}
              </span>
              <span>
                {!r.complete ? (
                  t(
                    "Périodes manquantes",
                    "Missing periods",
                    "Babu cikakken bayani",
                  )
                ) : r.total != null ? (
                  <b>
                    {r.total} / {data.scale} · {rank} {r.rank}/{data.count}
                  </b>
                ) : data.numeric ? (
                  t("Non classé", "Unranked", "Babu matsayi")
                ) : (
                  t("Compétences", "Skills", "Ƙwarewa")
                )}
                {r.changed && (
                  <div>{t("À republier", "Republish", "Sake wallafawa")}</div>
                )}
                {r.previous && (
                  <button
                    type="button"
                    className="plain"
                    onClick={() =>
                      void task(() =>
                        download(r.previous!.id, r.previous!.version),
                      )
                    }
                  >
                    {decisions[r.previous.decision]} · PDF V{r.previous.version}
                  </button>
                )}
              </span>
              {head && r.complete && (
                <select name={r.id} aria-label={r.matricule}>
                  <option value="">—</option>
                  {Object.entries(decisions).map(([k, v]) => (
                    <option
                      disabled={!r.changed && k === r.previous?.decision}
                      value={k}
                      key={k}
                    >
                      {v}
                    </option>
                  ))}
                </select>
              )}
            </div>
          ))}
          {head && (
            <button>
              {t(
                "Publier les bulletins annuels",
                "Publish annual reports",
                "Wallafa sakamakon shekara",
              )}
            </button>
          )}
        </form>
      )}
    </section>
  );
}
