import {theme, Masthead, type Identity} from "./identity";
import { Papers } from "./papers";
import { Communications } from "./communications";
import { Balance, type FamilyBill } from "./billing";
import { downloadCard } from "./results";
import { useState, useEffect } from "react";
type Notice = {
  id: string;
  school_id: string;
  child_id: string;
  day: string;
  lesson: string | null;
  state: string;
  minutes: number | null;
  decision: string | null;
  read_at: string | null;
};
type Child = {
  brand: Partial<Identity>;
  school_id: string;
  school_name: string;
  child_id: string;
  first_name: string;
  last_name: string;
  matricule: string;
  class_name: string | null;
  year_label: string;
};
export function FamilyView({
  request,
  t,
  logout,
}: {
  request: (path: string, method?: string, data?: unknown) => Promise<any>;
  t: (fr: string, en: string, ha: string) => string;
  logout: () => void;
}) {
  const [bills, setBills] = useState<FamilyBill[]>([]);
  const [children, set] = useState<Child[]>([]),
    [cards, setCards] = useState<
      {
        id: string;
        child_id: string;
        school_id: string;
        year: string;
        period: string;
        version: number;
      }[]
    >([]),
    [alerts, notify] = useState<Notice[]>([]),
    [school, pick] = useState(""),
    [error, fail] = useState("");
  async function refresh(code?: string) {
    try {
      const rows = await request(
        "family",
        code ? "POST" : "GET",
        code ? { code } : undefined,
      );
      notify(await request("family/alerts"));
      setCards(await request("family/reports"));
      setBills(await request("family/billing"));
      set(rows);
      pick((prev) =>
        rows.some((r: Child) => r.school_id === prev)
          ? prev
          : rows[0]?.school_id || "",
      );
      fail("");
    } catch (e) {
      fail((e as Error).message);
    }
  }
  useEffect(() => {
    void refresh();
  }, []);
  const current = children.find(c => c.school_id === school);
  const labels: Record<string, string> = {
    present: t("Présence confirmée", "Present", "Ya zo"),
    late: t("Retard", "Late", "Ya makara"),
    absent: t("Absence", "Absent", "Bai zo ba"),
    excused: t("Excusé", "Excused", "Da uzuri"),
    pending: t("En attente", "Pending", "Ana jira"),
    accepted: t("Justificatif accepté", "Reason accepted", "An karɓa"),
    rejected: t("Justificatif refusé", "Reason rejected", "An ƙi"),
  };
  return (
    <main
      className="desk"
      style={{ ...theme(current?.brand || {}), maxWidth: 760, margin: "4vh auto", padding: 20 }}
    >
      {current && <Masthead data={current.brand} name={current.school_name}/>}
      <button onClick={logout}>{t("Déconnexion", "Sign out", "Fita")}</button>
      <h1>{t("Mes enfants", "My children", "’Ya’yana")}</h1>
      <button onClick={() => void refresh()}>
        {t("Actualiser les notifications", "Refresh alerts", "Sabunta sanarwa")}
      </button>
      <section>
        <select
          aria-label={t("École", "School", "Makaranta")}
          value={school}
          onChange={(e) => pick(e.target.value)}
        >
          {Array.from(
            new Map(children.map((c) => [c.school_id, c.school_name])),
          ).map(([id, name]) => (
            <option key={id} value={id}>
              {name} (
              {alerts.filter((n) => n.school_id === id && !n.read_at).length})
            </option>
          ))}
        </select>
        {children
          .filter((c) => c.school_id === school)
          .map((c) => (
            <article key={c.child_id}>
              <h2>
                {c.first_name} {c.last_name}
              </h2>
              {c.matricule} · {c.year_label} · {c.class_name || "—"}
              <Balance
                rows={bills.filter(
                  (b) => b.school_id === school && b.child_id === c.child_id,
                )}
                request={request}
                t={t}
              />
              <Papers request={request} t={t} child={c.child_id} />
              <Communications
                key={school + c.child_id}
                request={request}
                t={t}
                child={c.child_id}
                school={school}
              />
              {cards
                .filter(
                  (r) => r.school_id === school && r.child_id === c.child_id,
                )
                .map((r) => (
                  <div key={r.id}>
                    <button
                      className="plain"
                      onClick={() =>
                        void downloadCard(
                          request,
                          "family/reports",
                          r.id,
                          r.version,
                        ).catch((e) => fail(e.message))
                      }
                    >
                      {t("Bulletin PDF", "Report PDF", "Sakamako PDF")} ·{" "}
                      {r.year} · {r.period} · V{r.version}
                    </button>
                  </div>
                ))}
              {alerts
                .filter(
                  (n) => n.school_id === school && n.child_id === c.child_id,
                )
                .map((n) => (
                  <div className="teachrow" key={n.id}>
                    <span>
                      {n.day} ·{" "}
                      {n.lesson?.slice(0, 5) || t("Journée", "Day", "Yini")} ·{" "}
                      {labels[n.state]} {n.minutes && n.minutes + " min"}{" "}
                      {n.decision && labels[n.decision]}
                    </span>
                    {!n.read_at && (
                      <button
                        onClick={async () => {
                          try {
                            await request(
                              "family/alerts/" + n.id + "/read",
                              "POST",
                            );
                            await refresh();
                          } catch (e) {
                            fail((e as Error).message);
                          }
                        }}
                      >
                        {t("Marquer comme lu", "Mark as read", "Na karanta")}
                      </button>
                    )}
                  </div>
                ))}
            </article>
          ))}
      </section>
      <form
        onSubmit={(e) => {
          e.preventDefault();
          const code = String(new FormData(e.currentTarget).get("code")).trim();
          if (code) void refresh(code);
          e.currentTarget.reset();
        }}
      >
        <label>
          {t(
            "Code remis par l’école",
            "School invitation code",
            "Lambar makaranta",
          )}
          <input name="code" required minLength={12} />
        </label>
        <button>
          {t("Ajouter une école", "Add a school", "Ƙara makaranta")}
        </button>
      </form>
      {error && <p role="alert">{error}</p>}
    </main>
  );
}
