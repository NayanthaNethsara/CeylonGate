/// <reference types="vite/client" />

interface ImportMetaEnv {
  readonly NEXT_PUBLIC_GOV_MCP_GATEWAY_URL?: string;
  readonly NEXT_PUBLIC_AGENTS_GOV_URL?: string;
  readonly NEXT_PUBLIC_WSO2_BASE_URL?: string;
  readonly NEXT_PUBLIC_WSO2_CEYLONGATE_CLIENT_ID?: string;
}

interface ImportMeta {
  readonly env: ImportMetaEnv;
}
