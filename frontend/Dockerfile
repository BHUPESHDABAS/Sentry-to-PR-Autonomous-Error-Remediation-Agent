FROM node:20-alpine AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
ARG VITE_SENTRY_API_URL=http://localhost:8000
ARG VITE_SENTRY_ORG=acme
ENV VITE_SENTRY_API_URL=$VITE_SENTRY_API_URL VITE_SENTRY_ORG=$VITE_SENTRY_ORG
RUN npm run build

FROM nginx:1.27-alpine
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist /usr/share/nginx/html
