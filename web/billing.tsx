import { useState, useEffect, type FormEvent } from "react";
type Tools = {
  request: (url: string, method?: string, data?: unknown) => Promise<any>;
  t: (fr: string, en: string, ha: string) => string;
};
type Group = {
  id: string;
  name: string;
  level: string;
  level_id: string;
  start_date: string;
  end_date: string;
};
type Rate = {
  id: string;
  name: string;
  amount: number;
  due_date: string;
  level_id: string;
};
type Count = {
  gross: number;
  reversed: number;
  expected: number;
  history: {
    username: string;
    created_at: string;
    data: { counted: number; expected: number; gap: number; note: string };
  }[];
};
const money = (n: number) => n.toLocaleString("fr-FR") + " XOF";
const today = () =>
  new Intl.DateTimeFormat("sv-SE", { timeZone: "Africa/Niamey" }).format(
    new Date(),
  );

export function Doc({
  request,
  t,
  id,
  receipt,
  parent = false,
}: Tools & { id: string; receipt?: string; parent?: boolean }) {
  const [failed, set] = useState(false);
  return (
    <>
      <button
        type="button"
        onClick={async () => {
          try {
            const blob = await request(
              (parent ? "family/billing/" : "finance/documents/") +
                id +
                ".pdf" +
                (receipt ? "?receipt=" + receipt : ""),
            );
            const a = document.createElement("a");
            a.href = URL.createObjectURL(blob);
            a.download =
              (receipt ? "recu-" + receipt : "facture-" + id) + ".pdf";
            a.click();
            setTimeout(() => URL.revokeObjectURL(a.href), 30000);
            set(false);
          } catch {
            set(true);
          }
        }}
      >
        {receipt
          ? t("Reçu PDF", "Receipt PDF", "Rasit PDF")
          : t("Facture PDF", "Invoice PDF", "Takardar kuɗi PDF")}
      </button>
      {failed && (
        <span role="alert">
          {t("Document indisponible", "Document unavailable", "Babu takarda")}
        </span>
      )}
    </>
  );
}

export type FamilyBill = {
  id: string;
  school_id: string;
  child_id: string;
  label: string;
  year: string;
  due_date: string | null;
  balance: number;
  total_amount: number;
  receipts: { id: string; amount: number }[];
};
export function Balance({ rows, request, t }: Tools & { rows: FamilyBill[] }) {
  if (!rows.length) return null;
  return (
    <details>
      <summary>
        {t("Reste à payer", "Outstanding", "Ragowar kuɗi")} ·{" "}
        {money(rows.reduce((s, b) => s + b.balance, 0))}
      </summary>
      {rows.map((b) => (
        <div key={b.id}>
          <p>
            {b.year} · {b.label} · {b.due_date} — {money(b.balance)} /{" "}
            {money(b.total_amount)}
          </p>
          <Doc request={request} t={t} id={b.id} parent />
          {b.receipts.map((r) => (
            <div key={r.id}>
              {money(r.amount)}{" "}
              <Doc request={request} t={t} id={b.id} receipt={r.id} parent />
            </div>
          ))}
        </div>
      ))}
    </details>
  );
}

