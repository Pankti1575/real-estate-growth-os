/// <reference types="vite/client" />

interface ImportMetaEnv {
  /** Base path of the API. Default "/api/v1" works locally (Vite proxy) and behind nginx. */
  readonly VITE_API_BASE_URL?: string
}

interface ImportMeta {
  readonly env: ImportMetaEnv
}
