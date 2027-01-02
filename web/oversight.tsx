import {useEffect, useState, type FormEvent} from "react";
import "./communications.css";

type Props = {
  page: string;
  request: (path:string, method?:string, body?:unknown)=>Promise<any>;
  t:(fr:string,en:string,ha:string)=>string;
};
type Pupil = {id:string; matricule:string; first_name:string; last_name:string};
type Incident = Pupil & {day:string; category:string; description:string; action_taken:string|null};
type Row = {id:string; cycle:string; level:string; class_name:string; pupils:number;
  absent:number; late:number; calls:number; attendance:number|null; cards:number; mean_pct:number|null};
type Data = {students:Pupil[]; rows:Incident[]};
type Stats = {years:{id:string;label:string}[]; year:string; rows:Row[];
  money:{billed:number;paid:number;balance:number}|null};
const identity=(s:Pupil)=>[s.last_name,s.first_name,"·",s.matricule].join(" ");
const percent=(n:number|null)=>n==null?"—":Number(n).toLocaleString()+" %";

export function Oversight({page,request,t}:Props){
  const [cases,setCases]=useState<Data>(), [stats,setStats]=useState<Stats>(),
    [busy,lock]=useState(false), [error,fail]=useState(""), [query,search]=useState(""),
    [closed,history]=useState(false), [cycle,filter]=useState("");
  async function run(work:()=>Promise<void>){
    lock(true); fail("");
    try {await work()} catch(e){fail((e as Error).message)} finally {lock(false)}
  }
  async function refresh(year=""){
    if(page==="discipline") setCases(await request(page));
    else {setStats(await request(year?"statistics?year="+year:page));filter("")}
  }
  useEffect(()=>{void run(()=>refresh())},[]);
  function submit(event:FormEvent<HTMLFormElement>,id?:string){
    event.preventDefault();
    const form=event.currentTarget;
    const values=Object.fromEntries(new FormData(form));
    void run(async()=>{
      await request(id?"discipline/"+id+"/close":"discipline","POST",values);
      form.reset();
      await refresh();
    });
  }
  function download(format:string){
    void run(async()=>{
      const blob=await request("statistics?year="+stats!.year+"&export="+format);
      const a=document.createElement("a");
      a.href=URL.createObjectURL(blob);
      a.download="NigerSCHOOL-statistiques."+format;
      a.click(); setTimeout(()=>URL.revokeObjectURL(a.href),30000);
    });
  }
  const matches=(s:Pupil)=>identity(s).toLowerCase().includes(query.toLowerCase().trim());
  const incidents=cases?.rows.filter(r=>Boolean(r.action_taken)===closed && matches(r))??[];
  const rows=stats?.rows.filter(r=>!cycle||r.cycle===cycle)??[];
  return <section className="comms" aria-busy={busy}>
    {error && <p role="alert">{error}</p>}
    {busy && <progress/>}
    {cases && <>
      <h2>{t("Incidents · accès restreint","Restricted incidents","Laifuka · keɓantacce")}</h2>
      <label>{t("Nom ou matricule","Name or student ID","Suna ko lamba")}
        <input type="search" value={query} onChange={e=>search(e.target.value)}/></label>
      <details><summary>{t("Déclarer un incident","Report an incident","Bayar da rahoto")}</summary>
        <form onSubmit={e=>submit(e)}>
          <label>{t("Élève inscrit","Enrolled student","Ɗalibi")}
            <select required name="student" defaultValue="">
              <option value="">—</option>
              {cases.students.filter(matches).map(s=><option value={s.id} key={s.id}>{identity(s)}</option>)}
            </select></label>
          <label>{t("Date des faits","Incident date","Rana")}<input type="date" required name="day"/></label>
          <label>{t("Catégorie","Category","Rukuni")}<input name="category" required minLength={2} maxLength={80}/></label>
          <label>{t("Faits observés","Observed facts","Abin da aka gani")}<textarea required name="description" minLength={3} maxLength={2000}/></label>
          <button disabled={busy}>{t("Enregistrer","Save","Ajiye")}</button>
        </form>
      </details>
      <button aria-pressed={!closed} onClick={()=>history(false)}>{t("À traiter","Open","Ana jira")}</button>
      <button aria-pressed={closed} onClick={()=>history(true)}>{t("Clôturés","Closed","An rufe")}</button>
      {!incidents.length && <p>{t("Aucun incident","No incidents","Babu rahoto")}</p>}
      {incidents.map(r=><article key={r.id}>
        <strong>{identity(r)}</strong><p>{r.day} · {r.category}</p>
        <details><summary>{t("Consulter le dossier","View record","Duba bayani")}</summary>
          <p>{r.description}</p>
          {r.action_taken?<p><b>{t("Suite donnée","Action taken","Mataki")}</b> · {r.action_taken}</p>:
            <form onSubmit={e=>submit(e,r.id)}>
              <label>{t("Mesure prise","Action taken","Mataki")}<textarea name="action" required minLength={3} maxLength={1000}/></label>
              <button disabled={busy}>{t("Clôturer définitivement","Close permanently","Rufe gaba ɗaya")}</button>
            </form>}
        </details>
      </article>)}
    </>}
    {stats && <>
      <h2>{t("Bilan par classe","Class overview","Takaitaccen bayanin aji")}</h2>
      <label>{t("Année scolaire","School year","Shekara")}
        <select disabled={busy} value={stats.year} onChange={e=>{const id=e.target.value;void run(()=>refresh(id))}}>
          {stats.years.map(y=><option value={y.id} key={y.id}>{y.label}</option>)}
        </select></label>
      <label>{t("Cycle affiché","Displayed cycle","Zango")}
        <select value={cycle} onChange={e=>filter(e.target.value)}>
          <option value="">{t("Tous","All","Duka")}</option>
          {Array.from(new Set(stats.rows.map(r=>r.cycle))).map(c=><option key={c}>{c}</option>)}
        </select></label>
      <p><b>{rows.reduce((n,r)=>n+r.pupils,0)}</b> {t("inscriptions","enrolments","rajista")} · {rows.length} {t("classes","classes","azuzuwa")}</p>
      <div className="report-grid" tabIndex={0} role="region" aria-label={t("Statistiques par classe","Class statistics","Ƙididdigar aji")}><table style={{minWidth:780,width:"100%",textAlign:"left"}}>
        <thead><tr>{[t("Classe","Class","Aji"),t("Inscrits","Enrolled","Ɗalibai"),t("Relevés","Records","Rajista"),
          t("Absences","Absences","Rashi"),t("Retards","Late","Jinkiri"),t("Présence","Attendance","Halarta"),
          t("Bulletins","Reports","Sakamako"),t("Moyenne","Mean","Matsakaici")].map(h=><th scope="col" key={h}>{h}</th>)}</tr></thead>
        <tbody>{rows.map(r=><tr key={r.id}><td>{r.cycle} · {r.class_name}</td><td>{r.pupils}</td><td>{r.calls}</td>
          <td>{r.absent}</td><td>{r.late}</td><td>{percent(r.attendance)}</td><td>{r.cards}</td><td>{percent(r.mean_pct)}</td></tr>)}</tbody>
      </table></div>
      <p>{t("Présence avec retards inclus. Moyenne des derniers bulletins périodiques chiffrés publiés, sur 100.",
        "Attendance includes late arrivals. Mean of latest published numeric period reports out of 100.",
        "Halarta ta haɗa masu jinkiri. Matsakaicin sakamakon da aka fitar bisa 100.")}</p>
      {stats.money && <article>
        <strong>{t("Établissement · année entière","School · full year","Makaranta · shekara")}</strong>
        <p>{t("Facturé","Billed","Kuɗin da ake bi")} · {Number(stats.money.billed).toLocaleString()} XOF</p>
        <p>{t("Encaissé","Collected","An karɓa")} · {Number(stats.money.paid).toLocaleString()} XOF</p>
        <p>{t("Solde dû","Outstanding","Sauran kuɗi")} · {Number(stats.money.balance).toLocaleString()} XOF</p>
      </article>}
      <p>{t("Exporter l’année · tous les cycles autorisés","Export year · all permitted cycles","Fitar da shekara · duk zangon da aka yarda")}</p>
      {["csv","xlsx"].map(f=><button disabled={busy} key={f} onClick={()=>download(f)}>{f.toUpperCase()}</button>)}
    </>}
  </section>
}
