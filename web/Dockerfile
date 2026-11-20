FROM node:24-bookworm-slim@sha256:dc26ae92c9fb15cf6b1d63e20f0944b2efe0f115b20e00be48fb23fceb061c54
WORKDIR /workspace/web
COPY web/package.json web/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY web/index.html web/tsconfig.json web/vite.config.ts web/playwright.config.ts ./
COPY web/src ./src
COPY web/tests ./tests
EXPOSE 5173
CMD ["npm", "run", "dev", "--", "--host", "0.0.0.0"]
