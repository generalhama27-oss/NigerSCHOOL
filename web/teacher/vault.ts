import type {Identity} from "../identity";
export type Lesson = {
  id:string; group:string; subject:string; scale:string|null; mode:string;
  history?:{kind:string;day:string;slot?:string;title:string;total:number;absent:number;late:number;stage?:string;feedback?:string}[];
  slots:{id:string;day:number;start:string;finish?:string}[];
  pupils:{id:string;matricule:string;name:string}[];
  periods:{id:string;name:string;start_date:string;end_date:string;is_locked:boolean}[];
};
export type Snapshot = {account:string;brand?:Identity;school:string;code:string;name:string;lessons:Lesson[];homework:boolean};
export type Action = {id:string;lesson:string;payload:Record<string,unknown>;label:string;error?:string};
export type State = {data:Snapshot;queue:Action[];synced:number};

const encode = new TextEncoder();
function base64(bytes:Uint8Array) {
  let text="";
  for (let i=0;i<bytes.length;i+=8192) text+=String.fromCharCode(...bytes.subarray(i,i+8192));
  return btoa(text);
}
const decode=(s:string)=>Uint8Array.from(atob(s), c=>c.charCodeAt(0));

export async function unlock(name:string,password:string) {
  const storage = "ns-teacher:"+base64(new Uint8Array(await crypto.subtle.digest("SHA-256",encode.encode(name))));
  let previous = localStorage.getItem(storage);
  const record = previous && JSON.parse(previous);
  const salt = record ? decode(record.salt) : crypto.getRandomValues(new Uint8Array(16));
  const material = await crypto.subtle.importKey("raw",encode.encode(password),"PBKDF2",false,["deriveKey"]);
  const key = await crypto.subtle.deriveKey({name:"PBKDF2",hash:"SHA-256",salt,iterations:600000},
    material,{name:"AES-GCM",length:256},false,["encrypt","decrypt"]);
  const state:State|undefined = record ? JSON.parse(new TextDecoder().decode(await crypto.subtle.decrypt(
    {name:"AES-GCM",iv:decode(record.iv)},key,decode(record.data)))) : undefined;

  async function save(next:State|null) {
    const iv=crypto.getRandomValues(new Uint8Array(12));
    const data=await crypto.subtle.encrypt({name:"AES-GCM",iv},key,encode.encode(JSON.stringify(next)));
    const commit=()=>{
      if(localStorage.getItem(storage)!==previous) throw Error("Autre session active. Verrouillez puis rouvrez.");
      if(!next) { localStorage.removeItem(storage); previous=null; return; }
      const value=JSON.stringify({salt:base64(salt),iv:base64(iv),data:base64(new Uint8Array(data))});
      localStorage.setItem(storage,value);
      previous=value;
    };
    if(navigator.locks) await navigator.locks.request(storage,commit);
    else commit();
  }
  return {state,save};
}
