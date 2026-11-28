/// <reference types="vite/client" />

interface ImportMetaEnv {
  readonly NEXT_PUBLIC_HOTEL_AGENT_URL?: string;
  readonly NEXT_PUBLIC_CEYLONGATE_WEB_URL?: string;
  readonly NEXT_PUBLIC_WSO2_BASE_URL?: string;
  readonly NEXT_PUBLIC_WSO2_CINNAMON_CLIENT_ID?: string;
}

interface ImportMeta {
  readonly env: ImportMetaEnv;
}
