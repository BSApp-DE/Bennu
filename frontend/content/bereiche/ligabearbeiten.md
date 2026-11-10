---
title: 'Liga bearbeiten'
rollen: ['ligaleiter']
---

<script>
	import { Alert } from '@sveltestrap/sveltestrap';
</script>

Auf dieser Seite (erreichbar über [Verwaltung: Ligen](/hilfe/verwaltungligen)) legst du
eine Liga an oder bearbeitest sie.

## Pflichtfelder

- **Ligabezeichnung** — sollte eindeutig sein, um Verwechslungen zu vermeiden
- **Region** — in welcher Region die Liga stattfindet
- **Disziplin**
- **Modus** — Satzsystem (klassische Punktewertung über mehrere Sätze) oder KO-System
  (Turnierbaum mit Setzliste)

<Alert color="warning">
	Der Modus lässt sich nur ändern, solange für die Liga noch keine Veranstaltung existiert
	— sobald die erste angelegt wurde, ist das Feld gesperrt, da eine nachträgliche
	Umstellung bestehende Spielpläne und Tabellen ungültig machen würde.
</Alert>

## Optionale Felder

- **Übergeordnete Liga** — falls diese Liga eine Unterliga einer anderen ist. Als Ligaleiter ist dieses Feld beim **Anlegen Pflicht** (bestehende Ligen ohne übergeordnete Liga kannst du weiter speichern): Du kannst nur Ligen wählen, für die du selbst zuständig bist. Ligen ohne übergeordnete Liga (Wurzel der Liga-Hierarchie) legen nur Admins an.
- **Beschreibung**
- **Logo/Wappen** — Upload, erscheint u.a. in der öffentlichen Ligaübersicht

## Zuständigkeit

- **Verantwortlicher** — der Ligaleiter, der diese Liga verwaltet (nur Admins können ihn
  hier zuweisen/ändern)
- **Co-Ligaleiter** — haben dieselben Rechte wie der Verantwortliche, inklusive aller
  untergeordneten Elemente (Veranstaltungen, Vereine, Mannschaften). Nur Admins können
  Co-Ligaleiter über dieses Formular verwalten.
