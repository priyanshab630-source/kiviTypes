# DOR Frontend

React 19 + TypeScript + Vite + Tailwind CSS + Framer Motion frontend for DOR.

## Run

```bash
npm install
npm run dev
```

Vite proxies `/api` to `http://localhost:8000` in development. For production, set `VITE_API_URL` or proxy `/api` at nginx.

## Build

```bash
npm run build
```

The output is `dist/`. The Dockerfile builds it and serves it with nginx using `nginx.conf`.
