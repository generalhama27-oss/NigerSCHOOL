import type { CSSProperties } from "react";

export type Identity = {
  color: string;
  accent: string;
  logo: string;
  motto: string;
  white_label: boolean;
};

export function theme({color = "#126653", accent = "#ed842f"}: Partial<Identity>) {
  const [r,g,b] = [1,3,5].map(i => {
    const c = parseInt(color.slice(i,i+2),16)/255;
    return c <= .04045 ? c/12.92 : ((c+.055)/1.055)**2.4;
  });
  return {
    "--school": color,
    "--accent": accent,
    "--on-school": .2126*r+.7152*g+.0722*b > .179 ? "black" : "white",
  } as CSSProperties;
}

export function Masthead({data, name}: {data: Partial<Identity>, name: string}) {
  return <div className="masthead" style={theme(data)}>
    {data.logo && <img src={data.logo} alt="" />}
    <div><strong>{name}</strong>{data.motto && <span>{data.motto}</span>}</div>
  </div>;
}
