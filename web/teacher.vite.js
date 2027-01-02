import {defineConfig} from "vite";
import {readFileSync} from "node:fs";
export default defineConfig({
  root:"teacher", base:"/teacher/",publicDir:false,
  build:{outDir:"../dist/teacher",emptyOutDir:true},
  plugins:[{
    name:"teacher-shell", enforce:"post",
    generateBundle(_,files) {
      const assets = ["index.html",...Object.keys(files).filter(f=>f.startsWith("assets/"))];
      const source = readFileSync("teacher/worker.js","utf8").replace("__FILES__",JSON.stringify(assets));
      this.emitFile({type:"asset",fileName:"sw.js",source});
    }
  }]
});
