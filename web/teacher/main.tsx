import {theme} from "../identity";
import {useEffect,useState,type FormEvent} from "react";
import {createRoot} from "react-dom/client";
import {BookOpen,ClipboardCheck,GraduationCap,Lock,RefreshCw} from "lucide-react";
import {unlock,type State,type Lesson,type Action,type Snapshot} from "./vault";
import "./style.css";

if ("serviceWorker" in navigator && !navigator.userAgent.includes("NigerSchoolTeacher/"))
  navigator.serviceWorker.register("/teacher/sw.js").catch(()=>{});

type Login = {access_token:string; refresh_token:string;roles:string[];must_change_password:boolean};
type Session = {state:State;save:(s:State|null)=>Promise<void>;auth?:Login};
class Refusal extends Error {
  constructor(public status:number,detail:string) {
    super(({invalid_due:"Échéance hors période.",invalid_day:"Date de cours incorrecte.",
      period_locked:"Période verrouillée.",score_range:"Note hors barème.",record_conflict:"Appel ou résultat déjà enregistré.",
      invalid_otp:"Code de sécurité invalide.",otp_required:"Code de sécurité requis."} as Record<string,string>)[detail]
      || (status===401?"Reconnectez-vous en ligne.":status===403||status===404?"Accès ou affectation refusée.":"Saisie refusée. Vérifiez le cours et les dates."));
  }
}
async function api(path:string,body?:unknown,auth?:Login) {
  const r=await fetch("/api/v1/"+path,{method:body?"POST":"GET",cache:"no-store",
    signal:AbortSignal.timeout(20000),body:body?JSON.stringify(body):undefined,
    headers:{"Content-Type":"application/json",...(auth?{Authorization:"Bearer "+auth.access_token}:{})}});
  if(!r.ok) throw new Refusal(r.status,(await r.json().catch(()=>({}))).detail);
  return r.status===204?null:r.json();
}
const tabs=["Appel","Notes","Devoir"] as const;
const today=()=>new Intl.DateTimeFormat("sv-SE",{timeZone:"Africa/Niamey"}).format(new Date());
function Entry({lesson:l,tab,add}:{lesson:Lesson;tab:number;add:(payload:Action["payload"])=>Promise<boolean>}) {
  const [late,setLate]=useState<Record<string,string>>({});
  async function submit(e:FormEvent<HTMLFormElement>){
    e.preventDefault();
    const form=e.currentTarget, d=new FormData(form);
    const value=(key:string)=>String(d.get(key)||"").trim();
    const day=value("day"), title=value("title");
    let data:Action["payload"];
    if(tab===0){
      data={kind:"roll",day,slot:value("slot"),marks:l.pupils.map(p=>({
        id:p.id,status:value(p.id),minutes:value(p.id)==="late"?Number(value("m"+p.id)):null
      }))};
    }else if(tab===1){
      const skills=l.mode==="competency";
      data={kind:"grades",lesson:l.id,day,title,period:value("period"),
        ...(skills?{domain:value("domain")}:{maximum:l.scale,coefficient:value("weight")}),
        marks:l.pupils.map(p=>({student:p.id,...(value("a"+p.id)?{exception:"absent"}:
          skills?{level:value(p.id)}:{score:value(p.id)})}))};
    }else data={kind:"homework",title,body:value("body"),due:value("due")};
    if(await add(data)){ form.reset();setLate({}); }
  }
  if(!l.pupils.length) return <p>Aucun élève actif.</p>;
  if(!tab && !l.slots.length) return <p>La direction doit programmer un créneau pour cet appel.</p>;
  return <form onSubmit={submit}>
    <div className="grid">
      {tab===0 && <label>Créneau<select name="slot" required>{l.slots.map(s=>
        <option key={s.id} value={s.id}>{["","Lundi","Mardi","Mercredi","Jeudi","Vendredi","Samedi","Dimanche"][s.day]} · {s.start.slice(0,5)}</option>)}</select></label>}
      {tab!==0 && <label>Titre<input name="title" maxLength={180} required pattern=".*\S.*"/></label>}
      {tab!==2 && <label>Date<input type="date" name="day" required defaultValue={today()} max={today()}/></label>}
      {tab===1 && <>
        <label>Période<select required name="period">{l.periods.filter(p=>!p.is_locked).map(p=>
          <option key={p.id} value={p.id}>{p.name} · {p.start_date} – {p.end_date}</option>)}</select></label>
        {l.mode==="competency"?<label>Domaine<input name="domain" maxLength={120} required/></label>:
          <label>Coefficient<input name="weight" type="number" step=".01" min=".01" defaultValue={1} required/></label>}
      </>}
      {tab===2 && <label>À rendre le<input name="due" type="date" min={today()} required/></label>}
    </div>
    {tab===2?<label>Consignes<textarea name="body" maxLength={3000} rows={5} required/></label>:
      <><h2>{l.pupils.length} élèves {tab===1 && l.scale ? " · Notes sur "+Number(l.scale):""}</h2>
      {l.pupils.map(p=><div key={p.id} className="pupil">
        <label htmlFor={p.id}>{p.name}<small>{p.matricule}</small></label>
        {tab===0?<><select name={p.id} id={p.id} onChange={e=>setLate({...late,[p.id]:e.target.value})}>
          <option value="present">Présent</option><option value="absent">Absent</option><option value="late">Retard</option></select>
          {late[p.id]==="late" && <input name={"m"+p.id} type="number" aria-label={"Minutes · "+p.name} placeholder="Min" min={1} max={720} required/>}</>:
        <>{l.mode==="competency"?<select name={p.id} id={p.id} disabled={!!late[p.id]} required>
          <option value="">Niveau</option><option value="acquired">Acquis</option><option value="in_progress">En cours</option>
          <option value="not_acquired">Non acquis</option></select>:
          <input name={p.id} id={p.id} type="number" min={0} max={Number(l.scale)} step=".01" disabled={!!late[p.id]} required/>}
          <label><input type="checkbox" name={"a"+p.id} onChange={e=>setLate({...late,[p.id]:e.target.checked?"yes":""})}/>Absent</label></>}
      </div>)}</>}
    <button className="commit">{["Enregistrer l’appel","Enregistrer en brouillon","Publier le devoir"][tab]}</button>
    <p>En cas de coupure, la saisie validée sera conservée sur cet appareil jusqu’à synchronisation.</p>
  </form>;
}

