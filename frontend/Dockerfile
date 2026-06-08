# ============================================================
# 前端 Dockerfile — Vue 3 + Vite
# ============================================================

# ---- 阶段 1: 构建 ----
FROM node:20-alpine AS builder

WORKDIR /app

COPY package.json package-lock.json ./
RUN npm ci

COPY . .

# Vite 构建时需要环境变量，提供默认值即可
ARG VITE_API_BASE_URL=
ARG VITE_AMAP_WEB_KEY=
ARG VITE_AMAP_WEB_JS_KEY=
ENV VITE_API_BASE_URL=${VITE_API_BASE_URL}
ENV VITE_AMAP_WEB_KEY=${VITE_AMAP_WEB_KEY}
ENV VITE_AMAP_WEB_JS_KEY=${VITE_AMAP_WEB_JS_KEY}

RUN npm run build

# ---- 阶段 2: 生产运行 (nginx) ----
FROM nginx:alpine

# 复制构建产物
COPY --from=builder /app/dist /usr/share/nginx/html

# 复制 nginx 配置（处理 SPA 路由 + API 代理）
COPY nginx.conf /etc/nginx/conf.d/default.conf

EXPOSE 80

CMD ["nginx", "-g", "daemon off;"]
