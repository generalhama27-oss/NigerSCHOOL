import { useState, type FormEvent } from "react";
import { createRoot } from "react-dom/client";
import {
  BookOpen,
  Landmark,
  CalendarDays,
  SlidersHorizontal,
  Check,
  ArrowRight,
  ArrowLeft,
  LogOut,
  Upload,
  ShieldCheck,
  Plus,
  CircleCheck,
} from "lucide-react";
import "./style.css";

type Cycle = {
  code: string;
  name: string;
  levels: string[];
  periods: number;
  scale: number | null;
};
type School = {
  code: string;
  revision: number;
  name: string;
  city: string;
  phone: string;
  address: string;
  email: string;
  color: string;
  language: string;
  pattern: string;
  logo: string;
  start: string;
  end: string;
  cycles: Cycle[];
  modules: string[];
};
const steps = [
  "Établissement",
  "Organisation scolaire",
  "Modules",
  "Vérification",
];
const icons = [Landmark, CalendarDays, SlidersHorizontal, ShieldCheck];
const titles = [
  "Identité de l’établissement",
  "Année et cycles",
  "Modules disponibles",
  "Vérifiez vos choix",
];
const labels: Record<string, string> = {
  attendance: "Présences",
  finance: "Finance",
  messages: "Messagerie",
  assignments: "Devoirs",
  discipline: "Discipline",
  documents: "Documents",
};
const languages: Record<string, string> = {
  fr: "Français",
  ha: "Haoussa",
  en: "Anglais",
};
const templates: Cycle[] = [
  {
    code: "MAT",
    name: "Maternelle",
    levels: ["PS", "MS", "GS"],
    periods: 3,
    scale: null,
  },
  {
    code: "PRI",
    name: "Primaire",
    levels: ["CI", "CP", "CE1", "CE2", "CM1", "CM2"],
    periods: 3,
    scale: 20,
  },
  {
    code: "COL",
    name: "Collège",
    levels: ["6e", "5e", "4e", "3e"],
    periods: 3,
    scale: 20,
  },
  {
    code: "LYC",
    name: "Lycée",
    levels: ["2nde", "1re", "Terminale"],
    periods: 3,
    scale: 20,
  },
];
async function api(path: string, token = "", data?: unknown) {
  const response = await fetch("/api/v1/" + path, {
    method: data ? (token && path === "configuration" ? "PUT" : "POST") : "GET",
    headers: {
      "Content-Type": "application/json",
      ...(token ? { Authorization: "Bearer " + token } : {}),
    },
    body: JSON.stringify(data),
  });
  if (response.status === 204) return;
  const result = await response.json();
  if (!response.ok) {
    const detail = result.detail;
    throw new Error(
      detail === "otp_required"
        ? "Saisissez votre code de sécurité."
        : detail === "mfa_enrollment_required"
          ? "Activez le second facteur sur le réseau de l’école."
          : response.status === 401
            ? "Identifiants incorrects ou session expirée."
            : response.status === 403
              ? "Accès réservé à la direction."
              : response.status === 409
                ? detail
                : response.status === 429
                  ? "Trop de tentatives. Réessayez plus tard."
                  : Array.isArray(detail)
                    ? "Champ incorrect : " + detail[0].loc.slice(1).join(" · ")
                    : "Impossible de traiter la demande.",
    );
  }
  return result;
}
function App() {
  const [school, set] = useState<School | null>(null),
    [original, base] = useState<School | null>(null);
  const [session, auth] = useState({ access_token: "", refresh_token: "" });
  const [step, go] = useState(0),
    [error, warn] = useState(""),
    [busy, wait] = useState(false);
  const update = (values: Partial<School>) =>
    school && set({ ...school, ...values });
  const move = (n: number) => {
    warn("");
    go(n);
    window.scrollTo(0, 0);
  };
  const cycle = (i: number, patch: Partial<Cycle>) =>
    school &&
    update({
      cycles: school.cycles.map((c, j) => (i === j ? { ...c, ...patch } : c)),
    });
  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    if (busy) return;
    warn("");
    wait(true);
    try {
      if (!school) {
        const data = Object.fromEntries(new FormData(e.currentTarget));
        const tokens = await api("auth/login", "", data);
        const result = await api("configuration", tokens.access_token);
        auth(tokens);
        base(result);
        set(result);
      } else if (
        step === 1 &&
        (!school.cycles.length ||
          school.cycles.some((c) => !c.levels.filter(Boolean).length) ||
          school.end <= school.start)
      ) {
        warn("Vérifiez les dates et ajoutez au moins un niveau par cycle.");
      } else if (step < 3) move(step + 1);
      else {
        const { code, ...body } = school;
        const result = await api("configuration", session.access_token, body);
        set(result);
        base(result);
        move(4);
      }
    } catch (e) {
      warn((e as Error).message);
    } finally {
      wait(false);
    }
  }
  async function logo(file?: File) {
    if (!file) return;
    try {
      if (file.size > 5000000) throw Error();
      const img = await createImageBitmap(file),
        canvas = document.createElement("canvas");
      canvas.width = canvas.height = 160;
      const k = 160 / Math.max(img.width, img.height);
      canvas
        .getContext("2d")!
        .drawImage(
          img,
          (160 - img.width * k) / 2,
          (160 - img.height * k) / 2,
          img.width * k,
          img.height * k,
        );
      img.close();
      update({ logo: canvas.toDataURL() });
      warn("");
    } catch {
      warn("Choisissez une image PNG ou JPEG de moins de 5 Mo.");
    }
  }
  const brand = (
    <div className="brand">
      <BookOpen size={30} /> NigerSCHOOL
    </div>
  );
  const alert = error && <p role="alert">{error}</p>;
  if (!school)
    return (
      <main className="login">
        <form onSubmit={submit}>
          {brand}
          <h1>Accès direction</h1>
          <p>Connectez-vous pour configurer votre établissement.</p>
          <label>
            Identifiant
            <input required name="username" autoComplete="username" />
          </label>
          <label>
            Mot de passe
            <input
              required
              type="password"
              name="password"
              autoComplete="current-password"
            />
          </label>
          <label>
            Code de sécurité à distance (facultatif sur place)
            <input name="otp" autoComplete="one-time-code" />
          </label>
          {alert}
          <button disabled={busy}>
            Se connecter <ArrowRight />
          </button>
        </form>
      </main>
    );
  const field = (
    key:
      | "name"
      | "city"
      | "address"
      | "phone"
      | "email"
      | "pattern"
      | "start"
      | "end",
    label: string,
    type = "text",
  ) => (
    <label>
      {label}
      <input
        type={type}
        required={!["phone", "email", "address"].includes(key)}
        disabled={type === "date" && !!original?.start}
        value={school[key] ?? ""}
        onChange={(e) => update({ [key]: e.target.value })}
      />
    </label>
  );
  return (
    <div className="layout">
      <aside>
        {brand}
        <small>CONFIGURATION</small>
        {steps.map((name, i) => {
          const Icon = i < step ? Check : icons[i];
          return (
            <button
              key={name}
              disabled={i >= step || step === 4 || busy}
              className={i === step ? "active" : ""}
              onClick={() => move(i)}
            >
              <Icon />
              {name}
            </button>
          );
        })}
        <svg viewBox="0 0 300 170" aria-hidden="true">
          <circle cx="220" cy="55" r="36" fill="#ffc36a" />
          <path fill="#226853" d="M0 90Q75 46 165 104T300 83V170H0" />
          <path fill="#39856c" d="M0 120Q100 165 190 115T300 122V170H0" />
          <path fill="#f5d8a5" d="M60 96H228V143H60z" />
          <path
            fill="#e99154"
            d="M48 96L73 73H211L240 96M112 91L145 60L178 91"
          />
          <path fill="#fff3d4" d="M115 91L145 66L175 91V143H115" />
          <path
            stroke="#134b40"
            strokeWidth="12"
            d="M79 108V126M99 108V126M191 108V126M211 108V126M142 115V143M150 115V143"
          />
          <circle cx="145" cy="93" r="7" fill="#134b40" />
        </svg>
      </aside>
      <main>
        <header>
          <strong>{school.code}</strong>
          <button
            className="plain"
            onClick={() => {
              void api("auth/logout", "", {
                refresh_token: session.refresh_token,
              }).catch(() => {});
              auth({ access_token: "", refresh_token: "" });
              set(null);
              move(0);
            }}
          >
            <LogOut /> Déconnexion
          </button>
        </header>
        {step === 4 ? (
          <article>
            <CircleCheck size={48} />
            <h1>Configuration enregistrée</h1>
            <p>
              {school.name} · Version {school.revision}
            </p>
            <button onClick={() => move(0)}>Modifier les paramètres</button>
          </article>
        ) : (
          <form onSubmit={submit}>
            <small>ÉTAPE {step + 1} SUR 4</small>
            <h1>{titles[step]}</h1>
            {step === 0 && (
              <>
                <section className="logo">
                  <div style={{ background: school.color }}>
                    {school.logo ? (
                      <img alt="Logo" src={school.logo} />
                    ) : (
                      <Landmark size={32} />
                    )}
                  </div>
                  <label className="upload">
                    <Upload /> Choisir un logo
                    <input
                      hidden
                      type="file"
                      accept="image/png,image/jpeg"
                      onChange={(e) => logo(e.target.files?.[0])}
                    />
                  </label>
                  {school.logo && (
                    <button
                      type="button"
                      className="plain"
                      onClick={() => update({ logo: "" })}
                    >
                      Retirer
                    </button>
                  )}
                  <label>
                    Couleur
                    <input
                      type="color"
                      value={school.color}
                      onChange={(e) => update({ color: e.target.value })}
                    />
                  </label>
                </section>
                {field("name", "Nom de l’établissement")}
                <div className="grid">
                  {field("city", "Ville")}
                  {field("address", "Adresse")}
                  {field("phone", "Téléphone", "tel")}
                  {field("email", "Adresse e-mail", "email")}
                  <label>
                    Langue par défaut
                    <select
                      value={school.language}
                      onChange={(e) => update({ language: e.target.value })}
                    >
                      {Object.entries(languages).map(([k, v]) => (
                        <option key={k} value={k}>
                          {v}
                        </option>
                      ))}
                    </select>
                  </label>
                  {field("pattern", "Format du matricule")}
                </div>
                <p>
                  Exemple de format : NS-{"{YYYY}"}-{"{NNNNN}"} ou HOR/{"{YY}"}/
                  {"{NNNN}"}
                </p>
              </>
            )}
            {step === 1 && (
              <>
                <div className="grid">
                  {field("start", "Début de l’année", "date")}
                  {field("end", "Fin de l’année", "date")}
                </div>
                <p>
                  {original?.start
                    ? "Les dates de l’année en cours et les niveaux existants sont protégés. "
                    : ""}
                  Les nouvelles périodes sont réparties à parts égales.
                </p>
                {school.cycles.map((c, i) => (
                  <section key={c.code}>
                    <strong>{c.name}</strong>
                    <div className="grid">
                      <label>
                        Périodes
                        <select
                          value={c.periods}
                          onChange={(e) =>
                            cycle(i, { periods: Number(e.target.value) })
                          }
                        >
                          <option value={2}>Semestres</option>
                          <option value={3}>Trimestres</option>
                        </select>
                      </label>
                      {c.scale === null ? (
                        <p>Évaluation par compétences</p>
                      ) : (
                        <label>
                          Barème sur
                          <input
                            type="number"
                            min="1"
                            max="9999"
                            required
                            value={c.scale || ""}
                            onChange={(e) =>
                              cycle(i, { scale: Number(e.target.value) })
                            }
                          />
                        </label>
                      )}
                    </div>
                    <label>
                      Niveaux séparés par des virgules
                      <input
                        required
                        defaultValue={c.levels.join(", ")}
                        onChange={(e) =>
                          cycle(i, {
                            levels: e.target.value
                              .split(",")
                              .map((x) => x.trim())
                              .filter(Boolean),
                          })
                        }
                      />
                    </label>
                    {!original?.cycles.some((x) => x.code === c.code) && (
                      <button
                        type="button"
                        className="plain"
                        onClick={() =>
                          update({
                            cycles: school.cycles.filter((x) => x !== c),
                          })
                        }
                      >
                        Retirer
                      </button>
                    )}
                  </section>
                ))}
                <div className="wrap">
                  {templates
                    .filter(
                      (t) => !school.cycles.some((c) => c.code === t.code),
                    )
                    .map((t) => (
                      <button
                        type="button"
                        key={t.code}
                        className="plain"
                        onClick={() =>
                          update({ cycles: [...school.cycles, t] })
                        }
                      >
                        <Plus />
                        {t.name}
                      </button>
                    ))}
                </div>
              </>
            )}
            {step === 2 && (
              <>
                <p>
                  Ces préférences prépareront l’accès aux modules au fil de leur
                  développement.
                </p>
                <div className="grid">
                  {Object.entries(labels).map(([k, v]) => (
                    <label className="option" key={k}>
                      {v}
                      <input
                        type="checkbox"
                        checked={school.modules.includes(k)}
                        onChange={(e) =>
                          update({
                            modules: e.target.checked
                              ? [...school.modules, k]
                              : school.modules.filter((x) => x !== k),
                          })
                        }
                      />
                    </label>
                  ))}
                </div>
              </>
            )}
            {step === 3 && (
              <>
                <section>
                  <strong>{school.name}</strong>
                  <p>
                    {[school.address, school.city, school.phone, school.email]
                      .filter(Boolean)
                      .join(" · ")}
                  </p>
                  <p>
                    {languages[school.language]} · {school.pattern} ·{" "}
                    {school.color}
                  </p>
                </section>
                <section>
                  <strong>
                    Du {school.start} au {school.end}
                  </strong>
                  {school.cycles.map((c) => (
                    <p key={c.code}>
                      {c.name} · {c.levels.join(", ")} ·{" "}
                      {c.periods === 2 ? "Semestres" : "Trimestres"} ·{" "}
                      {c.scale ? "Sur " + c.scale : "Compétences"}
                    </p>
                  ))}
                </section>
                <section>
                  <strong>Modules</strong>
                  <p>
                    {school.modules.map((k) => labels[k]).join(" · ") ||
                      "Aucun module optionnel"}
                  </p>
                </section>
              </>
            )}
            {alert}
            <footer>
              {step > 0 && (
                <button
                  type="button"
                  className="plain"
                  disabled={busy}
                  onClick={() => move(step - 1)}
                >
                  <ArrowLeft /> Retour
                </button>
              )}
              <button disabled={busy}>
                {step === 3 ? "Enregistrer" : "Continuer"} <ArrowRight />
              </button>
            </footer>
          </form>
        )}
      </main>
    </div>
  );
}
createRoot(document.getElementById("root")!).render(<App />);
