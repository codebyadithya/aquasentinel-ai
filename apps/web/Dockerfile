FROM node:22.23.5-alpine3.24 AS build
WORKDIR /workspace
ARG VITE_MAP_STYLE_URL=https://tiles.openfreemap.org/styles/liberty
ENV VITE_MAP_STYLE_URL=${VITE_MAP_STYLE_URL}
COPY package.json package-lock.json ./
COPY apps/web ./apps/web
RUN npm ci && npm run build --workspace @aquasentinel/web

FROM nginx:1.31.9-alpine3.24
COPY apps/web/nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /workspace/apps/web/dist /usr/share/nginx/html
EXPOSE 80
CMD ["nginx", "-g", "daemon off;"]
