# Datenschutz-Checkliste: Telegram-Benachrichtigungen (Issue #216)

Prüfliste, die **vor dem Produktivbetrieb** des Telegram-Kanals abgearbeitet sein muss. Die rechtliche
Bewertung trifft der Verband bzw. sein Datenschutzbeauftragter — diese Liste hält fest, *was* zu klären ist
und *was die App technisch tut*. Ohne `TELEGRAM_BOT_TOKEN` ist der Kanal komplett deaktiviert.

## 1. Was die App verarbeitet (technischer Ist-Stand)

| Datum | Wofür | Wo gespeichert | Löschung |
|---|---|---|---|
| Telegram-Chat-ID | Zustellung | `TelegramAccount` | Abo-Abmeldung im Bot (`/stop`, `/abos`); bei Konto-Verknüpfung mit dem User (`DELETE /api/users/{id}`, Trennen im Profil) |
| Abos (Liga/Verein, Ereignistypen) | öffentliche Hinweise ohne Konto | Abo-Tabelle | wie oben |
| Verknüpfungs-Token | Konto ↔ Chat | nur SHA-256-Hash, 10 min gültig, einmalig | läuft ab / wird verbraucht |
| Zustell-Log (`DeliveryLog`) | Retry, Fehlersuche | DB | **nie** Nachrichteninhalt oder Token |

Nicht gespeichert: Telefonnummer, Telegram-Name/-Username, E-Mail-Adresse oder Klarname bei öffentlichen Abos.

Inhalte an Telegram: nur Hinweistext + Link. **Nie** Betreff, Absender oder Text interner Nachrichten.
Öffentliche Abos senden nur Daten, die ohnehin ohne Login öffentlich sind (Tabelle, Termine).

## 2. Zu klärende Punkte (offen → Verantwortlicher entscheidet)

- [ ] **Rechtsgrundlage** je Verarbeitung festlegen und dokumentieren (öffentliche Abos: Einwilligung durch aktives Starten des Bots nach Datenschutzhinweis, Art. 6 Abs. 1 lit. a DSGVO; Konto-Verknüpfung: Einwilligung bzw. Vertragsdurchführung, Freiwilligkeit — E-Mail bleibt gleichwertiger Kanal).
- [ ] **Telegram als Drittanbieter bewerten:** Telegram Messenger Inc./Telegram FZ-LLC (Sitz außerhalb der EU), Ende-zu-Ende-Verschlüsselung gilt für Bot-Chats nicht. Bewertung durch DSB.
- [ ] **Drittlandtransfer** (Art. 44 ff. DSGVO): Transfermechanismus prüfen/dokumentieren (Angemessenheitsbeschluss, Standardvertragsklauseln, Ausnahme nach Art. 49) und Transfer-Folgenabschätzung festhalten.
- [ ] **Auftragsverarbeitung / Verantwortlichkeit:** klären, ob Telegram eigenständiger Verantwortlicher ist (Annahme: ja, kein AV-Vertrag möglich) und dies in der Erklärung benennen.
- [ ] **Datenschutzerklärung ergänzen** (`DATENSCHUTZ_URL`): Zweck, Datenarten (Chat-ID), Empfänger Telegram, Drittland, Speicherdauer, Widerruf (Abo beenden/Verbindung trennen), Freiwilligkeit.
- [ ] **Verarbeitungsverzeichnis** (Art. 30 DSGVO): neuen Eintrag „Benachrichtigungen per Telegram“ anlegen.
- [ ] **DSFA-Notwendigkeit** (Art. 35) kurz prüfen und das Ergebnis festhalten.
- [ ] **Datenschutzhinweis im UI** (Modal „Per Telegram abonnieren“, Profil-Karte, i18n `telegram_subscribe.*`) mit der Datenschutzerklärung abgleichen.
- [ ] **Löschfristen** festlegen (z. B. inaktive/blockierte Abos nach X Monaten löschen) — aktuell keine automatische Frist; blockierte Chats bleiben pausiert gespeichert.
- [ ] **Betroffenenrechte** (Auskunft/Löschung) für Abos ohne Konto: Chat-ID ist der einzige Schlüssel — Ablauf festlegen (Abmeldung im Bot, Anfrage an Admin).

## 3. Technische Maßnahmen (Soll, im Security-Review zu verifizieren)

- [ ] Webhook nur mit gültigem `X-Telegram-Bot-Api-Secret-Token` (sonst 403); Secret und Bot-Token nur in `.env`.
- [ ] Bot-Token erscheint in keinem Log/keiner Fehlermeldung.
- [ ] Rate-Limits (Webhook 30/min je Chat, Link-Token 5/10 min je User) aktiv.
- [ ] Verknüpfung: Einmal-Token nur als Hash, kein Übernehmen eines Chats, der schon einem anderen Konto gehört (IDOR).
- [ ] Keine Inhalte interner Nachrichten in Telegram-Texten (Tests in `benachrichtigungen/tests`).
- [ ] Security-Review (`/security-check`) durchgeführt und Befunde bewertet.

## 4. Freigabe

| Punkt | Datum | Verantwortlich |
|---|---|---|
| Rechtliche Bewertung abgeschlossen | | |
| Datenschutzerklärung aktualisiert | | |
| Verarbeitungsverzeichnis ergänzt | | |
| Security-Review abgeschlossen | | |
| Freigabe Produktivbetrieb (`TELEGRAM_BOT_TOKEN` in Prod setzen) | | |
