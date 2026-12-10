/// <reference types="vite/client" />

interface ImportMetaEnv {
  readonly NEXT_PUBLIC_HOTEL_AGENT_URL?: string;
  readonly NEXT_PUBLIC_CEYLONGATE_WEB_URL?: string;
}

interface ImportMeta {
  readonly env: ImportMetaEnv;
}
