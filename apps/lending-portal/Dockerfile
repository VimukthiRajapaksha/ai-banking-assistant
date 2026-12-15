# syntax=docker/dockerfile:1
# Production image: the built app, served by server.mjs. Settings are in
# config.js (see config.js.example): fixed at build time with PORTAL_CONFIG (a WSO2
# Developer Platform web application mounts no environment), or served by server.mjs
# from run-time VITE_* variables where the platform passes them.
FROM node:22-alpine AS build
WORKDIR /app
COPY package.json package-lock.json .npmrc ./
RUN npm ci
COPY . .
# The path the app is served under: the root by default, as on a WSO2
# Developer Platform web app, which has a host of its own. Behind a shared host
# (a service, reached at /<component>-<endpoint>), build with
# --build-arg BASE_PATH=/<component>-<endpoint>.
ARG BASE_PATH=
ENV BASE_PATH=$BASE_PATH
# The settings, as one JSON object of VITE_* keys (config.js.example), for a
# platform that passes no environment to the container: a WSO2 Developer
# Platform web-application component mounts none, so they are fixed at build
# time instead (--build-arg PORTAL_CONFIG='{"VITE_AUTH__BASE_URL": ...}').
# Written to public/config.js before the build, so the compressed copies are
# made from it. Unset, config.js stays empty and VITE_* variables at run time
# still win, as above.
#
# The platform tags the image by commit, not by build: rebuilding the same
# commit with a changed PORTAL_CONFIG pushes the same tag, the release names the
# same image, and nothing redeploys. Change the setting, then build a new commit.
ARG PORTAL_CONFIG=
RUN if [ -n "$PORTAL_CONFIG" ]; then \
      node -e 'const c = JSON.parse(process.env.PORTAL_CONFIG); \
        if (typeof c !== "object" || c === null || Array.isArray(c)) throw new Error("PORTAL_CONFIG must be a JSON object"); \
        require("fs").writeFileSync("public/config.js", `window.configs = ${JSON.stringify(c, null, 2)};\n`);'; \
    fi
RUN npm run build

FROM node:22-alpine
WORKDIR /app
ARG BASE_PATH=
ENV NODE_ENV=production PORT=18080 BASE_PATH=$BASE_PATH
COPY --from=build /app/dist ./dist
COPY server.mjs csp.mjs ./
# Numeric, in 10000-20000: the WSO2 Developer Platform requires a non-root user
# in that range, and Kubernetes can only verify runAsNonRoot from a numeric UID.
#
# The base image's npm, corepack and yarn go: the container only runs node, and
# they carry their own dependencies (cross-spawn among them) that the
# platform's image scan fails on, though nothing here ever runs them.
RUN adduser --disabled-password --gecos "" --home /nonexistent \
      --shell /sbin/nologin --no-create-home --uid 10014 apex \
 && rm -rf /usr/local/lib/node_modules /opt/yarn-* \
      /usr/local/bin/npm /usr/local/bin/npx /usr/local/bin/corepack \
      /usr/local/bin/yarn /usr/local/bin/yarnpkg
USER 10014
EXPOSE 18080
CMD ["node", "server.mjs"]
