FROM node:22-alpine AS build
RUN corepack enable
WORKDIR /app
COPY package.json pnpm-lock.yaml ./
RUN pnpm install --frozen-lockfile
COPY . .
ARG NEXT_PUBLIC_HOTEL_AGENT_URL=http://localhost:8100
ARG NEXT_PUBLIC_CEYLONGATE_WEB_URL=http://localhost:3000
ENV NEXT_PUBLIC_HOTEL_AGENT_URL=$NEXT_PUBLIC_HOTEL_AGENT_URL
ENV NEXT_PUBLIC_CEYLONGATE_WEB_URL=$NEXT_PUBLIC_CEYLONGATE_WEB_URL
RUN pnpm build

FROM nginx:1.27-alpine
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist /usr/share/nginx/html
EXPOSE 3001
