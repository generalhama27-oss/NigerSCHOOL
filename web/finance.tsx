import { Doc, Billing } from "./billing";
import { useState, useEffect, type FormEvent } from "react";
type Student = {
  id: string;
  first_name: string;
  last_name: string;
  matricule: string;
  year: string;
  status: string;
  class_name: string;
};
type Bill = Pick<
  Student,
  "id" | "first_name" | "last_name" | "matricule" | "year"
> & {
  invoice_number: string;
  issued_at: string;
  due_date: string | null;
  label: string;
  total_amount: number;
  balance: number;
  receipts: {
    id: string;
    number: string;
    date: string;
    amount: number;
    status: string;
    reason: string;
  }[];
};
type Props = {
  request: (path: string, method?: string, body?: unknown) => Promise<any>;
  t: (fr: string, en: string, ha: string) => string;
  roles: string[];
  school: { name: string; year: string };
};
const money = (v: number) => v.toLocaleString("fr-FR") + " XOF";
const identity = (s: Student | Bill) =>
  [s.matricule, s.last_name, s.first_name].join(" · ");
export function Finance({ request, t, roles, school }: Props) {
  const [students, setStudents] = useState<Student[]>([]);
  const [rows, setRows] = useState<Bill[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [search, setSearch] = useState("");
  async function load() {
    const [ledger, list]: [Bill[], Student[]] = await Promise.all([
      request("finance"),
      request("students"),
    ]);
    setRows(ledger);
    setStudents(
      list.filter((s) => s.status === "active" && s.year === school.year),
    );
  }
  useEffect(() => {
    load().catch((e) => setError(e.message));
  }, []);
  async function submit(e: FormEvent<HTMLFormElement>, path: string) {
    e.preventDefault();
    if (busy) return;
    const form = e.currentTarget;
    const fields = new FormData(form);
    const data = Object.fromEntries(fields);
    if (
      !window.confirm(
        t(
          "Confirmer cette opération ?",
          "Confirm transaction?",
          "A tabbatar da wannan aiki?",
        ),
      )
    )
      return;
    setBusy(true);
    setError("");
    try {
      const body = fields.has("amount")
        ? {
            ...data,
            amount: Number(data.amount),
            token: (form.dataset.token ??= crypto.randomUUID()),
          }
        : data;
      await request("finance/" + path, "POST", body);
      form.reset();
      delete form.dataset.token;
      await load();
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  }
  const amount = t("Montant en XOF", "Amount in XOF", "Adadi a XOF");
  return (
    <div className="cash">
      <style>{`.cash section{margin-bottom:16px;overflow-wrap:anywhere}.cash form{display:flex;gap:12px;flex-wrap:wrap;align-items:end}.cash label{flex:1;min-width:min(200px,100%)}.cash input,.cash select{width:100%}.cash article{border-top:1px solid #ccd;padding:12px 0}.cash [role=alert]{position:sticky;top:0;background:#fff1eb;padding:12px;color:#902000;z-index:3}@media print{body *{visibility:hidden}.cash article.printable,.cash article.printable *{visibility:visible}.cash article.printable{position:absolute;inset:0;background:white}.cash article.printable form,.cash article.printable button{display:none}}`}</style>
      {error && <p role="alert">{error}</p>}
      <Billing
        request={request}
        t={t}
        director={roles.includes("direction")}
        refresh={load}
        version={rows}
      />
      <section>
        <h2>
          {t("Nouvelle facture", "New invoice", "Sabuwar takardar kuɗi")} ·{" "}
          {school.year}
        </h2>
        <form onSubmit={(e) => submit(e, "invoices")}>
          <label>
            {t("Élève", "Student", "Ɗalibi")}
            <select required name="student" defaultValue="">
              <option value="">—</option>
              {students.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.class_name} · {identity(s)}
                </option>
              ))}
            </select>
          </label>
          <label>
            {t("Libellé des frais", "Fee description", "Nau'in kuɗi")}
            <input name="label" required minLength={2} maxLength={100} />
          </label>
          <label>
            {amount}
            <input
              name="amount"
              type="number"
              required
              min={1}
              max={9999999999}
            />
          </label>
          <button disabled={busy}>{t("Émettre", "Issue", "Fitar")}</button>
        </form>
      </section>
      <section>
        <h2>
          {t(
            "Solde à recouvrer · toutes années",
            "Outstanding · all years",
            "Bashin duk shekaru",
          )}{" "}
          · {money(rows.reduce((a, b) => a + b.balance, 0))}
        </h2>
        <input
          type="search"
          placeholder={t(
            "Nom, matricule, facture ou reçu",
            "Name, student ID, invoice or receipt",
            "Suna, lamba ko rasit",
          )}
          value={search}
          onChange={(e) => setSearch(e.target.value)}
        />
      </section>
      {rows
        .filter((b) =>
          [identity(b), b.invoice_number, ...b.receipts.map((r) => r.number)]
            .join(" ")
            .toLowerCase()
            .includes(search.trim().toLowerCase()),
        )
        .map((b) => (
          <section key={b.id}>
            <h3>
              {identity(b)} · {b.year}
            </h3>
            <small>
              {b.invoice_number} · {b.issued_at}
            </small>
            <p>
              {b.label} · {money(b.total_amount)} —{" "}
              <strong>
                {t("Reste", "Balance", "Ragowa")} {money(b.balance)}
              </strong>
            </p>
            {b.due_date && (
              <p>
                {t("Échéance", "Due date", "Ranar biya")} · {b.due_date}
              </p>
            )}
            <Doc request={request} t={t} id={b.id} />
            {b.balance > 0 && (
              <form onSubmit={(e) => submit(e, "invoices/" + b.id + "/cash")}>
                <label>
                  {amount}
                  <input
                    type="number"
                    min={1}
                    max={b.balance}
                    required
                    name="amount"
                  />
                </label>
                <button disabled={busy}>
                  {t("Encaisser en espèces", "Collect cash", "Karɓi kuɗi")}
                </button>
              </form>
            )}
            {b.receipts.map((r) => (
              <article key={r.id}>
                <strong>
                  {school.name} · {t("Reçu", "Receipt", "Rasit")} {r.number}
                </strong>
                <p>
                  {identity(b)} · {b.label} · {b.invoice_number}
                </p>
                <p>
                  {new Date(r.date).toLocaleString()} · {money(r.amount)}
                </p>
                {r.status === "reversed" ? (
                  <strong>
                    {t("Contre-passé", "Reversed", "An soke")} · {r.reason}
                  </strong>
                ) : (
                  r.status === "confirmed" && (
                    <>
                      <button
                        onClick={(e) => {
                          const el = e.currentTarget.closest("article")!;
                          el.classList.add("printable");
                          window.print();
                          el.classList.remove("printable");
                        }}
                      >
                        {t("Imprimer le reçu", "Print receipt", "Buga rasit")}
                      </button>
                      <Doc request={request} t={t} id={b.id} receipt={r.id} />
                      {roles.includes("direction") && (
                        <form
                          onSubmit={(e) =>
                            submit(e, "receipts/" + r.id + "/reverse")
                          }
                        >
                          <label>
                            {t("Motif", "Reason", "Dalili")}
                            <input
                              name="reason"
                              minLength={4}
                              maxLength={300}
                              required
                            />
                          </label>
                          <button disabled={busy}>
                            {t(
                              "Contre-passer",
                              "Reverse payment",
                              "Soke biyan kuɗi",
                            )}
                          </button>
                        </form>
                      )}
                    </>
                  )
                )}
              </article>
            ))}
          </section>
        ))}
    </div>
  );
}
