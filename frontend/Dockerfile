# Production frontend image (Next.js standalone). Development uses
# Dockerfile.dev. Build:
#   docker build --build-arg NEXT_PUBLIC_API_URL=https://sojip.com/api/v1 ./frontend
#
# NEXT_PUBLIC_* values are compiled INTO the JavaScript at build time. Setting
# NEXT_PUBLIC_API_URL only when the container runs (as in development) does
# nothing here: without the build argument, every visitor's browser would call
# http://localhost:8020.

FROM node:20-alpine AS deps
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci

FROM node:20-alpine AS build
WORKDIR /app
ARG NEXT_PUBLIC_API_URL
ENV NEXT_PUBLIC_API_URL=${NEXT_PUBLIC_API_URL} \
    NEXT_TELEMETRY_DISABLED=1
COPY --from=deps /app/node_modules ./node_modules
COPY . .
RUN test -n "$NEXT_PUBLIC_API_URL" || (echo "ERROR: pass --build-arg NEXT_PUBLIC_API_URL=https://<your-domain>/api/v1" && exit 1)
RUN npm run build

FROM node:20-alpine AS run
WORKDIR /app
ENV NODE_ENV=production \
    NEXT_TELEMETRY_DISABLED=1 \
    HOSTNAME=0.0.0.0 \
    PORT=3000
RUN addgroup -S -g 10001 app && adduser -S -u 10001 -G app app
COPY --from=build --chown=app:app /app/.next/standalone ./
COPY --from=build --chown=app:app /app/.next/static ./.next/static
USER app
EXPOSE 3000
HEALTHCHECK --interval=15s --timeout=5s --start-period=20s --retries=5 \
  CMD wget -q -O /dev/null http://127.0.0.1:3000/ || exit 1
CMD ["node", "server.js"]
