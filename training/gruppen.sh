#!/usr/bin/env bash
# Steuerung der Schulungs-Instanzen (eine pro Gruppe) auf dem Trainer-Rechner.
# Getestet für Ubuntu 26.04 mit Docker Engine + Compose-Plugin (`docker compose`).
#
#   ./training/gruppen.sh start [ANZAHL]      Image bauen, ANZAHL Gruppen starten (Default 4)
#   ./training/gruppen.sh reset UEBUNG [N]    Gruppe N (oder alle) auf den Zustand VOR Übung UEBUNG setzen
#                                             (UEBUNG = 1 bis 8 oder 4b)
#   ./training/gruppen.sh status              laufende Gruppen + URLs
#   ./training/gruppen.sh logins              Zugangsdaten zum Austeilen
#   ./training/gruppen.sh stop                alle Gruppen stoppen und entfernen
#
# Gruppe N läuft als Compose-Projekt `gruppeN` auf Port BASIS_PORT+N (Default 8000+N, also
# 8001, 8002, …). Voraussetzung: `.env` im Repo-Root mit SECRET_KEY und TRAINING_PASSWORD
# (siehe .env.example und docker-compose.training.yml).

set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
COMPOSE_FILE="${REPO_ROOT}/docker-compose.training.yml"
BASIS_PORT="${BASIS_PORT:-8000}"
MAX_GRUPPEN=9   # Port-Schema BASIS_PORT+N; mehr als eine Ziffer wäre unübersichtlich

compose() {
    local gruppe="$1"
    shift
    docker compose -p "gruppe${gruppe}" -f "${COMPOSE_FILE}" "$@"
}

fehler() {
    echo "Fehler: $*" >&2
    exit 1
}

pruefe_voraussetzungen() {
    command -v docker >/dev/null 2>&1 || fehler "docker ist nicht installiert."
    docker compose version >/dev/null 2>&1 || fehler "Docker Compose-Plugin fehlt (docker compose)."
    command -v curl >/dev/null 2>&1 || fehler "curl ist nicht installiert (sudo apt install curl)."
    [[ -f "${REPO_ROOT}/.env" ]] || fehler ".env fehlt im Repo-Root (SECRET_KEY und TRAINING_PASSWORD setzen)."
}

# Alle derzeit laufenden Gruppen-Nummern (aus den Compose-Projektnamen gruppe1..gruppe9)
laufende_gruppen() {
    local n
    for n in $(seq 1 "${MAX_GRUPPEN}"); do
        if [[ -n "$(compose "${n}" ps -q 2>/dev/null)" ]]; then
            echo "${n}"
        fi
    done
}

ip_adresse() {
    hostname -I 2>/dev/null | awk '{print $1}' || true
}

cmd_start() {
    local anzahl="${1:-4}"
    [[ "${anzahl}" =~ ^[1-9]$ ]] || fehler "ANZAHL muss eine Zahl von 1 bis ${MAX_GRUPPEN} sein."
    pruefe_voraussetzungen

    echo "→ Baue Image (einmalig, gemeinsam für alle Gruppen)…"
    PORT="${BASIS_PORT}" compose 1 build

    local n
    for n in $(seq 1 "${anzahl}"); do
        echo "→ Starte Gruppe ${n} auf Port $((BASIS_PORT + n))…"
        PORT=$((BASIS_PORT + n)) TRAINING_INSTANCE_NAME="Gruppe ${n}" \
            compose "${n}" up -d --no-build
    done

    echo
    echo "Warte, bis die Instanzen antworten…"
    for n in $(seq 1 "${anzahl}"); do
        warte_auf_instanz "${n}"
    done

    echo
    cmd_status
    echo "Tipp: Zustand für Übung 1 herstellen mit  $0 reset 1"
}

warte_auf_instanz() {
    local n="$1" versuche=0
    until curl -fsS -o /dev/null "http://localhost:$((BASIS_PORT + n))/api/config" 2>/dev/null; do
        versuche=$((versuche + 1))
        if [[ "${versuche}" -gt 60 ]]; then
            fehler "Gruppe ${n} antwortet nicht (Logs: docker compose -p gruppe${n} logs app)."
        fi
        sleep 2
    done
    echo "  Gruppe ${n} bereit."
}

reset_gruppe() {
    local uebung="$1" n="$2"
    echo "→ Gruppe ${n}: Ausgangszustand vor Übung ${uebung}…"
    compose "${n}" exec -T app python manage.py seed_training_uebung "${uebung}" | tail -1
}

cmd_reset() {
    local uebung="${1:-}" gruppe="${2:-}"
    [[ "${uebung}" =~ ^([1-8]|4b)$ ]] || fehler "Aufruf: $0 reset UEBUNG(1-8 oder 4b) [GRUPPE]"
    pruefe_voraussetzungen

    if [[ -n "${gruppe}" ]]; then
        [[ "${gruppe}" =~ ^[1-9]$ ]] || fehler "GRUPPE muss eine Zahl von 1 bis ${MAX_GRUPPEN} sein."
        reset_gruppe "${uebung}" "${gruppe}"
        return
    fi

    local n gefunden=0
    for n in $(laufende_gruppen); do
        gefunden=1
        reset_gruppe "${uebung}" "${n}"
    done
    [[ "${gefunden}" -eq 1 ]] || fehler "Keine laufende Gruppe gefunden — zuerst: $0 start"
}

cmd_status() {
    pruefe_voraussetzungen
    local ip n gefunden=0
    ip="$(ip_adresse)"
    for n in $(laufende_gruppen); do
        gefunden=1
        echo "Gruppe ${n}:  http://${ip:-localhost}:$((BASIS_PORT + n))"
    done
    [[ "${gefunden}" -eq 1 ]] || echo "Keine Gruppe läuft."
}

cmd_logins() {
    [[ -f "${REPO_ROOT}/.env" ]] || fehler ".env fehlt im Repo-Root."
    local passwort
    passwort="$(grep -E '^TRAINING_PASSWORD=' "${REPO_ROOT}/.env" | head -n1 | cut -d= -f2- | tr -d "\"'" || true)"
    [[ -n "${passwort}" ]] || fehler "TRAINING_PASSWORD steht nicht in .env."
    cat <<EOF
Zugangsdaten (gleich in allen Gruppen):

  Rolle          Benutzername           Passwort
  Ligaleiter     training_ligaleiter    ${passwort}
  Sportleiter    training_sportleiter   ${passwort}
  Ausrichter     training_ausrichter    ${passwort}

Die Adressen der Gruppen zeigt:  $0 status
EOF
}

cmd_stop() {
    pruefe_voraussetzungen
    local n gefunden=0
    for n in $(laufende_gruppen); do
        gefunden=1
        echo "→ Stoppe Gruppe ${n}…"
        compose "${n}" down
    done
    [[ "${gefunden}" -eq 1 ]] && echo "Alle Gruppen gestoppt." || echo "Keine Gruppe lief."
}

case "${1:-}" in
    start)  shift; cmd_start "$@" ;;
    reset)  shift; cmd_reset "$@" ;;
    status) cmd_status ;;
    logins) cmd_logins ;;
    stop)   cmd_stop ;;
    *)
        sed -n '2,14p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'
        exit 1
        ;;
esac
