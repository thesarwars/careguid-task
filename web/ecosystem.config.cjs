// pm2 process file for the production frontend (Next.js standalone server).
//   npm ci && npm run build && npm run standalone:assets
//   pm2 start ecosystem.config.cjs && pm2 save
module.exports = {
  apps: [
    {
      name: "careguide-web",
      script: ".next/standalone/server.js",
      cwd: __dirname,
      instances: 1,
      max_memory_restart: "512M",
      env: {
        NODE_ENV: "production",
        PORT: process.env.WEB_PORT || "3010",
        HOSTNAME: "127.0.0.1",
        API_URL: process.env.API_URL || "http://127.0.0.1:8010",
        SESSION_COOKIE_SECURE: "true",
      },
    },
  ],
};
