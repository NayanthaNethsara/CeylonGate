FROM node:22-alpine AS build
RUN corepack enable
WORKDIR /app
COPY package.json pnpm-lock.yaml ./
RUN pnpm install --frozen-lockfile
COPY . .
ARG NEXT_PUBLIC_AGENT_B2B_URL=http://localhost:8002
ARG NEXT_PUBLIC_WSO2_BASE_URL=
ARG NEXT_PUBLIC_WSO2_CINNAMON_CLIENT_ID=
ENV NEXT_PUBLIC_AGENT_B2B_URL=$NEXT_PUBLIC_AGENT_B2B_URL
ENV NEXT_PUBLIC_WSO2_BASE_URL=$NEXT_PUBLIC_WSO2_BASE_URL
ENV NEXT_PUBLIC_WSO2_CINNAMON_CLIENT_ID=$NEXT_PUBLIC_WSO2_CINNAMON_CLIENT_ID
RUN pnpm build

FROM nginx:1.27-alpine
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist /usr/share/nginx/html
EXPOSE 3001
