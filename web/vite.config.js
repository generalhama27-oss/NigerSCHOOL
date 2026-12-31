import { defineConfig } from "vite";
export default defineConfig({
  server: {
    host: "127.0.0.1",
    proxy: {
      "/api": {
        target: process.env.NS_DEV_API || "http://127.0.0.1:8000",
        headers: { "X-Access": "local" },
      },
    },
  },
});
