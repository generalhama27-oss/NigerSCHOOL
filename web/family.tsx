import { useState, useEffect } from "react";
type Child = {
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
  request: (path: string, method?: string, data?: unknown) => Promise<Child[]>;
  t: (fr: string, en: string, ha: string) => string;
  logout: () => void;
}) {
  const [children, set] = useState<Child[]>([]),
    [school, pick] = useState(""),
    [error, fail] = useState("");
  async function refresh(code?: string) {
    try {
      const rows = await request(
        "family",
        code ? "POST" : "GET",
        code ? { code } : undefined,
      );
      set(rows);
      pick(rows[0]?.school_id || "");
      fail("");
    } catch (e) {
      fail((e as Error).message);
    }
  }
  useEffect(() => {
    void refresh();
  }, []);
  return (
    <main
      className="desk"
      style={{ maxWidth: 760, margin: "4vh auto", padding: 20 }}
    >
      <button onClick={logout}>{t("Déconnexion", "Sign out", "Fita")}</button>
      <h1>{t("Mes enfants", "My children", "’Ya’yana")}</h1>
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
              {name}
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
