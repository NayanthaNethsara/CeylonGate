FROM node:22-alpine AS deps
RUN corepack enable
WORKDIR /app
COPY package.json pnpm-lock.yaml pnpm-workspace.yaml ./
RUN pnpm install --frozen-lockfile

FROM node:22-alpine AS builder
RUN corepack enable
WORKDIR /app
COPY --from=deps /app/node_modules ./node_modules
COPY . .
ARG NEXT_PUBLIC_AGENT_B2B_URL=http://localhost:8002
ARG NEXT_PUBLIC_WSO2_BASE_URL=
ARG NEXT_PUBLIC_WSO2_CINNAMON_CLIENT_ID=
ENV NEXT_PUBLIC_AGENT_B2B_URL=$NEXT_PUBLIC_AGENT_B2B_URL
ENV NEXT_PUBLIC_WSO2_BASE_URL=$NEXT_PUBLIC_WSO2_BASE_URL
ENV NEXT_PUBLIC_WSO2_CINNAMON_CLIENT_ID=$NEXT_PUBLIC_WSO2_CINNAMON_CLIENT_ID
ENV NEXT_TELEMETRY_DISABLED=1
RUN pnpm build

FROM node:22-alpine AS runner
WORKDIR /app
ENV NODE_ENV=production
ENV NEXT_TELEMETRY_DISABLED=1
ENV PORT=3001
ENV HOSTNAME=0.0.0.0

COPY --from=builder /app/.next/standalone ./
COPY --from=builder /app/.next/static ./.next/static

EXPOSE 3001

CMD ["node", "server.js"]
