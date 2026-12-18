# syntax=docker/dockerfile:1@sha256:572cebbc2b15e6f84c077742952674889cb63cd5e9b80abdffcbe587b6f19183
FROM python:3.12-slim-bookworm@sha256:44cf1793efa7c7a476bb0f2cff81443f4a072c90c1cb127e2924933daa3e8c64 AS python-base
FROM node:24-bookworm-slim@sha256:115c0283a4266dd3efe6c0cd3841738842d8fd66fb8b4fd2eebbaee2ff7d27b8 AS node-base
FROM docker:29-cli@sha256:cc8dfc3346c62e18fef4a763004e6a4a09edbe23c2796b5a531bc416fea27439 AS docker-cli

FROM python-base AS app-base
RUN apt-get update && apt-get install -y --no-install-recommends git openssh-client \
    && rm -rf /var/lib/apt/lists/* \
    && useradd --uid 1000 --create-home office \
    && install -d -o office -g office -m 0700 /data /home/office/.codex /home/office/.ssh \
    && install -d -o office -g root -m 0770 /exchange
ENV HOME=/home/office PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
WORKDIR /app

FROM app-base AS app
COPY *.py ./
COPY web/ web/
COPY tools/ tools/
USER 1000:1000

FROM node-base AS codex-cli
ARG CODEX_VERSION=0.179.0
RUN npm install --global "@openai/codex@${CODEX_VERSION}"

FROM app-base AS worker
RUN apt-get update && apt-get install -y --no-install-recommends bubblewrap \
    && rm -rf /var/lib/apt/lists/*
COPY --from=codex-cli /usr/local/bin/node /usr/local/bin/node
COPY --from=codex-cli /usr/local/lib/node_modules/@openai /usr/local/lib/node_modules/@openai
RUN ln -s /usr/local/lib/node_modules/@openai/codex/bin/codex.js /usr/local/bin/codex
COPY *.py ./
COPY tools/ tools/
USER 1000:1000

FROM app AS runner
USER root
COPY --from=docker-cli /usr/local/bin/docker /usr/local/bin/docker
CMD ["python", "job_runner.py"]

FROM app AS tests
COPY --from=node-base /usr/local/bin/node /usr/local/bin/node
COPY tests/ tests/
CMD ["sh", "-ec", "node --check web/app.js && python -m unittest discover -s tests -v"]

FROM app-base AS roving-source
USER 1000:1000
ARG ROVING_REVISION=19e70dc631e43365a7718e40c66987a2fcf64e78
RUN git init /tmp/roving \
    && git -C /tmp/roving fetch --depth 1 https://github.com/atlassian-labs/roving-office.git "${ROVING_REVISION}" \
    && mkdir /tmp/source \
    && git -C /tmp/roving archive --output=/tmp/roving.tar FETCH_HEAD \
    && tar -xf /tmp/roving.tar -C /tmp/source

FROM node-base AS roving
WORKDIR /opt/roving
COPY --from=roving-source /tmp/source/ ./
COPY deploy/roving-entrypoint.sh /opt/start-roving
COPY deploy/initialize-roving.mjs /opt/initialize-roving.mjs
RUN install -d -o node -g node -m 0700 /home/node/.roving-office
ENV HOME=/home/node HOST=0.0.0.0 ROVING_OFFICE_STATE_DIR=/home/node/.roving-office/state
USER 1000:1000
CMD ["sh", "/opt/start-roving"]

FROM app-base AS browser
RUN apt-get update && apt-get install -y --no-install-recommends chromium libatomic1 \
    && rm -rf /var/lib/apt/lists/* \
    && pip install --no-cache-dir playwright==1.66.0
COPY *.py ./
COPY web/ web/
COPY tools/ tools/
USER 1000:1000
CMD ["timeout", "75s", "python", "tools/browser_smoke.py"]
