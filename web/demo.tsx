import { useEffect, useState } from "react";
import { QRCodeSVG } from "qrcode.react";
import { translate } from "./i18n";
import type { Identity } from "./identity";

export type PublicSchool = Identity & {name:string};

// Merge similar antialiasing shades, skip paper and transparent pixels.
export function palette(pixels: Uint8ClampedArray): Partial<Pick<Identity,"color"|"accent">> {
  const bins = new Map<number,number[]>();
  for (let i=0;i<pixels.length;i+=4) {
    const [r,g,b,a] = pixels.subarray(i,i+4);
    if (a<160 || Math.min(r,g,b)>228) continue;
    const id = (r>>5)*64 + (g>>5)*8 + (b>>5);
    const bin = bins.get(id) || [0,0,0,0];
    bin[0]+=r; bin[1]+=g; bin[2]+=b; bin[3]++;
    bins.set(id,bin);
  }
  const colors = [...bins.values()].sort((a,b)=>b[3]-a[3])
    .map(bin=>bin.slice(0,3).map(v=>Math.round(v/bin[3])));
  if (!colors.length) return {};
  const hex = (rgb:number[]) => "#"+rgb.map(v=>v.toString(16).padStart(2,"0")).join("");
  const accent = colors.find(rgb=>Math.hypot(...rgb.map((v,i)=>v-colors[0][i]))>100);
  return {color:hex(colors[0]), ...(accent ? {accent:hex(accent)} : {})};
}

export function useLoginSchool() {
  const [school,set] = useState<PublicSchool>();
  useEffect(()=>{
    const key = new URLSearchParams(location.search).get("school");
    if (!key || !/^[0-9a-f-]{36}$/i.test(key)) return;
    fetch("/api/v1/configuration/login/"+key,{cache:"no-store"})
      .then(r=>r.ok ? r.json() : undefined).then(set).catch(()=>set(undefined));
  },[]);
  return school;
}

export type Share = {token:string, until:number};
export function SharePanel({share,tr,revoke}:{
  share:Share, tr:(s:string)=>string, revoke:()=>void
}) {
  const [now,tick] = useState(Date.now);
  useEffect(()=>{
    const timer = setInterval(()=>tick(Date.now()),500);
    return ()=>clearInterval(timer);
  },[]);
  const left = Math.ceil((share.until-now)/1000);
  const url = location.origin+"/#specimen="+share.token;
  if (left<=0) return <p role="status">{tr("Lien expiré")}</p>;
  return <div className="share-panel">
    <QRCodeSVG value={url} size={196} level="M" marginSize={4} title={tr("Bulletin fictif")}/>
    <div>
      <strong role="timer">{Math.floor(left/60)}:{String(left%60).padStart(2,"0")}</strong>
      <p>{tr("Toute personne ayant ce lien peut ouvrir le spécimen avant expiration.")}</p>
      <a href={url} target="_blank" rel="noreferrer">{tr("Ouvrir sur cet appareil")}</a>
      <button type="button" className="plain" onClick={revoke}>{tr("Désactiver le lien")}</button>
    </div>
  </div>;
}

export function MobileReport({token}:{token:string}) {
  const [url,set] = useState("");
  const [error,fail] = useState("");
  const tr = translate(navigator.language.split("-")[0]);
  useEffect(()=>{
    history.replaceState(null,"",location.pathname);
    document.title = tr("Bulletin fictif");
    let active = true, blob = "";
    fetch("/api/v1/configuration/specimen",{method:"POST",cache:"no-store",
      headers:{"Content-Type":"application/json"},body:JSON.stringify({token})})
      .then(async r=>{
        if (!r.ok) return fail(r.status===410 || r.status===422 ? "Lien expiré" : "Impossible de traiter la demande.");
        const data = await r.blob();
        if (active) {
          blob = URL.createObjectURL(data);
          set(blob);
        }
      }).catch(()=>fail("Réseau indisponible."));
    return ()=>{active=false; if(blob) URL.revokeObjectURL(blob)};
  },[token]);
  return <main className="phone-report">
    <h1>{tr("Bulletin fictif")}</h1>
    {error ? <p role="alert">{tr(error)}</p> : url ? <>
      <a href={url}>{tr("Ouvrir le PDF")}</a>
      <iframe title={tr("Bulletin fictif")} src={url}/>
    </> : <progress/>}
  </main>;
}
