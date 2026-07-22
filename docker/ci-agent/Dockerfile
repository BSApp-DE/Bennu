# Vorgebautes Image fuer den OpenCode-Agent-Workflow (.forgejo/workflows/opencode-agent.yml).
# Enthaelt nur die Laufzeit-Toolchain (Node, Python, opencode-ai) - Projekt-Abhaengigkeiten
# (backend/requirements.txt, frontend/package-lock.json) bleiben bewusst NICHT gebacken,
# da sie sich mit dem Projekt aendern; die werden weiterhin je Lauf installiert (mit Cache).
FROM python:3.14-slim

RUN apt-get update && apt-get install -y --no-install-recommends \
      curl \
      ca-certificates \
      gnupg \
      jq \
      git \
    && curl -fsSL https://deb.nodesource.com/setup_24.x | bash - \
    && apt-get install -y --no-install-recommends nodejs \
    && npm install -g opencode-ai@latest \
    && apt-get clean \
    && rm -rf /var/lib/apt/lists/*
