import {MobileReport, useLoginSchool} from "./demo";
import {theme, Masthead, type Identity} from "./identity";
import { Oversight } from "./oversight";
import { Papers } from "./papers";
import { Communications } from "./communications";
import { Finance } from "./finance";
import { Results } from "./results";
import { Teaching } from "./teaching";
import { FamilyView } from "./family";
import { SchoolDesk } from "./school";
import { translate } from "./i18n";
import { useEffect, useState, type FormEvent } from "react";
import { createRoot } from "react-dom/client";
import {
  BookOpen,
  Wallet,
  Mail,
  FileText,
  LayoutDashboard,
  Users,
  ShieldCheck,
  Settings,
  LogOut,
  ArrowRight,
  GraduationCap,
  School as Building,
  Presentation,
  Plus,
  UserRound,
  KeyRound,
  ChevronRight,
  Eye,
  EyeOff,
  Menu,
  X,
  CalendarDays,
  LockKeyhole,
} from "lucide-react";
import { Wizard, type School } from "./src";
import "./portal.css";
import "./experience.css";

type Profile = Identity & {
  username: string;
  id: string;
  roles: string[];
  permissions: string[];
  school: { login_key:string; name: string; code: string; city: string; year: string };
  cycles?: { name: string; students: number; classes: number }[];
  teachers?: number;
  language: string;
};
type Account = Pick<Profile, "id" | "username" | "roles"> & {
  is_active: boolean;
};
type Session = {
  roles: string[];
  access_token: string;
  refresh_token: string;
  must_change_password: boolean;
};
type Matrix = Record<string, string[]>;
const roles: Record<string, string> = {
  direction: "Direction",
  teacher: "Enseignant",
  accountant: "Comptable",
  supervisor: "Surveillance",
  cycle_manager: "Responsable de cycle",
  secretariat: "Secrétariat",
  parent: "Parent",
  student: "Élève",
};
const editable = [
  "teacher",
  "accountant",
  "supervisor",
  "cycle_manager",
  "secretariat",
];
const errors: Record<string, string> = {
  staff_only: "Ce portail est réservé au personnel.",
  invalid_credentials: "Identifiant ou mot de passe incorrect.",
  otp_required: "Saisissez le code de votre application de sécurité.",
  invalid_otp: "Code incorrect ou déjà utilisé.",
  mfa_enrollment_required:
    "Activez le second facteur sur le réseau de l’école.",
  username_unavailable: "Identifiant indisponible.",
  weak_password:
    "Choisissez un nouveau mot de passe de 10 caractères ou plus, dont 5 distincts.",
  invalid_current_password: "Mot de passe actuel incorrect.",
  student_access_disabled: "L’espace élève n’est pas ouvert.",
  too_many_attempts: "Trop de tentatives. Réessayez plus tard.",
  forbidden: "Accès refusé.",
  platform_account_not_supported: "Compte de plateforme non pris en charge.",
};
const brand = (
  <div className="brand">
    <img src="/Logo-blanc.svg" alt="NigerSCHOOL" />
  </div>
);
function Portal() {
  const [session, setSession] = useState<Session>(),
    [profile, setProfile] = useState<Profile>(),
    [page, setPage] = useState("home"),
    [accounts, list] = useState<Account[]>([]),
    [matrix, setMatrix] = useState<Matrix>({}),
    [wizard, configure] = useState<School>(),
    [busy, wait] = useState(false),
    [error, fail] = useState(""),
    [notice, notify] = useState(""),
    [query, search] = useState(""),
    [editing, edit] = useState<Account | "new">(),
    [secret, reveal] = useState(""),
    [visible, show] = useState(false),
    [drawer, open] = useState(false),
    [mfa, enroll] = useState(""),
    [codes, recovery] = useState<string[]>([]);
  const [guest, setGuest] = useState(localStorage.getItem("language") || "fr");
  const loginSchool = useLoginSchool();
  const lang = profile?.language || guest;
  const tr = translate(lang);
  useEffect(() => {
    document.documentElement.lang = lang;
    const active = profile ? {...profile, name:profile.school.name} : loginSchool;
    document.title = (active?.white_label ? active.name : "NigerSCHOOL") + " · " + tr("Portail");
    const icon = document.querySelector<HTMLLinkElement>('link[rel="icon"]');
    if (icon) icon.href = active?.white_label ? active.logo || "data:," : "/Symbole.svg";
  }, [lang, profile, loginSchool]);
  const t = (fr: string, en: string, ha: string) =>
    lang === "en" ? en : lang === "ha" ? ha : fr;
  const [online, setOnline] = useState(navigator.onLine);
  useEffect(() => {
    const update = () => setOnline(navigator.onLine);
    window.addEventListener("online", update);
    window.addEventListener("offline", update);
    return () => {
      window.removeEventListener("online", update);
      window.removeEventListener("offline", update);
    };
  }, []);
  useEffect(() => {
    if (drawer) document.querySelector<HTMLButtonElement>("#navigation button.selected")?.focus();
    else document.getElementById("workspace-title")?.focus();
  }, [page, drawer, profile?.id, wizard]);
  const connection = !online && (
    <div className="offline" role="status">
      <strong>{t("Hors connexion", "Offline", "Babu intanet")}</strong>
      {t("Les données peuvent être anciennes. Reconnectez-vous avant d’envoyer.",
         "Data may be outdated. Reconnect before submitting.",
         "Bayanan na iya tsufa. Sake haɗawa kafin aikawa.")}
    </div>
  );
  const can = (permission: string) => profile?.permissions.includes(permission);
  const admin = can("manage");
  const nav = [
    {
      id: "home",
      title: t("Tableau de bord", "Dashboard", "Allon bayanai"),
      icon: LayoutDashboard,
    },
    {
      id: "school",
      title: t("Scolarité", "Enrolments", "Rajista"),
      icon: GraduationCap,
    },
    {
      id: "teaching",
      title: t(
        "Cours et présences",
        "Classes and attendance",
        "Darussa da halarta",
      ),
      icon: GraduationCap,
    },
    {
      id: "discipline", title: t("Incidents", "Incidents", "Laifukan ɗalibai"), icon: FileText,
    },
    {
      id: "statistics", title: t("Statistiques", "Statistics", "Ƙididdiga"), icon: LayoutDashboard,
    },
    {
      id: "papers",
      title: t("Demandes de documents", "Document requests", "Buƙatun takardu"),
      icon: FileText,
    },
    {
      id: "communications",
      title: t(
        "Devoirs et échanges",
        "Homework and communication",
        "Aikin gida da saƙonni",
      ),
      icon: Mail,
    },
    {
      id: "finance",
      title: t("Caisse et factures", "Billing", "Kuɗi da takardun biyan kuɗi"),
      icon: Wallet,
    },
    {
      id: "results",
      title: t("Notes et bulletins", "Grades and reports", "Maki da sakamako"),
      icon: BookOpen,
    },
    {
      id: "directory",
      title: t("Utilisateurs", "Users", "Masu amfani"),
      icon: Users,
    },
    {
      id: "roles",
      title: t(
        "Rôles et permissions",
        "Roles and permissions",
        "Mukamai da izini",
      ),
      icon: ShieldCheck,
    },
    {
      id: "configuration",
      title: t("Configuration", "Settings", "Saituna"),
      icon: Settings,
    },
    {
      id: "security",
      title: t("Mon compte", "My account", "Asusuna"),
      icon: UserRound,
    },
  ].filter((x) => ["home", "security"].includes(x.id) || can(x.id));
  async function request(
    path: string,
    method = "GET",
    body?: unknown,
    token = session?.access_token,
  ) {
    const r = await fetch("/api/v1/" + path, {
      method,
      headers: {
        "Content-Type": "application/json",
        ...(token ? { Authorization: "Bearer " + token } : {}),
      },
      body: JSON.stringify(body),
    });
    if (r.status === 204) return;
    if (r.ok && !r.headers.get("content-type")?.includes("json"))
      return r.blob();
    const data = await r.json();
    if (!r.ok) {
      const extra: Record<string, string> = {
        invalid_due: t(
          "Choisissez une échéance entre aujourd’hui et la fin de l’année scolaire.",
          "Choose a deadline from today to the end of the school year.",
          "Zaɓi ranar ƙarshe a wannan shekarar karatu.",
        ),
        empty_class: t(
          "Aucun élève inscrit.",
          "No enrolled students.",
          "Babu ɗalibai.",
        ),
        fee_in_use: t(
          "Cette échéance a déjà été facturée.",
          "Already invoiced.",
          "An riga an yi caji.",
        ),
        count_invalid: t(
          "Vérifiez la date et justifiez tout écart.",
          "Check date and explain any discrepancy.",
          "Duba rana da dalilin bambanci.",
        ),
        overpayment: t(
          "Ce montant dépasse le solde.",
          "Amount exceeds balance.",
          "Adadin ya wuce ragowar kuɗi.",
        ),
        duplicate: t(
          "Opération déjà enregistrée.",
          "Already recorded.",
          "An riga an adana.",
        ),
        validation_required: t(
          "Toutes les fiches en attente doivent être validées avant publication.",
          "Validate all pending sheets first.",
          "Tabbatar da sakamako tukuna.",
        ),
        annual_incomplete: t(
          "Bilan incomplet ou modifié. Rechargez le classement.",
          "Incomplete or changed report. Refresh rankings.",
          "Sake buɗe sakamakon.",
        ),
        coefficient_used: t(
          "Cette matière a déjà des évaluations. Son coefficient est protégé.",
          "Subject weight is locked after the first assessment.",
          "An riga an yi jarrabawa.",
        ),
        result_state: t(
          "Cette étape est déjà terminée ou indisponible.",
          "Invalid workflow step.",
          "Ba a yarda da wannan mataki ba.",
        ),
        score_range: t(
          "Une note dépasse le barème.",
          "Score exceeds maximum.",
          "Maki sun wuce iyaka.",
        ),
        invalid_result: t(
          "Vérifiez la période, les résultats et le motif.",
          "Check period, results and reason.",
          "Duba lokaci, maki da dalili.",
        ),
        period_locked: t(
          "Période verrouillée.",
          "Period locked.",
          "An kulle lokaci.",
        ),
        unsupported_method: t(
          "Méthode de calcul non prise en charge.",
          "Unsupported grading method.",
          "Ba a tallafa wa wannan lissafi ba.",
        ),
        teacher_scheduled: t(
          "Retirez d’abord les séances de cet enseignant, y compris celles de la rentrée.",
          "Remove current and planned sessions first.",
          "Cire jadawalin malami tukuna.",
        ),
        own_status: t(
          "Vous ne pouvez pas suspendre votre propre compte.",
          "You cannot suspend yourself.",
          "Ba za ku iya dakatar da kanku ba.",
        ),
        overlap: t(
          "Conflit de classe, de salle ou d’enseignant.",
          "Class, room or teacher conflict.",
          "Lokaci ya yi karo.",
        ),
        record_conflict: t(
          "Doublon ou dossier déjà utilisé.",
          "Duplicate or record already in use.",
          "An riga an yi amfani da bayanin.",
        ),
        invalid_day: t(
          "Choisissez une date passée ou actuelle de l’année scolaire.",
          "Choose a school date up to today.",
          "Zaɓi ranar makaranta har zuwa yau.",
        ),
        invalid_mark: t(
          "Vérifiez le motif et les minutes de retard.",
          "Check the reason and minutes late.",
          "Duba dalili da mintuna.",
        ),
        invalid_link: t(
          "Code invalide ou expiré, ou dossier incompatible.",
          "Invalid or expired code, or mismatched record.",
          "Lamba ko bayanai ba daidai ba.",
        ),
        duplicate_import: t(
          "Fichier déjà importé.",
          "File already imported.",
          "An riga an shigar da fayil.",
        ),
        invalid_file: t(
          "Vérifiez le format et les données du fichier.",
          "Check file format and contents.",
          "Duba tsarin fayil da bayanai.",
        ),
        year_not_ready: t(
          "Vérifiez les inscriptions en attente et celles de la rentrée.",
          "Check pending and next-year enrolments.",
          "Duba rajista.",
        ),
        invalid_transfer: t(
          "Destination incorrecte.",
          "Invalid destination.",
          "Wurin ba daidai ba ne.",
        ),
        already_linked: t(
          "Compte déjà associé.",
          "Account already linked.",
          "An riga an haɗa asusu.",
        ),
      };
      if (Object.hasOwn(extra, data.detail)) throw Error(extra[data.detail]);
    }
    if (!r.ok) {
      if (
        r.status === 401 &&
        token &&
        data.detail !== "invalid_current_password"
      ) {
        reset();
        throw Error("Session expirée. Reconnectez-vous.");
      }
      throw Error(
        (typeof data.detail === "string" &&
        [
          "class_full",
          "later_year_required",
          "registration_conflict",
          "duplicate_parent",
          "invalid_year",
          "year_exists",
          "not_found",
        ].includes(data.detail)
          ? data.detail
          : "") ||
          (Array.isArray(data.detail) &&
          data.detail[0]?.msg?.includes("invalid_family")
            ? "invalid_family"
            : "") ||
          errors[data.detail] ||
          (r.status === 422
            ? "Vérifiez les champs saisis."
            : "Opération impossible. Vérifiez vos droits."),
      );
    }
    return data;
  }
  function clear() {
    fail("");
    notify("");
    edit(undefined);
    reveal("");
    enroll("");
    recovery([]);
    search("");
    open(false);
  }
  function reset() {
    clear();
    setSession(undefined);
    setProfile(undefined);
    configure(undefined);
    list([]);
    setMatrix({});
    setPage("home");
    show(false);
  }
  async function task(fn: () => Promise<void>) {
    if (busy) return;
    wait(true);
    fail("");
    notify("");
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
  async function enter(tokens: Session) {
    if (tokens.must_change_password || tokens.roles.includes("parent")) {
      show(false);
      setSession(tokens);
      return;
    }
    const info = await request("portal", "GET", undefined, tokens.access_token);
    setProfile(info);
    setSession(tokens);
    setPage("home");
    clear();
  }
  function change(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const data = Object.fromEntries(new FormData(e.currentTarget));
    void task(async () =>
      enter(await request("auth/change-password", "POST", data)),
    );
  }
  const pwd = (
    <>
      <label>
        {tr("Mot de passe actuel")}
        <input
          name="current_password"
          autoComplete="current-password"
          type="password"
          required
        />
      </label>
      <label>
        {tr("Nouveau mot de passe")}
        <input
          name="new_password"
          autoComplete="new-password"
          type="password"
          minLength={10}
          required
        />
      </label>
      <p>{tr("10 caractères minimum, dont 5 distincts.")}</p>
      <button disabled={busy}>{tr("Changer le mot de passe")}</button>
    </>
  );
  const alert = error ? (
    <p role="alert">{tr(error)}</p>
  ) : notice ? (
    <p role="status">{tr(notice)}</p>
  ) : null;
  if (
    session &&
    !session.must_change_password &&
    session.roles.includes("parent")
  )
    return (
      <>
      {connection}
      <FamilyView
        request={request}
        t={t}
        logout={() => {
          void request("auth/logout", "POST", {
            refresh_token: session.refresh_token,
          }).catch(() => {});
          reset();
        }}
      />
      </>
    );
  if (!profile || !session)
    return (
      <main className={loginSchool ? "signin branded" : "signin"} style={loginSchool && theme(loginSchool)}>
        {connection}
        <div className="campus">
          {loginSchool ? <Masthead data={loginSchool} name={loginSchool.name}/> : brand}
          <div>
            <small>{tr("ESPACE DU PERSONNEL")}</small>
            <h1>
              {tr("Votre école,")}
              <br />
              {tr("au quotidien")}
              <span>.</span>
            </h1>
          </div>
        </div>
        <form
          onSubmit={
            session
              ? change
              : (e) => {
                  e.preventDefault();
                  const d = Object.fromEntries(new FormData(e.currentTarget));
                  void task(async () =>
                    enter(await request("auth/login", "POST", d)),
                  );
                }
          }
        >
          {!session && (
            <select
              className="guest"
              value={guest}
              aria-label={tr("Langue")}
              onChange={(e) => {
                setGuest(e.target.value);
                localStorage.setItem("language", e.target.value);
              }}
            >
              <option value="fr">Français</option>
              <option value="en">English</option>
              <option value="ha">Hausa</option>
            </select>
          )}
          {session ? (
            <>
              <h1>{tr("Première connexion")}</h1>
              {pwd}
              <button type="button" className="plain" onClick={reset}>
                {tr("Annuler")}
              </button>
            </>
          ) : (
            <>
              <small>{loginSchool?.white_label ? loginSchool.name : "NIGERSCHOOL"}</small>
              <h1>{tr("Connexion")}</h1>
              <p>{tr("Accédez à votre espace de travail.")}</p>
              <a href="/teacher/index.html" style={{display:"block",color:"#10514d",marginBottom:20}}>{t("Espace enseignants · hors connexion","Teachers · offline workspace","Malamai · aiki ba tare da intanet ba")}</a>
              <label>
                {tr("Identifiant")}
                <input autoComplete="username" name="username" required />
              </label>
              <label>
                {tr("Mot de passe")}
                <div className="password">
                  <input
                    autoComplete="current-password"
                    name="password"
                    type={visible ? "text" : "password"}
                    required
                  />
                  <button
                    type="button"
                    aria-label={tr("Afficher ou masquer le mot de passe")}
                    onClick={() => show(!visible)}
                  >
                    {visible ? <EyeOff /> : <Eye />}
                  </button>
                </div>
              </label>
              <details open={error.toLowerCase().includes("code") || undefined}>
                <summary>{tr("Code de sécurité à distance")}</summary>
                <input
                  aria-label={tr("Code de sécurité")}
                  name="otp"
                  autoComplete="one-time-code"
                />
              </details>
              <button disabled={busy}>
                {tr("Se connecter")} <ArrowRight />
              </button>
            </>
          )}
          {alert}
        </form>
      </main>
    );
  function navigate(id: string) {
    void task(async () => {
      clear();
      const info = await request("portal");
      setProfile(info);
      if (!info.permissions.includes("directory")) list([]);
      if (!info.permissions.includes("roles")) setMatrix({});
      if (
        !["home", "security"].includes(id) &&
        !info.permissions.includes(id)
      ) {
        setPage("home");
        throw Error(errors.forbidden);
      }
      if (id === "configuration") {
        configure(await request("configuration"));
        return;
      }
      if (id === "directory") list(await request("portal/users"));
      if (id === "roles") setMatrix(await request("portal/roles"));
      setPage(id);
    });
  }
  if (wizard)
    return (
      <>
      {connection}
      <Wizard
        lang={lang}
        loginKey={profile.school.login_key}
        initial={wizard}
        token={session.access_token}
        back={() => {
          configure(undefined);
          navigate("home");
        }}
      />
      </>
    );
  const title = nav.find((x) => x.id === page)?.title;
  const total = profile.cycles?.reduce((n, c) => n + c.students, 0) || 0;
  const palette = [profile.color, profile.accent, "#5574ad", "#a45177", "#71ab92"];
  let angle = 0;
  const segments = profile.cycles?.map(({ students }, i) => {
    const start = angle;
    angle += total ? students * 360 / total : 0;
    return palette[i % palette.length] + " " + start + "deg " + angle + "deg";
  });
  const stats = [
    {
      title: t("Élèves inscrits", "Enrolled students", "Ɗalibai"),
      count: total,
      icon: GraduationCap,
    },
    {
      title: t("Classes", "Classes", "Azuzuwa"),
      count: profile.cycles?.reduce((n, c) => n + c.classes, 0),
      icon: Building,
    },
    {
      title: t("Enseignants", "Teachers", "Malamai"),
      count: profile.teachers,
      icon: Presentation,
    },
  ];
  const filtered = accounts.filter((a) =>
    (a.username + " " + a.roles.map((r) => tr(roles[r])).join(" "))
      .toLowerCase()
      .includes(query.trim().toLowerCase()),
  );
  const temp = secret && (
    <section role="status">
      {tr("Mot de passe provisoire à transmettre en privé")}{" "}
      <code>{secret}</code>
      <button className="plain" onClick={() => reveal("")}>
        {tr("Masquer")}
      </button>
    </section>
  );
  return (
    <div style={theme(profile)} className={"portal " + (drawer ? "opened" : "")}>
      <a className="skip" href="#workspace-title">{t("Aller au contenu","Skip to content","Je zuwa bayani")}</a>
      <nav id="navigation" aria-label={t("Navigation principale","Main navigation","Babban menu")}
        onKeyDown={e => {
          if (drawer && e.key === "Escape") {
            open(false);
            requestAnimationFrame(() => document.querySelector<HTMLButtonElement>("button.mobile")?.focus());
          }
        }}>
        {profile.white_label ? <Masthead data={profile} name={profile.school.name}/> : brand}
        <small>{t("NAVIGATION", "NAVIGATION", "JERIN AIKI")}</small>
        {nav.map(({ id, title, icon: Icon }) => (
          <button
            disabled={busy}
            key={id}
            aria-current={page === id ? "page" : undefined}
            className={page === id ? "selected" : ""}
            onClick={() => navigate(id)}
          >
            <Icon />
            {title}
          </button>
        ))}
        <button
          className="exit"
          disabled={busy}
          onClick={() => {
            void request("auth/logout", "POST", {
              refresh_token: session.refresh_token,
            }).catch(() => {});
            reset();
          }}
        >
          <LogOut />
          {t("Déconnexion", "Sign out", "Fita")}
        </button>
      </nav>
      <main>
        <header>
          <button
            className="mobile"
            aria-expanded={drawer} aria-controls="navigation"
            aria-label={tr("Menu")}
            onClick={() => open(!drawer)}
          >
            {drawer ? <X /> : <Menu />}
          </button>
          {profile.logo ? (
            <img width={36} src={profile.logo} alt="" />
          ) : (
            <Building />
          )}
          <strong>{profile.school.name}
            {profile.motto && <span className="motto">{profile.motto}</span>}
          </strong>
          <select
            aria-label={tr("Langue")}
            disabled={busy}
            value={lang}
            onChange={(e) => {
              const l = e.target.value;
              void task(async () => {
                await request("portal/language/" + l, "PUT");
                setProfile({ ...profile, language: l });
                setGuest(l);
                localStorage.setItem("language", l);
              });
            }}
          >
            <option value="fr">FR</option>
            <option value="en">EN</option>
            <option value="ha">HA</option>
          </select>
          <button
            className="avatar"
            onClick={() => navigate("security")}
            aria-label={tr("Profil")}
          >
            {profile.username.slice(0, 2).toUpperCase()}
          </button>
        </header>
        {connection}
        <div className="content" key={page}>
          <div className="line">
            <div>
              <small>
                {profile.school.code} · {profile.school.city}
              </small>
              <h1 id="workspace-title" tabIndex={-1}>{title}</h1>
            </div>
            <span className="year">
              <CalendarDays />
              {profile.school.year || tr("Année à définir")}
            </span>
          </div>
          {alert}
          {page === "home" && (
            <>
              {profile.roles.includes("teacher") && <section>
                <a href="/teacher/index.html">{t("Espace enseignants · hors connexion","Teachers · offline workspace","Malamai · aiki ba tare da intanet ba")}</a>
              </section>}
              {profile.cycles && (
                <div className="stats">
                  {stats.map(({ title, count, icon: Icon }) => (
                    <section key={title}>
                      <div>
                        <span>{title}</span>
                        <b>{count}</b>
                      </div>
                      <Icon />
                    </section>
                  ))}
                </div>
              )}
              <div className="columns">
                {profile.cycles ? (
                  <section>
                    <h2>
                      {t(
                        "Effectifs par cycle",
                        "Students by cycle",
                        "Ɗalibai bisa mataki",
                      )}
                    </h2>
                    <div className="distribution">
                      {total > 0 && (
                        <div className="ring" aria-hidden="true"
                          style={{background: "conic-gradient(" + segments?.join(",") + ")"}}>
                          <b>{total}</b>
                        </div>
                      )}
                      <div>
                        {profile.cycles.map((c, i) => (
                          <div className="bar" key={i}>
                            <div className="line">
                              <strong>{tr(c.name)}</strong>
                              <strong>{c.students}</strong>
                            </div>
                            <div>
                              <i
                                style={{
                                  background: palette[i % palette.length],
                                  width:
                                    (total ? (c.students * 100) / total : 0) + "%",
                                }}
                              />
                            </div>
                          </div>
                        ))}
                      </div>
                    </div>
                    {!total && <p>{tr("Aucune inscription active.")}</p>}
                  </section>
                ) : (
                  <section>
                    <UserRound />
                    <h2>{profile.username}</h2>
                    <p>{profile.roles.map((r) => tr(roles[r])).join(", ")}</p>
                    <p>{profile.school.name}</p>
                  </section>
                )}
                <section>
                  <h2>{t("Accès rapides", "Shortcuts", "Hanyoyin sauri")}</h2>
                  {nav.slice(1).map(({ id, title, icon: Icon }) => (
                    <button key={id} onClick={() => navigate(id)}>
                      <Icon />
                      {title}
                      <ChevronRight />
                    </button>
                  ))}
                </section>
              </div>
            </>
          )}
          {(page === "discipline" || page === "statistics") && <Oversight key={page} page={page} request={request} t={t} />}
          {page === "papers" && <Papers request={request} t={t} />}
          {page === "communications" && (
            <Communications request={request} t={t} />
          )}
          {page === "finance" && (
            <Finance
              request={request}
              t={t}
              roles={profile.roles}
              school={profile.school}
            />
          )}
          {page === "results" && (
            <Results request={request} t={t} roles={profile.roles} />
          )}
          {page === "teaching" && (
            <Teaching request={request} t={t} roles={profile.roles} />
          )}
          {page === "school" && (
            <SchoolDesk
              onAdvance={(year) =>
                setProfile({ ...profile, school: { ...profile.school, year } })
              }
              roles={profile.roles}
              request={request}
              lang={lang}
            />
          )}
          {page === "directory" && (
            <>
              <div className="line">
                <input
                  aria-label={tr("Rechercher")}
                  placeholder={t(
                    "Rechercher un compte ou un rôle",
                    "Search by account or role",
                    "Nemo asusu ko mukami",
                  )}
                  value={query}
                  onChange={(e) => search(e.target.value)}
                />
                {admin && (
                  <button
                    onClick={() => {
                      edit("new");
                      reveal("");
                    }}
                  >
                    <Plus /> {tr("Nouvel utilisateur")}
                  </button>
                )}
              </div>
              {temp}
              {editing && (
                <form
                  key={editing === "new" ? "new" : editing.id}
                  onSubmit={(e) => {
                    e.preventDefault();
                    const d = new FormData(e.currentTarget);
                    void task(async () => {
                      if (editing === "new") {
                        const r = await request("portal/users", "POST", {
                          username: d.get("username"),
                          role: d.get("role"),
                        });
                        reveal(r.temporary_password);
                      } else
                        await request("portal/users/" + editing.id, "PUT", {
                          active: d.has("active"),
                          role: d.get("role"),
                        });
                      edit(undefined);
                      search("");
                      list(await request("portal/users"));
                      notify("Compte enregistré.");
                    });
                  }}
                >
                  <h2>
                    {editing === "new"
                      ? tr("Nouveau compte")
                      : editing.username}
                  </h2>
                  {editing === "new" && (
                    <label>
                      {tr("Identifiant")}
                      <input
                        name="username"
                        required
                        pattern="[a-z0-9][a-z0-9_.\-]{2,79}"
                        placeholder="prenom.nom"
                      />
                    </label>
                  )}
                  <label>
                    {tr("Rôle")}
                    <select
                      name="role"
                      defaultValue={
                        editing === "new" ? "teacher" : editing.roles[0]
                      }
                    >
                      {editable.map((r) => (
                        <option key={r} value={r}>
                          {tr(roles[r])}
                        </option>
                      ))}
                    </select>
                  </label>
                  {editing !== "new" && (
                    <label className="option">
                      {tr("Compte actif")}
                      <input
                        type="checkbox"
                        name="active"
                        defaultChecked={editing.is_active}
                      />
                    </label>
                  )}
                  <footer>
                    <button
                      className="plain"
                      type="button"
                      onClick={() => edit(undefined)}
                    >
                      {tr("Annuler")}
                    </button>
                    {editing !== "new" && (
                      <button
                        type="button"
                        className="plain"
                        disabled={busy}
                        onClick={() => {
                          if (
                            confirm(
                              tr("Réinitialiser le mot de passe de") +
                                " " +
                                editing.username +
                                " ?",
                            )
                          )
                            void task(async () => {
                              const r = await request(
                                "users/" + editing.id + "/reset-password",
                                "POST",
                              );
                              edit(undefined);
                              reveal(r.temporary_password);
                            });
                        }}
                      >
                        <KeyRound />
                        {tr("Réinitialiser")}
                      </button>
                    )}
                    <button disabled={busy}>{tr("Enregistrer")}</button>
                  </footer>
                </form>
              )}
              <section>
                <h2>
                  {title} · {filtered.length}
                </h2>
                {filtered.map((u) => (
                  <div className="person" key={u.id}>
                    <strong>{u.username}</strong>
                    <span>{u.roles.map((r) => tr(roles[r])).join(", ")}</span>
                    <span className={u.is_active ? "active" : ""}>
                      {u.is_active ? tr("Actif") : tr("Inactif")}
                    </span>
                    {admin &&
                      u.roles.length === 1 &&
                      editable.includes(u.roles[0]) && (
                        <button
                          className="plain"
                          onClick={() => {
                            edit(u);
                            reveal("");
                            window.scrollTo(0, 0);
                          }}
                        >
                          {tr("Modifier")}
                        </button>
                      )}
                  </div>
                ))}
                {!filtered.length && <p>{tr("Aucun résultat.")}</p>}
              </section>
            </>
          )}
          {page === "roles" && (
            <section>
              <h2>{tr("Permissions par rôle")}</h2>
              <p>
                {tr(
                  "Les changements concernent tous les comptes du rôle dans cette école. La gestion des accès reste réservée aux directions habilitées.",
                )}
              </p>
              {Object.entries(matrix).map(([r, grants]) => (
                <div className="grants" key={r}>
                  <strong>{tr(roles[r])}</strong>
                  {["statistics", "directory"].map((k) => (
                    <label key={k}>
                      <input
                        type="checkbox"
                        disabled={!admin || busy}
                        checked={grants.includes(k)}
                        onChange={(e) => {
                          const permissions = e.target.checked
                            ? [...grants, k]
                            : grants.filter((x) => x !== k);
                          void task(async () => {
                            setMatrix(
                              await request("portal/roles/" + r, "PUT", {
                                permissions,
                              }),
                            );
                            notify("Permissions enregistrées.");
                          });
                        }}
                      />
                      {k === "statistics" ? tr("Effectifs") : tr("Annuaire")}
                    </label>
                  ))}
                </div>
              ))}
            </section>
          )}
          {page === "security" && (
            <>
              <section>
                <h2>{profile.username}</h2>
                {profile.roles.map((r) => tr(roles[r])).join(", ")}
              </section>
              <form onSubmit={change}>
                <h2>{tr("Mot de passe")}</h2>
                {pwd}
              </form>
              <section>
                <h2>{tr("Accès à distance")}</h2>
                <p>
                  {tr(
                    "Sur le réseau local, associez une application de sécurité pour vos connexions à distance.",
                  )}
                </p>
                {codes.length ? (
                  <>
                    <p>{tr("Conservez ces codes de secours en lieu sûr.")}</p>
                    <code>{codes.join(" · ")}</code>
                  </>
                ) : mfa ? (
                  <form
                    onSubmit={(e) => {
                      e.preventDefault();
                      const code = new FormData(e.currentTarget).get("code");
                      void task(async () => {
                        const r = await request("auth/mfa/enable", "POST", {
                          code,
                        });
                        enroll("");
                        recovery(r.recovery_codes);
                      });
                    }}
                  >
                    {tr("Clé à saisir dans votre application")}{" "}
                    <code>{mfa}</code>
                    <label>
                      {tr("Code à six chiffres")}
                      <input required name="code" />
                    </label>
                    <button disabled={busy}>{tr("Activer")}</button>
                  </form>
                ) : (
                  <button
                    disabled={busy}
                    onClick={() =>
                      void task(async () =>
                        enroll(
                          (await request("auth/mfa/setup", "POST")).secret,
                        ),
                      )
                    }
                  >
                    <LockKeyhole /> {tr("Configurer")}
                  </button>
                )}
              </section>
            </>
          )}
        </div>
      </main>
    </div>
  );
}
const specimen = location.hash.match(/^#specimen=([a-zA-Z0-9_-]{43})$/);
createRoot(document.getElementById("root")!).render(specimen ? <MobileReport token={specimen[1]}/> : <Portal />);
