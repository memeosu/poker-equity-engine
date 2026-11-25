# Deploying the web app to Vercel

1. Import the repo in Vercel and set the **Root Directory** to `web`.
2. Add the environment variable `NEXT_PUBLIC_API_URL` (e.g. `https://your-api.onrender.com/api/v1`) for all environments.
3. Make sure the API's CORS settings allow the Vercel domain.
4. Build command `npm run build` (default); `vercel.json` is already provided.

`NEXT_PUBLIC_*` values are inlined at build time, so redeploy after changing it.
If it is unset, the UI shows a banner and disables calculations (no fake results).

Local dev: `cp .env.example .env.local && npm run dev`.