function App(){
  const [session,set]=useState<Session>(),[online,net]=useState(navigator.onLine);
  const [busy,wait]=useState(false),[message,info]=useState(""),[tab,select]=useState(0),[lid,choose]=useState("");
  const [username,name]=useState("");
  async function sync(s:Session){
    if(!s.auth || !navigator.onLine){ info("Enregistré sur cet appareil. Reconnectez-vous pour envoyer.");return; }
    let state=s.state;
    const commit=async(next:State)=>{ await s.save(next); state=next; set({...s,state}); };
    for(const action of state.queue){
      const {id,lesson,payload}=action;
      try{
        await api("teacher/outbox",{id,lesson,payload},s.auth);
      }catch(e){
        if(e instanceof Refusal && e.status===401) {
          set({...s,state,auth:undefined});
          throw e;
        }
        if(!(e instanceof Refusal)||e.status>=500||e.status===429) throw e;
        await commit({...state,queue:state.queue.map(q=>q.id===id?{...q,error:e.message}:q)});
        continue;
      }
      await commit({...state,queue:state.queue.filter(q=>q.id!==id)});
    }
    info(state.queue.length?"Certaines saisies restent à vérifier.":"Synchronisation terminée.");
  }
  function explain(e:unknown){
    info(e instanceof TypeError||e instanceof DOMException?"Réseau ou stockage indisponible. Vérifiez la file avant de réessayer.":(e as Error).message);
  }
  async function run(fn:()=>Promise<void>){
    if(busy)return;
    wait(true);info("");
    try{ await fn(); }catch(e){ explain(e); }finally{wait(false);}
  }
  useEffect(()=>{
    const up=()=>{net(true);if(session?.auth)void run(()=>sync(session));};
    const down=()=>net(false);
    window.addEventListener("online",up);window.addEventListener("offline",down);
    return ()=>{window.removeEventListener("online",up);window.removeEventListener("offline",down)};
  },[session,busy]);
  function login(e:FormEvent<HTMLFormElement>){
    e.preventDefault();
    const form=e.currentTarget, d=new FormData(form), local=(e.nativeEvent as SubmitEvent).submitter?.id==="local";
    void run(async()=>{
      const id=username.trim(), password=String(d.get("password")), secret=String(d.get("secret"));
      if(!local && secret===password) throw Error("Choisissez un secret local distinct du mot de passe.");
      const vault=await unlock(id,secret).catch(()=>{throw Error("Secret local incorrect ou stockage inaccessible.")});
      let state=vault.state, auth:Login|undefined;
      if(!local){
        if(!password)throw Error("Saisissez le mot de passe du portail.");
        auth=await api("auth/login",{username:id,password,otp:d.get("otp")||null}) as Login;
        if(!auth.roles.includes("teacher")||auth.must_change_password) throw Error("Compte enseignant requis. Finalisez la première connexion sur le portail.");
        const data:Snapshot=await api("teacher/snapshot",undefined,auth);
        if(state && state.data.account!==data.account)throw Error("Le coffre appartient à un autre compte.");
        state={data,queue:state?.queue||[],synced:Date.now()};
        await vault.save(state);
      }
      if(!state)throw Error("Première connexion en ligne requise.");
      form.reset();
      const current={state,auth,save:vault.save};
      choose("");select(0);set(current);
      if(auth && state.queue.length) await sync(current);
    });
  }
  const state=session?.state,l=state?.data.lessons.find(x=>x.id===lid)||state?.data.lessons[0];
  async function add(payload:Action["payload"]){
    if(!session||!l||busy)return false;
    let saved=false;
    await run(async()=>{
      const label=[l.group,l.subject,tabs[tab],payload.title||payload.day].join(" · ");
      const action={label,id:crypto.randomUUID(),lesson:l.id,payload};
      const next={...session,state:{...session.state,queue:[...session.state.queue,action]}};
      await session.save(next.state);set(next);saved=true;
      await sync(next);
    });
    return saved;
  }
  function lock(){
    if(session?.auth)void api("auth/logout",{refresh_token:session.auth.refresh_token}).catch(()=>{});
    set(undefined);info("");
  }
  const brand=state?.data.brand;
  return <div style={brand && theme(brand)}><header>
    {brand?.logo?<img src={brand.logo} alt=""/>:<GraduationCap size={32}/>}
    <div><b>{brand?.white_label?state?.data.code:"NigerSCHOOL"}</b><small>Enseignants</small></div>
    <span>{online?"En ligne":"Hors connexion"}</span>
    {session && <button disabled={busy} aria-label="Verrouiller" onClick={lock}><Lock size={16}/>Verrouiller</button>}</header>
    <main><div role="status">{busy?"Traitement…":message}</div>
    {!session||!state?<form className="login" onSubmit={login}>
      <h1>Mon espace enseignant</h1><p>Connectez-vous une première fois pour préparer vos classes.</p>
      <fieldset disabled={busy}>
      <label>Identifiant<input name="username" required value={username} onChange={e=>name(e.target.value)} autoComplete="username"/></label>
      <label>Secret local · 10 caractères minimum<input type="password" required name="secret" minLength={10} autoComplete="off"/></label>
      <small>Choisissez un secret distinct pour chiffrer vos saisies. Gardez-le pour les prochaines ouvertures.</small>
      <label>Mot de passe du portail<input type="password" name="password" autoComplete="current-password"/></label>
      <label>Code de sécurité si demandé<input name="otp" autoComplete="one-time-code"/></label>
      <button disabled={!online}>Se connecter et synchroniser</button>
      <button className="secondary" id="local">Ouvrir la copie locale</button>
      </fieldset></form>:<>
      <h1>{state.data.school}</h1>
      <p>{state.data.name} · Classes chargées le {new Date(state.synced).toLocaleString("fr")}</p>
      <fieldset disabled={busy}><section><div className="line"><b>{state.queue.length} en attente</b>
        {session.auth?<button type="button" disabled={!online} onClick={()=>run(()=>sync(session))}><RefreshCw size={16}/>Synchroniser</button>:
        <button onClick={lock}>Se reconnecter</button>}</div>
        {state.queue.length>0 && <details open={!session.auth || state.queue.some(q=>q.error)}>
        <summary>Voir les saisies</summary>
        {state.queue.map(q=><div key={q.id} className="line">{q.label} {q.error}
          <button className="secondary" onClick={()=>run(async()=>{
            if(!confirm("Supprimer cette saisie locale ?"))return;
            const next={...state,queue:state.queue.filter(x=>x.id!==q.id)};
            await session.save(next);set({...session,state:next});
          })}>Retirer</button></div>)}
        </details>}
      </section>
      {l?<section><label>Classe et matière<select value={l.id} onChange={e=>choose(e.target.value)}>
        {state.data.lessons.map(c=><option key={c.id} value={c.id}>{c.group} · {c.subject}</option>)}</select></label>
        <nav>{[ClipboardCheck,GraduationCap,BookOpen].map((Icon,i)=><button key={i} aria-pressed={tab===i} onClick={()=>select(i)}><Icon size={18}/>{tabs[i]}</button>)}</nav>
        {tab===2&&!state.data.homework?<p>Devoirs désactivés par la direction.</p>:
        <Entry key={l.id+tab} lesson={l} tab={tab} add={add}/>}</section>:<section>Aucun cours affecté pour cette année.</section>}
      <button className="secondary" disabled={!!state.queue.length} onClick={()=>run(async()=>{
        if(confirm("Effacer les classes de cet appareil ?")){await session.save(null);lock()}
      })}>Effacer la copie locale</button>
      </fieldset></>}
    </main></div>;
}
createRoot(document.getElementById("root")!).render(<App/>);
