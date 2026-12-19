FROM node:22-bookworm
RUN apt-get update && apt-get install -y --no-install-recommends \
      bubblewrap python3 python3-venv git ca-certificates curl iproute2 procps strace jq \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /opt/mxc
COPY package.json ./
RUN npm install --no-audit --no-fund && ls -la node_modules/@microsoft/mxc-sdk/bin/x64/
RUN npm install -g @anthropic-ai/claude-code --no-audit --no-fund && claude --version
