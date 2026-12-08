/// <reference types="vite/client" />

interface ImportMetaEnv {
  readonly NEXT_PUBLIC_RIDE_AGENT_URL?: string;
}

interface ImportMeta {
  readonly env: ImportMetaEnv;
}
