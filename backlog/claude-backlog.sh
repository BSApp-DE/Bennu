#!/bin/bash

# Prüfen, ob Zenity installiert ist
if ! command -v zenity &> /dev/null; then
    echo "Zenity ist nicht installiert."
    exit 1
fi

# 1. Abfrage des Backlog-Ordners beim Start
BACKLOG_DIR=$(zenity --file-selection --directory --title="Wähle deinen Backlog-Ordner aus")

if [ -z "$BACKLOG_DIR" ]; then
    exit 0
fi

# Funktion: Neues Ticket erstellen
create_ticket() {
    local date_str=$(date +%Y%m%d)
    local random_id=$((RANDOM % 1000))
    local default_id=$(printf "TICKET-%s-%03d" "$date_str" "$random_id")

    local ticket_data=$(zenity --forms --title="Neues Ticket für Claude" \
        --text="Ticket Details eingeben (Mehrzeilige Details können später editiert werden)" \
        --separator="|" \
        --add-entry="Ticket ID (z.B. $default_id)" \
        --add-entry="Titel" \
        --add-combo="Typ" --combo-values="Feature|Bugfix|Refactoring|Task" \
        --add-combo="Priorität" --combo-values="Normal|Hoch|Niedrig" \
        --add-entry="Kurzbeschreibung" \
        --add-entry="Akzeptanzkriterien (Kurz)")

    if [ -n "$ticket_data" ]; then
        local id=$(echo "$ticket_data" | awk -F'|' '{print $1}')
        local title=$(echo "$ticket_data" | awk -F'|' '{print $2}')
        local type=$(echo "$ticket_data" | awk -F'|' '{print $3}')
        local prio=$(echo "$ticket_data" | awk -F'|' '{print $4}')
        local desc=$(echo "$ticket_data" | awk -F'|' '{print $5}')
        local criteria=$(echo "$ticket_data" | awk -F'|' '{print $6}')
        local today=$(date +%Y-%m-%d)

        if [ -z "$id" ]; then id="$default_id"; fi

        local safe_title=$(echo "$title" | tr '[:upper:]' '[:lower:]' | sed -e 's/[^a-z0-9]/-/g' -e 's/-\+/-/g' -e 's/^-//' -e 's/-$//')
        local filename="$BACKLOG_DIR/${id}-${safe_title}.md"

        cat <<EOF > "$filename"
# ${id}: ${title}

**Datum:** ${today}
**Typ:** ${type}
**Priorität:** ${prio}
**Status:** Open

## Beschreibung
${desc}

## Akzeptanzkriterien
${criteria}

---
## Claude's Notizen / Ausführung
*(Claude, bitte dokumentiere hier deine Lösungsansätze und ändere den Status oben auf 'In Progress' und am Ende auf 'Done')*
EOF
        zenity --info --title="Erfolg" --text="Ticket gespeichert unter:\n$filename"
    fi
}

# Funktion: Tickets filtern, anzeigen und verwalten
# Parameter $1: "open" oder "done"
manage_tickets() {
    local filter_type="$1"
    
    shopt -s nullglob
    local files=("$BACKLOG_DIR"/*.md)
    shopt -u nullglob
    
    if [ ${#files[@]} -eq 0 ]; then
        zenity --warning --title="Leer" --text="Keine Markdown-Tickets in\n$BACKLOG_DIR\ngefunden."
        return
    fi

    local file_list=()
    
    # Alle Dateien durchgehen und Status auslesen
    for f in "${files[@]}"; do
        local basename=$(basename "$f")
        
        # Sucht die Zeile mit "**Status:**" und extrahiert den Text dahinter
        local current_status=$(grep -i "\*\*Status:\*\*" "$f" | sed -E 's/.*\*\*Status:\*\* *(.*)/\1/' | tr -d '\r')
        
        if [ -z "$current_status" ]; then
            current_status="Unbekannt"
        fi

        # Prüfen, ob der Status auf "erledigt" hindeutet
        local is_done=false
        if echo "$current_status" | grep -iqE "done|abgeschlossen|closed"; then
            is_done=true
        fi

        # Der entsprechenden Liste hinzufügen
        if [ "$filter_type" == "done" ] && [ "$is_done" = true ]; then
            file_list+=(FALSE "$current_status" "$basename")
        elif [ "$filter_type" == "open" ] && [ "$is_done" = false ]; then
            file_list+=(FALSE "$current_status" "$basename")
        fi
    done

    # Prüfen, ob nach dem Filtern noch Tickets da sind
    if [ ${#file_list[@]} -eq 0 ]; then
        if [ "$filter_type" == "open" ]; then
            zenity --info --title="Alles erledigt" --text="Keine offenen Tickets gefunden! 🎉"
        else
            zenity --info --title="Leer" --text="Noch keine abgeschlossenen Tickets vorhanden."
        fi
        return
    fi

    local menu_title="Offene Tickets verwalten"
    if [ "$filter_type" == "done" ]; then
        menu_title="Abgeschlossene Tickets ansehen"
    fi

    # HIER IST DER FIX: --print-column=3 hinzugefügt
    local selected_file=$(zenity --list --radiolist --title="$menu_title" \
        --text="Wähle ein Ticket:" \
        --print-column=3 \
        --column="Wahl" --column="Status" --column="Dateiname" \
        "${file_list[@]}" --width=700 --height=400)

    if [ -n "$selected_file" ]; then
        local full_path="$BACKLOG_DIR/$selected_file"
        
        # Editor öffnen (immer möglich)
        zenity --text-info --title="Ticket Editor: $selected_file" --filename="$full_path" --editable --width=800 --height=600 > "${full_path}.tmp"
        
        if [ $? -eq 0 ]; then
             mv "${full_path}.tmp" "$full_path"
        else
             rm "${full_path}.tmp"
        fi

        # Den Claude-Prompt kopieren wir in der Regel nur für offene Tickets
        if [ "$filter_type" == "open" ]; then
            local prompt="Bitte schau dir das Ticket unter dem Pfad $full_path an und setze die Anforderungen um. Aktualisiere den Status in der Datei und dokumentiere deine Arbeit im Notizen-Bereich."
            
            zenity --entry --title="Claude Code Prompt" \
                --text="Kopiere diesen Prompt und füge ihn in Claude Code ein:" \
                --entry-text="$prompt" --width=700
        fi
    fi
}

# Hauptmenü-Schleife
while true; do
    ACTION=$(zenity --list --title="Claude Backlog Manager" \
        --text="Aktueller Backlog:\n$BACKLOG_DIR\n\nWas möchtest du tun?" \
        --column="Aktion" \
        "Neues Ticket erstellen" \
        "Offene Tickets verwalten" \
        "Abgeschlossene Tickets ansehen" \
        "Beenden" --width=450 --height=320)

    case "$ACTION" in
        "Neues Ticket erstellen")
            create_ticket
            ;;
        "Offene Tickets verwalten")
            manage_tickets "open"
            ;;
        "Abgeschlossene Tickets ansehen")
            manage_tickets "done"
            ;;
        *)
            exit 0
            ;;
    esac
done
