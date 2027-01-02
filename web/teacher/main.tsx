import {theme} from "../identity";
import {useEffect,useState,type FormEvent} from "react";
import {createRoot} from "react-dom/client";
import {BookOpen,ClipboardCheck,GraduationCap,Lock,RefreshCw} from "lucide-react";
import {unlock,type State,type Lesson,type Action,type Snapshot} from "./vault";
import "./style.css";
import {t,language,setLanguage} from "./languages";
declare global {
  interface Window { TeacherJobs?:{
    enable(account:string,access:string,refresh:string,lang:string):boolean;
    update(account:string,actions:string,lang:string):boolean;
    active(account:string):boolean;
    clear():void;
  }}
}
const jobs=window.TeacherJobs;
const kinds=["roll","grades","homework"];


if ("serviceWorker" in navigator && !navigator.userAgent.includes("NigerSchoolTeacher/"))
  navigator.serviceWorker.register("/teacher/sw.js").catch(()=>{});

type Login = {access_token:string; refresh_token:string;roles:string[];must_change_password:boolean};
type Session = {state:State;save:(s:State|null)=>Promise<void>;auth?:Login};
class Refusal extends Error {
  constructor(public status:number,detail:string) {
    super(({action_conflict:"Déjà envoyé. Vérifiez l’historique.",invalid_due:"Échéance hors période.",invalid_day:"Date de cours incorrecte.",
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
function Entry({lesson:l,tab,add,edit,slot,date}:{edit?:Action;slot:string;date:string;lesson:Lesson;tab:number;add:(payload:Action["payload"])=>Promise<boolean>}) {
  const initial=edit?.payload||{};
  const marks=Object.fromEntries(((initial.marks||[]) as Record<string,string>[]).map(m=>[m.id||m.student,m]));
  const changed=edit && ((tab!==2 && (l.pupils.length!==Object.keys(marks).length||l.pupils.some(p=>!marks[p.id])))||
    (tab===0&&!l.slots.some(s=>s.id===initial.slot))||
    (tab===1&&!l.periods.some(p=>p.id===initial.period&&!p.is_locked)));
  const [late,setLate]=useState<Record<string,string>>(()=>Object.fromEntries(Object.entries(marks).map(([id,m])=>[id,m.status||m.exception||""])));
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
  if(changed)return <p>{t("Classe ou période modifiée. Vérifiez la saisie avec la direction.")}</p>;
  if(!l.pupils.length) return <p>{t("Aucun élève actif.")}</p>;
  if(!tab && !l.slots.length) return <p>{t("La direction doit programmer un créneau pour cet appel.")}</p>;
  return <form onSubmit={submit}>
    <div className="grid">
      {tab===0 && <label>{t("Créneau")}<select name="slot" defaultValue={String(initial.slot||slot)} required>{l.slots.map(s=>
        <option key={s.id} value={s.id}>{["",t("Lundi"),t("Mardi"),t("Mercredi"),t("Jeudi"),t("Vendredi"),t("Samedi"),t("Dimanche")][s.day]} · {s.start.slice(0,5)}</option>)}</select></label>}
      {tab!==0 && <label>{t("Titre")}<input name="title" defaultValue={String(initial.title||"")} maxLength={180} required pattern=".*\S.*"/></label>}
      {tab!==2 && <label>{t("Date")}<input type="date" name="day" required defaultValue={String(initial.day||date||today())} max={today()}/></label>}
      {tab===1 && <>
        <label>{t("Période")}<select required name="period" defaultValue={String(initial.period||"")}>{l.periods.filter(p=>!p.is_locked).map(p=>
          <option key={p.id} value={p.id}>{p.name} · {p.start_date} – {p.end_date}</option>)}</select></label>
        {l.mode==="competency"?<label>{t("Domaine")}<input name="domain" defaultValue={String(initial.domain||"")} maxLength={120} required/></label>:
          <label>{t("Coefficient")}<input name="weight" type="number" step=".01" min=".01" defaultValue={String(initial.coefficient||1)} required/></label>}
      </>}
      {tab===2 && <label>{t("À rendre le")}<input name="due" defaultValue={String(initial.due||"")} type="date" min={today()} required/></label>}
    </div>
    {tab===2?<label>{t("Consignes")}<textarea name="body" defaultValue={String(initial.body||"")} maxLength={3000} rows={5} required/></label>:
      <><h2>{l.pupils.length} {t("élèves")} {tab===1 && l.scale ? " · "+t("Notes sur")+" "+Number(l.scale):""}</h2>
      {l.pupils.map(p=><div key={p.id} className="pupil">
        <label htmlFor={p.id}>{p.name}<small>{p.matricule}</small></label>
        {tab===0?<><select name={p.id} id={p.id} defaultValue={marks[p.id]?.status} onChange={e=>setLate({...late,[p.id]:e.target.value})}>
          <option value="present">{t("Présent")}</option><option value="absent">{t("Absent")}</option><option value="late">{t("Retard")}</option></select>
          {late[p.id]==="late" && <input name={"m"+p.id} defaultValue={marks[p.id]?.minutes} type="number" aria-label={"Minutes · "+p.name} placeholder="Min" min={1} max={720} required/>}</>:
        <>{l.mode==="competency"?<select name={p.id} id={p.id} defaultValue={marks[p.id]?.level} disabled={!!late[p.id]} required>
          <option value="">{t("Niveau")}</option><option value="acquired">{t("Acquis")}</option><option value="in_progress">{t("En cours")}</option>
          <option value="not_acquired">{t("Non acquis")}</option></select>:
          <input name={p.id} id={p.id} defaultValue={marks[p.id]?.score} type="number" min={0} max={Number(l.scale)} step=".01" disabled={!!late[p.id]} required/>}
          <label><input type="checkbox" defaultChecked={!!marks[p.id]?.exception} name={"a"+p.id} onChange={e=>setLate({...late,[p.id]:e.target.checked?"yes":""})}/>{t("Absent")}</label></>}
      </div>)}</>}
    <button className="commit">{edit?t("Enregistrer la correction"):[t("Enregistrer l’appel"),t("Enregistrer en brouillon"),t("Publier le devoir")][tab]}</button>
    <p>{t("En cas de coupure, la saisie validée sera conservée sur cet appareil jusqu’à synchronisation.")}</p>
  </form>;
}

function App(){
  const [session,set]=useState<Session>(),[online,net]=useState(navigator.onLine);
  const [busy,wait]=useState(false),[message,info]=useState(""),[tab,select]=useState(0),[lid,choose]=useState("");
  const [username,name]=useState("");
  const [edit,change]=useState<Action>(),[slot,pick]=useState(""),[date,day]=useState(today);
  const [lang,switchLang]=useState(language),[auto,enable]=useState(false);
  function mirror(next:State,skip?:string){
    return jobs?.update(next.data.account,JSON.stringify(next.queue.filter(q=>!q.error&&q.id!==skip)
      .map(({id,lesson,payload})=>({id,lesson,payload}))),language);
  }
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
    const data:Snapshot=await api("teacher/snapshot",undefined,s.auth);
    if(data.account===state.data.account)await commit({...state,data,synced:Date.now()});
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
    const up=()=>{net(true);if(session?.auth&&!edit)void run(()=>sync(session));};
    const down=()=>net(false);
    window.addEventListener("online",up);window.addEventListener("offline",down);
    return ()=>{window.removeEventListener("online",up);window.removeEventListener("offline",down)};
  },[session,busy,edit]);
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
      if(jobs && auth && jobs.active(state.data.account)){
        if(jobs.enable(state.data.account,auth.access_token,auth.refresh_token,language))mirror(state);
      }
      enable(!!jobs?.active(state.data.account));
      const current={state,auth,save:async(next:State|null)=>{
        await vault.save(next);
        if(next && jobs?.active(next.data.account) && !mirror(next))enable(false);
      }};
      change(undefined);pick("");day(today());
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
      const action={label,id:edit?.id||crypto.randomUUID(),lesson:l.id,payload};
      const next={...session,state:{...session.state,queue:edit?session.state.queue.map(q=>q.id===edit.id?action:q):[...session.state.queue,action]}};
      await session.save(next.state);set(next);change(undefined);saved=true;
      await sync(next);
    });
    return saved;
  }
  function lock(){
    if(session?.auth)void api("auth/logout",{refresh_token:session.auth.refresh_token}).catch(()=>{});
    jobs?.clear();change(undefined);set(undefined);info("");
  }
  const brand=state?.data.brand;
  const weekday=new Date(date+"T12:00Z").getUTCDay()||7;
  const courses=state?.data.lessons.flatMap(c=>c.slots.filter(s=>s.day===weekday).map(s=>({c,s})))
    .sort((a,b)=>a.s.start.localeCompare(b.s.start))||[];
  const alerts=state?.data.lessons.flatMap(c=>(c.history||[]).filter(h=>h.feedback||
    (h.kind==="homework"&&h.day>=today()&&Date.parse(h.day)-Date.parse(today())<=86400000))
    .map(h=>[c.group,h.day,h.title,h.feedback||t("Échéance proche")].join(" · ")))||[];
  function focus(){requestAnimationFrame(()=>document.querySelector("#entry")?.scrollIntoView())}
  return <div style={brand && theme(brand)}><header>
    {brand?.logo?<img src={brand.logo} alt=""/>:<GraduationCap size={32}/>}
    <div><b>{brand?.white_label?state?.data.code:"NigerSCHOOL"}</b><small>{t("Enseignants")}</small></div>
    <select className="lang" aria-label="FR / EN / HA" value={lang} onChange={e=>{
      setLanguage(e.target.value);switchLang(language);info("");
      if(state&&auto)mirror(state,edit?.id);
    }}><option value="fr">FR</option><option value="en">EN</option><option value="ha">HA</option></select>
    <span>{online?t("En ligne"):t("Hors connexion")}</span>
    {session && <button disabled={busy} aria-label={t("Verrouiller")} onClick={lock}><Lock size={16}/>{t("Verrouiller")}</button>}</header>
    <main><div role="status">{busy?t("Traitement…"):t(message)}</div>
    {!session||!state?<form className="login" onSubmit={login}>
      <h1>{t("Mon espace enseignant")}</h1><p>{t("Connectez-vous une première fois pour préparer vos classes.")}</p>
      <fieldset disabled={busy}>
      <label>{t("Identifiant")}<input name="username" required value={username} onChange={e=>name(e.target.value)} autoComplete="username"/></label>
      <label>{t("Secret local · 10 caractères minimum")}<input type="password" required name="secret" minLength={10} autoComplete="off"/></label>
      <small>{t("Choisissez un secret distinct pour chiffrer vos saisies. Gardez-le pour les prochaines ouvertures.")}</small>
      <label>{t("Mot de passe du portail")}<input type="password" name="password" autoComplete="current-password"/></label>
      <label>{t("Code de sécurité si demandé")}<input name="otp" autoComplete="one-time-code"/></label>
      <button disabled={!online}>{t("Se connecter et synchroniser")}</button>
      <button className="secondary" id="local">{t("Ouvrir la copie locale")}</button>
      </fieldset></form>:<>
      <h1>{state.data.school}</h1>
      <p>{state.data.name} · {t("Classes chargées le")} {new Date(state.synced).toLocaleString(lang)}</p>
      <fieldset disabled={busy}>
      <section className="agenda">
        <div className="line"><h2>{date===today()?t("Cours du jour"):t("Planning")}</h2>
          <input type="date" aria-label={t("Planning")} value={date} disabled={!!edit} onChange={e=>{day(e.target.value||today());pick("")}}/></div>
        {!courses.length&&<p>{t("Aucun cours prévu.")}</p>}
        {courses.map(({c,s})=>{
          const done=c.history?.some(h=>h.slot===s.id&&h.day===date);
          const pending=state.queue.some(q=>q.payload.slot===s.id&&q.payload.day===date);
          return <div className="line" key={s.id}><div><b>{s.start.slice(0,5)} – {s.finish?.slice(0,5)}</b>
            <small>{c.group} · {c.subject}</small></div>
            <button disabled={!!edit||done||pending||date>today()} onClick={()=>{choose(c.id);pick(s.id);select(0);focus()}}>
            {done?t("Appel enregistré"):pending?t("En attente"):t("Faire l’appel")}</button></div>
        })}
        <details open={!!alerts.length||state.queue.some(q=>q.error)}><summary>{t("Notifications")} ({alerts.length+state.queue.filter(q=>q.error).length})</summary>
          {alerts.map((a,i)=><p key={i}>{a}</p>)}
          {state.queue.filter(q=>q.error).map(q=><p key={q.id}>{t(String(q.payload.kind))} · {t(q.error!)}</p>)}
        </details>
      </section>
      <section><div className="line"><b>{state.queue.length} {t("en attente")}</b>
        {session.auth?<button type="button" disabled={!online||!!edit} onClick={()=>run(()=>sync(session))}><RefreshCw size={16}/>{t("Synchroniser")}</button>:
        <button onClick={lock}>{t("Se reconnecter")}</button>}</div>
        {jobs&&<label><input type="checkbox" checked={auto} disabled={!!edit||(!auto&&!session.auth)} onChange={e=>{
          if(!e.target.checked){jobs.clear();enable(false);return}
          if(session.auth&&jobs.enable(state.data.account,session.auth.access_token,session.auth.refresh_token,lang)&&mirror(state))enable(true);
          else info(t("Synchronisation indisponible."));
        }}/>{t("Envoi en arrière-plan sur cet appareil personnel")}</label>}
        {state.queue.length>0 && <details open={!session.auth || state.queue.some(q=>q.error)}>
        <summary>{t("Voir les saisies")}</summary>
        {state.queue.map(q=><div key={q.id} className="line">{state.data.lessons.find(c=>c.id===q.lesson)?.group} · {t(String(q.payload.kind))} · {String(q.payload.title||q.payload.day)} {q.error&&t(q.error)}
          <button disabled={!!edit||!state.data.lessons.some(c=>c.id===q.lesson)} onClick={()=>{
            mirror(state,q.id);change(q);choose(q.lesson);select(kinds.indexOf(String(q.payload.kind)));focus()
          }}>{t("Modifier")}</button>
          <button className="secondary" disabled={!!edit} onClick={()=>run(async()=>{
            if(!confirm(t("Supprimer cette saisie locale ?")))return;
            const next={...state,queue:state.queue.filter(x=>x.id!==q.id)};
            await session.save(next);set({...session,state:next});
          })}>{t("Retirer")}</button></div>)}
        </details>}
      </section>
      {l?<section id="entry">
        {edit&&<button onClick={()=>{change(undefined);mirror(state)}}>{t("Annuler la correction")}</button>}
        <label>{t("Classe et matière")}<select disabled={!!edit} value={l.id} onChange={e=>{choose(e.target.value);pick("")}}>
        {state.data.lessons.map(c=><option key={c.id} value={c.id}>{c.group} · {c.subject}</option>)}</select></label>
        <details className="history"><summary>{t("Historique")} ({l.history?.length||0})</summary>
          {l.history?.map((h,i)=><div className="line" key={i}>
            <span>{h.day} · {t(h.kind)} · {h.title}</span>
            {h.kind==="roll"?<small>{h.total} · {t("Absences")} {h.absent} · {t("Retards")} {h.late}</small>:<small>{t(h.stage||"")} {h.feedback}</small>}
          </div>)}</details>
        <nav>{[ClipboardCheck,GraduationCap,BookOpen].map((Icon,i)=><button key={i} disabled={!!edit} aria-pressed={tab===i} onClick={()=>select(i)}><Icon size={18}/>{t(tabs[i])}</button>)}</nav>
        {tab===2&&!state.data.homework?<p>{t("Devoirs désactivés par la direction.")}</p>:
        <Entry key={l.id+tab+slot+date+edit?.id} edit={edit} slot={slot} date={slot?date:""} lesson={l} tab={tab} add={add}/>}</section>:<section>{t("Aucun cours affecté pour cette année.")}</section>}
      <button className="secondary" disabled={!!state.queue.length} onClick={()=>run(async()=>{
        if(confirm(t("Effacer les classes de cet appareil ?"))){await session.save(null);lock()}
      })}>{t("Effacer la copie locale")}</button>
      </fieldset></>}
    </main></div>;
}
createRoot(document.getElementById("root")!).render(<App/>);