export function Billing({
  request,
  t,
  director,
  refresh,
  version,
}: Tools & {
  director: boolean;
  refresh: () => Promise<void>;
  version: unknown;
}) {
  const [rates, setRates] = useState<{ groups: Group[]; fees: Rate[] }>({
    groups: [],
    fees: [],
  });
  const [selected, pick] = useState("");
  const [day, date] = useState(today);
  const [book, setBook] = useState<Count>();
  const [busy, setBusy] = useState(false);
  const [msg, say] = useState("");
  const group = rates.groups.find((g) => g.id === selected) ?? rates.groups[0];
  const fees = rates.fees.filter((f) => f.level_id === group?.level_id);
  async function load() {
    setRates(await request("finance/rates"));
  }
  useEffect(() => {
    load().catch((e) => say(e.message));
  }, []);
  useEffect(() => {
    let alive = true;
    setBook(undefined);
    if (day.length === 10)
      request("finance/cashbook/" + day)
        .then((b) => {
          if (alive) setBook(b);
        })
        .catch((e) => say(e.message));
    return () => {
      alive = false;
    };
  }, [day, version]);
  async function submit(
    e: FormEvent<HTMLFormElement>,
    path: string,
    body: object,
  ) {
    e.preventDefault();
    if (
      busy ||
      !confirm(
        t(
          "Confirmer cette opération ?",
          "Confirm transaction?",
          "A tabbatar da aikin?",
        ),
      )
    )
      return;
    const form = e.currentTarget;
    setBusy(true);
    try {
      const result = await request("finance/" + path, "POST", body);
      say(
        "created" in result
          ? t("Factures créées", "Invoices issued", "Takardun kuɗi") +
              " · " +
              result.created
          : t("Enregistré", "Saved", "An adana"),
      );
      form.reset();
      await load();
      await refresh();
    } catch (err) {
      say((err as Error).message);
    } finally {
      setBusy(false);
    }
  }
  return (
    <section>
      {msg && <p role="status">{msg}</p>}
      <details>
        <summary>
          {t(
            "Tarifs, échéances et facturation par classe",
            "Rates, deadlines and class billing",
            "Farashi da biyan kuɗin aji",
          )}
        </summary>
        {group && (
          <>
            <label>
              {t("Classe", "Class", "Aji")}
              <select
                disabled={busy}
                value={group.id}
                onChange={(e) => {
                  pick(e.target.value);
                  say("");
                }}
              >
                {rates.groups.map((g) => (
                  <option value={g.id} key={g.id}>
                    {g.name}
                  </option>
                ))}
              </select>
            </label>
            <h3>
              {group.level} ·{" "}
              {money(fees.reduce((sum, f) => sum + f.amount, 0))}
            </h3>
            {director && (
              <form
                key={group.id}
                onSubmit={(e) => {
                  const f = new FormData(e.currentTarget);
                  void submit(e, "rates", {
                    level: group.level_id,
                    label: f.get("label"),
                    due: f.get("due"),
                    amount: Number(f.get("amount")),
                  });
                }}
              >
                <label>
                  {t("Frais du niveau", "Level fee", "Kuɗin mataki")}
                  <input name="label" minLength={2} maxLength={100} required />
                </label>
                <label>
                  XOF
                  <input
                    type="number"
                    name="amount"
                    min={1}
                    max={9999999999}
                    required
                  />
                </label>
                <label>
                  {t("Échéance", "Due date", "Ranar biya")}
                  <input
                    type="date"
                    name="due"
                    required
                    min={group.start_date}
                    max={group.end_date}
                  />
                </label>
                <button disabled={busy}>
                  {t("Ajouter une échéance", "Add installment", "Ƙara lokaci")}
                </button>
              </form>
            )}
            {fees.map((f) => (
              <form
                key={f.id}
                onSubmit={(e) =>
                  submit(
                    e,
                    (
                      (e.nativeEvent as SubmitEvent)
                        .submitter as HTMLButtonElement
                    )?.name === "withdraw"
                      ? "rates/" + f.id + "/withdraw"
                      : "batch/" + group.id + "/" + f.id,
                    {},
                  )
                }
              >
                <p>
                  {f.due_date} · {f.name} · {money(f.amount)}
                </p>
                <button disabled={busy}>
                  {t("Facturer", "Bill", "Caji")} {group.name}
                </button>
                {director && (
                  <button type="submit" name="withdraw" disabled={busy}>
                    {t(
                      "Retirer cette échéance",
                      "Withdraw installment",
                      "Cire lokaci",
                    )}
                  </button>
                )}
              </form>
            ))}
          </>
        )}
      </details>
      <details>
        <summary>
          {t("Rapprochement de caisse", "Cash reconciliation", "Binciken kuɗi")}{" "}
          · Niamey
        </summary>
        <input
          aria-label="Date"
          type="date"
          disabled={busy}
          max={today()}
          value={day}
          onChange={(e) => date(e.target.value)}
        />
        {book && (
          <>
            <p>
              {t(
                "Encaissements − contre-passations = net",
                "Cash − reversals = net",
                "Kuɗi − sokewa = saura",
              )}{" "}
              · {money(book.gross)} − {money(book.reversed)} ={" "}
              <strong>{money(book.expected)}</strong>
            </p>
            <form
              key={day}
              onSubmit={(e) => {
                const f = new FormData(e.currentTarget);
                void submit(e, "counts", {
                  day,
                  counted: Number(f.get("counted")),
                  note: f.get("note"),
                });
              }}
            >
              <label>
                {t(
                  "Net compté (fin moins début)",
                  "Net cash (closing minus opening)",
                  "Kuɗin da aka ƙirga",
                )}
                <input type="number" name="counted" required />
              </label>
              <label>
                {t(
                  "Motif obligatoire en cas d’écart",
                  "Reason required for discrepancies",
                  "Dalilin bambanci",
                )}
                <input name="note" maxLength={300} />
              </label>
              <button disabled={busy}>
                {t("Rapprocher", "Reconcile", "Tabbatar")}
              </button>
            </form>
            {book.history.map((h) => (
              <p key={h.created_at}>
                {h.username} ·{" "}
                {new Date(h.created_at).toLocaleString(undefined, {
                  timeZone: "Africa/Niamey",
                })}{" "}
                · {money(h.data.counted)} / {money(h.data.expected)} ·{" "}
                {t("Écart", "Difference", "Bambanci")} {money(h.data.gap)} ·{" "}
                {h.data.note}
              </p>
            ))}
          </>
        )}
      </details>
    </section>
  );
}
