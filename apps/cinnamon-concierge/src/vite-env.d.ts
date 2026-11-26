/// <reference types="vite/client" />

interface ImportMetaEnv {
  readonly NEXT_PUBLIC_AGENT_B2B_URL?: string;
  readonly NEXT_PUBLIC_WSO2_BASE_URL?: string;
  readonly NEXT_PUBLIC_WSO2_CINNAMON_CLIENT_ID?: string;
}

interface ImportMeta {
  readonly env: ImportMetaEnv;
}
