"""
Management-Command: python manage.py import_altdaten <sql_file> [--dry-run] [--verbose]

Importiert Altdaten aus einem bogenliga.de MariaDB-SQL-Dump in das neue BSApp-Liga-System.
Die 9 Import-Schritte laufen in strikter Reihenfolge, Abhängigkeiten werden aufgelöst und
der Import ist über das AltdatenMapping-Modell idempotent.

Schritte:
  1. Region „WSV"
  2. Disziplinen (Recurve, Compound)
  3. Vereine (extrahiert aus mannschaft.name)
  4. Ligen (aus liga-Tabelle)
  5. Veranstaltungen (Liga × Saison)
  6. Wettkampftage (1 pro Veranstaltung)
  7. Mannschaften (aus mannschaft-Tabelle)
  8. Vereinsmitglieder (aus schuetze-Tabelle)
  9. Mannschaftsmitglieder (Verknüpfung schuetze → mannschaft)

Idempotent: Nachimport ohne Duplikate via AltdatenMapping.
"""

import os
import re
from collections import defaultdict
from datetime import date

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from vereinsverwaltung.models import Region, Verein, Vereinsmitglied
from wettkampf.models import (
    AltdatenMapping,
    Disziplin,
    Liga,
    Mannschaft,
    Mannschaftsmitglied,
    Veranstaltung,
    Wettkampftag,
)

User = get_user_model()

# ---------------------------------------------------------------------------
# SQL Parser
# ---------------------------------------------------------------------------

# Regex to find CREATE TABLE statements and INSERT INTO statements
# Note: \x60 is used instead of literal backtick to avoid raw-string ambiguity
_RE_STMT_START = re.compile(
    r"(?:CREATE\s+TABLE|INSERT\s+INTO)\s+\x60?(\w+)\x60?",
    re.IGNORECASE,
)
_RE_COLUMN = re.compile(r"\x60(\w+)\x60\s+\w+", re.IGNORECASE)
_RE_INSERT_COLS = re.compile(
    r"INSERT\s+INTO\s+\x60?\w+\x60?\s*\(\s*((?:\x60?\w+\x60?\s*,?\s*)*)\)\s*VALUES",
    re.IGNORECASE,
)
_RE_INSERT_NC = re.compile(
    r"INSERT\s+INTO\s+\x60?(\w+)\x60?\s*VALUES",
    re.IGNORECASE,
)


def _find_paren_blocks(text, start_pos=0):
    """Find all parenthesized blocks at the top level.

    Scans from start_pos, counting nested parentheses.
    Yields (start_idx, end_idx) for each top-level (...) block.
    """
    depth = 0
    block_start = -1
    in_string = False
    escape_next = False

    for i in range(start_pos, len(text)):
        ch = text[i]

        if escape_next:
            escape_next = False
            continue

        if ch == "\\":
            escape_next = True
            continue

        if ch == "'" and not in_string:
            in_string = True
            continue
        if ch == "'" and in_string:
            if i + 1 < len(text) and text[i + 1] == "'":
                # escaped quote ''
                continue
            in_string = False
            continue

        if in_string:
            continue

        if ch == "(":
            if depth == 0:
                block_start = i
            depth += 1
        elif ch == ")":
            depth -= 1
            if depth == 0 and block_start >= 0:
                yield (block_start, i)
                block_start = -1


def _parse_sql_dump(filepath):
    """Parse a MariaDB SQL dump and return dict: table_name → list of row dicts.

    Handles:
      - Backtick-quoted identifiers
      - Multi-line INSERT statements
      - Multiple VALUES tuples per INSERT
      - MariaDB /*!...*/ conditional comments (stripped)
      - Escaped strings ('O\\'Brien', 'can''t')
    """
    with open(filepath, "r", encoding="utf-8", errors="replace") as f:
        content = f.read()

    # Remove MariaDB conditional comments /*!...*/
    content = re.sub(r"/\*!.*?\*/", "", content, flags=re.DOTALL)
    # Remove line comments that start with -- or #
    content = re.sub(r"^\s*(?:--|#).*$", "", content, flags=re.MULTILINE)
    # Remove standalone /* ... */ block comments
    content = re.sub(r"/\*.*?\*/", "", content, flags=re.DOTALL)

    tables = {}
    columns = {}

    # Phase 1: extract column definitions from CREATE TABLE
    # Use a character-level scanner to find CREATE TABLE ... (cols) ENGINE=...
    for match in re.finditer(r"CREATE\s+TABLE\s+\x60?(\w+)\x60?", content, re.IGNORECASE):
        table_name = match.group(1)
        pos = match.end()

        # Find the opening paren
        while pos < len(content) and content[pos] != "(":
            pos += 1

        if pos < len(content):
            # Find matching closing paren
            for block_start, block_end in _find_paren_blocks(content, pos):
                col_block = content[block_start + 1 : block_end]
                cols = _RE_COLUMN.findall(col_block)
                if cols:
                    columns[table_name] = cols
                break  # First paren block is the column list

    # Phase 2: extract rows from INSERT INTO statements
    # Find each INSERT INTO statement and parse its VALUES block
    _extract_inserts(content, columns, tables)

    return tables


def _extract_inserts(content, columns, tables):
    """Find and parse all INSERT INTO ... VALUES ... statements.

    Uses a two-pass approach:
    1. If INSERT has column list: extract from the VALUES block
    2. If INSERT has no column list: use columns from CREATE TABLE
    """
    pos = 0
    while True:
        # Find next INSERT INTO statement
        m_cols = _RE_INSERT_COLS.search(content, pos)
        m_nc = _RE_INSERT_NC.search(content, pos)

        # Determine which match comes first
        match = None
        has_cols = False
        if m_cols and (not m_nc or m_cols.start() <= m_nc.start()):
            match = m_cols
            has_cols = True
        elif m_nc:
            match = m_nc
            has_cols = False
        else:
            break  # No more INSERTs

        table_name = match.group(1)
        pos = match.end()

        # Get column names
        if has_cols:
            # Column list is in the regex match (before VALUES)
            full_insert = content[match.start() : match.end() + 2000]
            col_match = re.match(r"INSERT\s+INTO\s+\x60?\w+\x60?\s*\(\s*((?:\x60?\w+\x60?\s*,?\s*)*)\)\s*VALUES", full_insert, re.IGNORECASE)
            if col_match:
                col_names = [c.strip().strip("\x60") for c in col_match.group(1).split(",")]
            else:
                col_names = columns.get(table_name, [])
        else:
            col_names = columns.get(table_name, [])

        if not col_names:
            continue

        # Find the VALUES block by scanning for opening paren
        values_start = pos
        while values_start < len(content) and content[values_start] != "(":
            values_start += 1

        if values_start >= len(content):
            continue

        # Collect all value tuples: (v1),(v2),...;
        # Find where this INSERT ends (the closing ;)
        # Strategy: scan parens until we hit a semicolon outside parens
        tuples = _extract_value_tuples(content, values_start)
        for tup_str in tuples:
            vals = _parse_value_tuple(tup_str)
            if len(vals) == len(col_names):
                row = dict(zip(col_names, vals))
                tables.setdefault(table_name, []).append(row)

        # Advance past the closing semicolon
        # Find the last ) before  ;
        semicolon = content.find(";", values_start)
        if semicolon > 0:
            pos = semicolon + 1


def _extract_value_tuples(content, start_pos):
    """Extract all value tuples from VALUES (...) starting at start_pos.

    Returns a list of tuple strings (without wrapping parens).
    Handles both single-line and multi-line values blocks.
    """
    tuples = []
    depth = 0
    in_string = False
    escape_next = False
    current = ""
    i = start_pos

    while i < len(content):
        ch = content[i]

        if escape_next:
            current += ch
            escape_next = False
            i += 1
            continue

        if ch == "\\":
            current += ch
            escape_next = True
            i += 1
            continue

        if ch == "'" and not in_string:
            in_string = True
            current += ch
            i += 1
            continue

        if ch == "'" and in_string:
            current += ch
            if i + 1 < len(content) and content[i + 1] == "'":
                current += "'"
                i += 2
                continue
            in_string = False
            i += 1
            continue

        if in_string:
            current += ch
            i += 1
            continue

        if ch == "(":
            depth += 1
            if depth == 1:
                current = ""
                i += 1
                continue
        elif ch == ")":
            depth -= 1
            if depth == 0:
                tuples.append(current.strip())
                current = ""
                i += 1
                # Continue to check for more tuples (e.g. ),(...)
                continue

        if depth > 0:
            current += ch
        elif ch == ";":
            # End of INSERT statement
            break

        i += 1

    return tuples


def _parse_value_tuple(tup_str):
    """Parse a comma-separated tuple like: 1,'O\\'Brien',NULL,2.5  into a list of Python values."""
    values = []
    current = ""
    in_string = False
    escape_next = False
    i = 0

    while i < len(tup_str):
        ch = tup_str[i]

        if escape_next:
            current += ch
            escape_next = False
            i += 1
            continue

        if ch == "\\":
            current += ch
            escape_next = True
            i += 1
            continue

        if ch == "'" and not in_string:
            in_string = True
            i += 1
            continue

        if ch == "'" and in_string:
            # Check for escaped quote ''
            if i + 1 < len(tup_str) and tup_str[i + 1] == "'":
                current += "'"
                i += 2
                continue
            in_string = False
            values.append(_sql_value_to_python(current, is_string=True))
            current = ""
            i += 1
            continue

        if in_string:
            current += ch
            i += 1
            continue

        if ch == "," and not in_string:
            if current.strip():
                values.append(_sql_value_to_python(current.strip(), is_string=False))
            current = ""
            i += 1
            continue

        current += ch
        i += 1

    # Last value
    if current.strip() or values:
        last = current.strip()
        if last:
            values.append(_sql_value_to_python(last, is_string=False))

    return values


def _sql_value_to_python(val, is_string=False):
    """Convert a SQL literal to a Python value."""
    if is_string:
        return val
    if val.upper() == "NULL":
        return None
    # Try integer
    try:
        return int(val)
    except (ValueError, TypeError):
        pass
    # Try float
    try:
        return float(val)
    except (ValueError, TypeError):
        pass
    # Fallback: return as string (e.g. '0x...' literals)
    return val


# ---------------------------------------------------------------------------
# Club name extraction
# ---------------------------------------------------------------------------

def _extract_club_name(mannschaft_name):
    """Extract club name from a mannschaft name like 'NBAV Neuenstadt 1'.

    Heuristic: strip trailing digits (the team number) and trim whitespace.
    Handles names like:
      - 'SV Mietraching '       (trailing space)
      - 'SGi Welzheim 1'        (team number)
      - 'SG Biberach 2'         (team number)
    """
    name = mannschaft_name.strip()
    # Remove trailing number (with optional preceding space)
    name = re.sub(r"\s+\d+$", "", name)
    return name.strip()


def _generate_identifier(club_name, existing_identifiers):
    """Generate a unique Verein.identifier (max 20 chars) from a club name.

    Strategy:
      1. Take up to the first 3 words, take first 1-3 chars of each → acronym
      2. If still too short/duplicate, use first 15 chars of name + 3-digit counter
      3. Ensure ≤20 chars and uniqueness
    """
    name = club_name.strip()
    # Try acronym first
    words = name.split()
    if len(words) >= 2:
        # Take first char of each word, uppercase
        acronym = "".join(w[0].upper() for w in words if w[0].isalpha())
        if acronym and acronym not in existing_identifiers:
            return acronym[:20]

    # Fallback: use truncated name
    base = re.sub(r"[^a-zA-Z0-9]", "", name)[:15].upper()
    if not base:
        base = "ALT"

    # Append counter if needed
    counter = 1
    while True:
        candidate = f"{base}{counter}"
        if candidate not in existing_identifiers:
            return candidate[:20]
        counter += 1
        if counter > 999:
            # Shouldn't happen, but safe-guard
            import secrets
            return f"{base}{secrets.token_hex(2).upper()}"[:20]


# ---------------------------------------------------------------------------
# Management Command
# ---------------------------------------------------------------------------


class Command(BaseCommand):
    help = (
        "Importiert Altdaten aus einem bogenliga.de MariaDB-SQL-Dump. "
        "Idempotent via AltdatenMapping — Nachimport ohne Duplikate."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "sql_file",
            help="Pfad zur SQL-Dump-Datei des Altsystems (MariaDB)",
        )
        parser.add_argument(
            "--dry-run",
            action="store_true",
            default=False,
            help="Nur Parsen und Statistiken ausgeben, keine DB-Schreibvorgänge",
        )
        parser.add_argument(
            "--verbose",
            action="store_true",
            default=False,
            help="Detaillierte Ausgabe: jedes erstellte/übersprungene Objekt einzeln loggen",
        )
        parser.add_argument(
            "--import-quelle",
            default=None,
            help="Bezeichner der Import-Quelle für AltdatenMapping (default: SQL-Dateiname)",
        )

    def handle(self, *args, **options):
        sql_file = options["sql_file"]
        dry_run = options["dry_run"]
        verbose = options["verbose"]
        import_quelle = options["import_quelle"] or os.path.basename(sql_file)

        if not os.path.isfile(sql_file):
            raise CommandError(f"SQL-Datei nicht gefunden: {sql_file}")

        self.import_quelle = import_quelle
        self.dry_run = dry_run
        self.verbose = verbose
        self.stats = defaultdict(lambda: {"created": 0, "skipped": 0})

        # Parse SQL dump into in-memory structures
        self.stdout.write(f"📄 Parse SQL-Dump: {sql_file}")
        tables = _parse_sql_dump(sql_file)
        self.stdout.write(
            self.style.SUCCESS(
                f"   Geparst: {sum(len(v) for v in tables.values())} Zeilen in {len(tables)} Tabellen"
            )
        )

        for tname, rows in sorted(tables.items()):
            self.stdout.write(f"     {tname}: {len(rows)} Zeilen")

        # Extract relevant tables
        liga_rows = tables.get("liga", [])
        saison_rows = tables.get("saison", [])
        mannschaft_rows = tables.get("mannschaft", [])
        schuetze_rows = tables.get("schuetze", [])

        if not liga_rows:
            self.stdout.write(self.style.WARNING("⚠ Keine 'liga'-Daten gefunden — Abbruch."))
            return
        if not saison_rows:
            self.stdout.write(self.style.WARNING("⚠ Keine 'saison'-Daten gefunden — Abbruch."))
            return
        if not mannschaft_rows:
            self.stdout.write(self.style.WARNING("⚠ Keine 'mannschaft'-Daten gefunden — Abbruch."))
            return

        # Dry-run: print statistics only
        if dry_run:
            self._print_dry_run_stats(
                liga_rows, saison_rows, mannschaft_rows, schuetze_rows
            )
            return

        # Real import — wrap everything in a transaction
        try:
            with transaction.atomic():
                self._do_import(
                    liga_rows, saison_rows, mannschaft_rows, schuetze_rows
                )
        except Exception as e:
            self.stdout.write(self.style.ERROR(f"\n❌ Fehler beim Import — Rollback: {e}"))
            raise CommandError(f"Import fehlgeschlagen: {e}") from e

        # Final summary
        self.stdout.write(self.style.SUCCESS("\n══════════════════════════════════════════"))
        self.stdout.write(self.style.SUCCESS("✅ Import abgeschlossen"))
        self.stdout.write(self.style.SUCCESS("══════════════════════════════════════════"))
        for step, s in self.stats.items():
            self.stdout.write(
                f"  {step}: {s['created']} neu erstellt, {s['skipped']} übersprungen"
            )

    # -----------------------------------------------------------------------
    # Import pipeline
    # -----------------------------------------------------------------------

    def _do_import(self, liga_rows, saison_rows, mannschaft_rows, schuetze_rows):
        """Execute all 9 import steps in order."""

        # Step 1: Region "WSV"
        self.stdout.write(self.style.HTTP_INFO("\n── Schritt 1/9: Region WSV ───────────────────────────────────────────"))
        wsv_region = self._step_region_wsv()

        # Step 2: Disziplinen
        self.stdout.write(self.style.HTTP_INFO("\n── Schritt 2/9: Disziplinen ──────────────────────────────────────────"))
        disziplin_recurve, disziplin_compound = self._step_disziplinen()

        # Step 3: Vereine
        self.stdout.write(self.style.HTTP_INFO("\n── Schritt 3/9: Vereine ──────────────────────────────────────────────"))
        verein_mapping = self._step_vereine(mannschaft_rows, wsv_region)

        # Step 4: Ligen
        self.stdout.write(self.style.HTTP_INFO("\n── Schritt 4/9: Ligen ────────────────────────────────────────────────"))
        liga_mapping = self._step_ligen(liga_rows, wsv_region, disziplin_recurve, disziplin_compound)

        # Step 5: Veranstaltungen
        self.stdout.write(self.style.HTTP_INFO("\n── Schritt 5/9: Veranstaltungen ──────────────────────────────────────"))
        veranstaltung_mapping = self._step_veranstaltungen(
            liga_mapping, saison_rows, mannschaft_rows
        )

        # Step 6: Wettkampftage
        self.stdout.write(self.style.HTTP_INFO("\n── Schritt 6/9: Wettkampftage ────────────────────────────────────────"))
        wtag_mapping = self._step_wettkampftage(veranstaltung_mapping)

        # Step 7: Mannschaften
        self.stdout.write(self.style.HTTP_INFO("\n── Schritt 7/9: Mannschaften ─────────────────────────────────────────"))
        mannschaft_mapping = self._step_mannschaften(
            mannschaft_rows, verein_mapping, veranstaltung_mapping, saison_rows
        )

        # Step 8: Vereinsmitglieder
        self.stdout.write(self.style.HTTP_INFO("\n── Schritt 8/9: Vereinsmitglieder ────────────────────────────────────"))
        mitglied_mapping = self._step_vereinsmitglieder(schuetze_rows, verein_mapping, mannschaft_mapping)

        # Step 9: Mannschaftsmitglieder
        self.stdout.write(self.style.HTTP_INFO("\n── Schritt 9/9: Mannschaftsmitglieder ─────────────────────────────────"))
        self._step_mannschaftsmitglieder(schuetze_rows, mitglied_mapping, mannschaft_mapping)

    # -----------------------------------------------------------------------
    # Step implementations
    # -----------------------------------------------------------------------

    def _step_region_wsv(self):
        """Ensure WSV region exists."""
        region, created = Region.objects.get_or_create(
            region_kuerzel="WSV",
            defaults={
                "region_name": "WSV",
                "region_typ": "Landesverband",
                "region_uebergeordnet": None,
            },
        )
        if created:
            self._log_created("Region", "WSV")
        else:
            self._log_skipped("Region", "WSV")

        # Store mapping
        self._store_mapping("region", 0, region.pk, "vereinsverwaltung.region")
        return region

    def _step_disziplinen(self):
        """Ensure Recurve and Compound disciplines exist."""
        recurve, created = Disziplin.objects.get_or_create(name="Recurve")
        self._log_created("Disziplin", "Recurve") if created else self._log_skipped("Disziplin", "Recurve")

        compound, created = Disziplin.objects.get_or_create(name="Compound")
        self._log_created("Disziplin", "Compound") if created else self._log_skipped("Disziplin", "Compound")

        return recurve, compound

    def _step_vereine(self, mannschaft_rows, wsv_region):
        """Extract unique club names from mannschaft.name and create Verein entries."""
        # Collect unique club names
        club_names = set()
        for row in mannschaft_rows:
            name = row.get("name", "")
            if name:
                club_name = _extract_club_name(name)
                if club_name:
                    club_names.add(club_name)

        self.stdout.write(f"   {len(club_names)} eindeutige Vereinsnamen extrahiert")

        # Get existing identifiers
        existing_identifiers = set(Verein.objects.values_list("identifier", flat=True))

        verein_mapping = {}  # club_name → Verein instance
        created = 0
        skipped = 0

        for club_name in sorted(club_names):
            # Check if Verein already exists by name
            verein = Verein.objects.filter(name=club_name).first()
            if verein:
                verein_mapping[club_name] = verein
                skipped += 1
                self._log_skipped("Verein", club_name)
                # Store mapping for idempotency (use hash of name as alt_id)
                alt_id = abs(hash(club_name)) % (10**9)
                self._store_mapping("verein", alt_id, verein.pk, "vereinsverwaltung.verein")
                continue

            # Create new Verein
            identifier = _generate_identifier(club_name, existing_identifiers)
            verein = Verein.objects.create(
                name=club_name,
                identifier=identifier,
                region=wsv_region,
                website="",
                description="",
            )
            existing_identifiers.add(identifier)
            verein_mapping[club_name] = verein
            created += 1
            self._log_created("Verein", f"{club_name} (id={identifier})")

            # Store mapping (use hash of name as alt_id)
            alt_id = abs(hash(club_name)) % (10**9)
            self._store_mapping("verein", alt_id, verein.pk, "vereinsverwaltung.verein")

        self.stats["Vereine"] = {"created": created, "skipped": skipped}
        self.stdout.write(
            self.style.SUCCESS(
                f"   {created} erstellt, "
                f"{skipped} bestehend"
            )
        )
        return verein_mapping

    def _step_ligen(self, liga_rows, wsv_region, disziplin_recurve, disziplin_compound):
        """Import Ligen from liga table."""
        existing_recurve_ids = set(
            AltdatenMapping.objects.filter(
                import_quelle=self.import_quelle,
                tabelle="liga",
                neu_typ="wettkampf.liga",
            ).values_list("alt_id", flat=True)
        )

        liga_mapping = {}  # alt_id → Liga instance
        created = 0
        skipped = 0

        for row in liga_rows:
            alt_id = row.get("id")
            if alt_id is None:
                continue

            # Check for existing mapping
            if alt_id in existing_recurve_ids:
                # Already imported — find the Liga
                mapping = AltdatenMapping.objects.get(
                    import_quelle=self.import_quelle, tabelle="liga", alt_id=alt_id
                )
                liga = Liga.objects.get(pk=mapping.neu_id)
                liga_mapping[alt_id] = liga
                skipped += 1
                if self.verbose:
                    self._log_skipped("Liga", f"{row.get('name', '?')} (alt_id={alt_id})")
                continue

            # Detect discipline
            name = row.get("name", "")
            if "comp" in name.lower():
                disziplin = disziplin_compound
            else:
                disziplin = disziplin_recurve

            # Get subdom and id_nextLiga for description
            subdom = row.get("subdom", "")
            id_next = row.get("id_nextLiga", "")

            liga = Liga.objects.create(
                name=name,
                region=wsv_region,
                disziplin=disziplin,
                uebergeordnete_liga=None,
                verantwortlicher=None,
                beschreibung=(
                    f"Altsystem-Liga (Subdomain: {subdom}, "
                    f"Aufstiegsziel: Liga-ID {id_next})"
                ),
                modus=Liga.Modus.SATZSYSTEM,
            )
            liga_mapping[alt_id] = liga
            self._store_mapping("liga", alt_id, liga.pk, "wettkampf.liga")
            created += 1
            self._log_created("Liga", f"{name} (alt_id={alt_id})")

        self.stats["Ligen"] = {"created": created, "skipped": skipped}
        self.stdout.write(
            self.style.SUCCESS(f"   {created} erstellt, {skipped} übersprungen")
        )
        return liga_mapping

    def _step_veranstaltungen(self, liga_mapping, saison_rows, mannschaft_rows):
        """Create Veranstaltungen for each Liga × Saison combination that has teams."""
        # Build a set of (liga_id, saison_id) combos that have mannschaften
        active_combos = set()
        for row in mannschaft_rows:
            liga_id = row.get("ligaID")
            saison_id = row.get("saisonID")
            if liga_id is not None and saison_id is not None:
                active_combos.add((liga_id, saison_id))

        # Get a fallback staff user for ligaleiter
        ligaleiter = User.objects.filter(is_staff=True).first()
        if not ligaleiter:
            self.stdout.write(self.style.WARNING("   ⚠ Kein Staff-User gefunden — nutze ersten User"))
            ligaleiter = User.objects.first()

        # Parse saison name → sportjahr
        saison_map = {}
        for row in saison_rows:
            sid = row.get("id")
            name = row.get("name", "")
            # Parse "2024 - 2025" → 2024
            match = re.search(r"(\d{4})", name)
            if match:
                sportjahr = int(match.group(1))
                saison_map[sid] = {"name": name, "sportjahr": sportjahr}

        created = 0
        skipped = 0
        veranstaltung_mapping = {}  # composite key → Veranstaltung

        for liga_id, saison_id in sorted(active_combos):
            if liga_id not in liga_mapping:
                self.stdout.write(
                    self.style.WARNING(f"   ⚠ Unbekannte liga_ID={liga_id} — überspringe")
                )
                continue
            if saison_id not in saison_map:
                self.stdout.write(
                    self.style.WARNING(f"   ⚠ Unbekannte saison_ID={saison_id} — überspringe")
                )
                continue

            saison_info = saison_map[saison_id]
            sportjahr = saison_info["sportjahr"]
            saison_name = saison_info["name"]

            # Composite alt_id for mapping: liga_id * 100 + saison_id
            composite_alt_id = liga_id * 100 + saison_id

            # Check existing mapping
            if AltdatenMapping.objects.filter(
                import_quelle=self.import_quelle,
                tabelle="veranstaltung",
                alt_id=composite_alt_id,
            ).exists():
                mapping = AltdatenMapping.objects.get(
                    import_quelle=self.import_quelle,
                    tabelle="veranstaltung",
                    alt_id=composite_alt_id,
                )
                v = Veranstaltung.objects.get(pk=mapping.neu_id)
                veranstaltung_mapping[(liga_id, saison_id)] = v
                skipped += 1
                if self.verbose:
                    self._log_skipped("Veranstaltung", f"{v.name}")
                continue

            liga = liga_mapping[liga_id]
            v = Veranstaltung.objects.create(
                name=f"{liga.name} {saison_name}",
                sportjahr=sportjahr,
                liga=liga,
                ligaleiter=ligaleiter,
                meldedeadline=date(sportjahr, 9, 1),
                groesse=8,
                phase=Veranstaltung.Phase.ABGESCHLOSSEN,
            )
            veranstaltung_mapping[(liga_id, saison_id)] = v
            self._store_mapping("veranstaltung", composite_alt_id, v.pk, "wettkampf.veranstaltung")
            created += 1
            self._log_created("Veranstaltung", f"{v.name}")

        self.stats["Veranstaltungen"] = {"created": created, "skipped": skipped}
        self.stdout.write(
            self.style.SUCCESS(f"   {created} erstellt, {skipped} übersprungen")
        )
        return veranstaltung_mapping

    def _step_wettkampftage(self, veranstaltung_mapping):
        """Create one Wettkampftag per Veranstaltung."""
        created = 0
        skipped = 0
        wtag_mapping = {}  # veranstaltung key → Wettkampftag

        for (liga_id, saison_id), veranstaltung in veranstaltung_mapping.items():
            composite_alt_id = liga_id * 100 + saison_id

            # Check existing mapping
            if AltdatenMapping.objects.filter(
                import_quelle=self.import_quelle,
                tabelle="wettkampftag",
                alt_id=composite_alt_id,
            ).exists():
                mapping = AltdatenMapping.objects.get(
                    import_quelle=self.import_quelle,
                    tabelle="wettkampftag",
                    alt_id=composite_alt_id,
                )
                wt = Wettkampftag.objects.get(pk=mapping.neu_id)
                wtag_mapping[(liga_id, saison_id)] = wt
                skipped += 1
                if self.verbose:
                    self._log_skipped("Wettkampftag", f"{wt} (Veranstaltung={veranstaltung.name})")
                continue

            sportjahr = veranstaltung.sportjahr
            wt = Wettkampftag.objects.create(
                veranstaltung=veranstaltung,
                tag=1,
                datum=date(sportjahr, 11, 1),
                ortsname="Historisch (Altsystem)",
                strasse="",
                plz="",
                ortsinfo="",
                beginn="",
                ausrichter=None,
            )
            wtag_mapping[(liga_id, saison_id)] = wt
            self._store_mapping("wettkampftag", composite_alt_id, wt.pk, "wettkampf.wettkampftag")
            created += 1
            self._log_created("Wettkampftag", f"{wt} (Veranstaltung={veranstaltung.name})")

        self.stats["Wettkampftage"] = {"created": created, "skipped": skipped}
        self.stdout.write(
            self.style.SUCCESS(f"   {created} erstellt, {skipped} übersprungen")
        )
        return wtag_mapping

    def _step_mannschaften(self, mannschaft_rows, verein_mapping, veranstaltung_mapping, saison_rows):
        """Create Mannschaften from mannschaft table."""
        # Build saison lookup for sportjahr
        saison_sportjahr = {}
        for row in saison_rows:
            sid = row.get("id")
            name = row.get("name", "")
            match = re.search(r"(\d{4})", name)
            if match:
                saison_sportjahr[sid] = {"name": name, "sportjahr": int(match.group(1))}

        created = 0
        skipped = 0
        mannschaft_mapping = {}  # alt_id → Mannschaft

        # Track nummer per (verein, sportjahr) for auto-numbering
        nummer_counter = defaultdict(int)

        for row in mannschaft_rows:
            alt_id = row.get("id")
            if alt_id is None:
                continue

            # Check existing mapping
            if AltdatenMapping.objects.filter(
                import_quelle=self.import_quelle,
                tabelle="mannschaft",
                alt_id=alt_id,
            ).exists():
                mapping = AltdatenMapping.objects.get(
                    import_quelle=self.import_quelle,
                    tabelle="mannschaft",
                    alt_id=alt_id,
                )
                m = Mannschaft.objects.get(pk=mapping.neu_id)
                mannschaft_mapping[alt_id] = m
                skipped += 1
                if self.verbose:
                    self._log_skipped("Mannschaft", f"{m.verein.name} #{m.nummer} (alt_id={alt_id})")
                continue

            # Extract club name and find Verein
            name = row.get("name", "")
            club_name = _extract_club_name(name)
            verein = verein_mapping.get(club_name)
            if not verein:
                self.stdout.write(
                    self.style.WARNING(
                        f"   ⚠ Kein Verein für '{club_name}' (aus '{name}') — überspringe"
                    )
                )
                continue

            # Find Veranstaltung
            liga_id = row.get("ligaID")
            saison_id = row.get("saisonID")
            if liga_id is None or saison_id is None:
                self.stdout.write(
                    self.style.WARNING(f"   ⚠ Fehlende ligaID/saisonID für mannschaft {alt_id}")
                )
                continue

            veranstaltung = veranstaltung_mapping.get((liga_id, saison_id))
            if not veranstaltung:
                self.stdout.write(
                    self.style.WARNING(
                        f"   ⚠ Keine Veranstaltung für liga={liga_id} saison={saison_id} — überspringe"
                    )
                )
                continue

            # Determine sportjahr
            saison_info = saison_sportjahr.get(saison_id, {})
            sportjahr = saison_info.get("sportjahr", veranstaltung.sportjahr)

            # Auto-number: increment per Verein + Sportjahr
            key = (verein.pk, sportjahr)
            nummer_counter[key] += 1
            nummer = nummer_counter[key]

            m = Mannschaft.objects.create(
                verein=verein,
                sportjahr=sportjahr,
                nummer=nummer,
                veranstaltung=veranstaltung,
            )
            mannschaft_mapping[alt_id] = m
            self._store_mapping("mannschaft", alt_id, m.pk, "wettkampf.mannschaft")
            created += 1
            self._log_created("Mannschaft", f"{verein.name} #{nummer} (alt_id={alt_id})")

        self.stats["Mannschaften"] = {"created": created, "skipped": skipped}
        self.stdout.write(
            self.style.SUCCESS(f"   {created} erstellt, {skipped} übersprungen")
        )
        return mannschaft_mapping

    def _step_vereinsmitglieder(self, schuetze_rows, verein_mapping, mannschaft_mapping):
        """Create Vereinsmitglieder from schuetze table."""
        # Build lookup: mannschaft alt_id → verein
        mannschaft_verein = {}
        for alt_id, mannschaft in mannschaft_mapping.items():
            mannschaft_verein[alt_id] = mannschaft.verein

        # Track existing Vereinsmitglieder for dedup (name + verein)
        # Pre-load all existing mitglieder into a lookup
        existing_cache = {}
        for vm in Vereinsmitglied.objects.select_related("verein").all():
            key = (vm.vorname.lower(), vm.nachname.lower(), vm.verein_id)
            existing_cache[key] = vm

        created = 0
        skipped = 0
        mitglied_mapping = {}  # alt_id → Vereinsmitglied

        for row in schuetze_rows:
            alt_id = row.get("id")
            if alt_id is None:
                continue

            # Check existing mapping
            if AltdatenMapping.objects.filter(
                import_quelle=self.import_quelle,
                tabelle="schuetze",
                alt_id=alt_id,
            ).exists():
                mapping = AltdatenMapping.objects.get(
                    import_quelle=self.import_quelle,
                    tabelle="schuetze",
                    alt_id=alt_id,
                )
                vm = Vereinsmitglied.objects.get(pk=mapping.neu_id)
                mitglied_mapping[alt_id] = vm
                skipped += 1
                continue

            # Parse name: "Nachname, Vorname"
            name_raw = row.get("name", "")
            parts = name_raw.split(",", 1)
            if len(parts) == 2:
                nachname = parts[0].strip()
                vorname = parts[1].strip()
            else:
                nachname = name_raw.strip()
                vorname = ""

            # Find Verein via mannschaft
            mannschaft_alt_id = row.get("mannschaftID")
            verein = None
            if mannschaft_alt_id and mannschaft_alt_id in mannschaft_verein:
                verein = mannschaft_verein[mannschaft_alt_id]
            else:
                # Fallback: try any verein (won't be perfect)
                self.stdout.write(
                    self.style.WARNING(
                        f"   ⚠ Kein Verein für Schütze {alt_id} ({vorname} {nachname}) — überspringe"
                    )
                )
                continue

            # Check if same name already exists in this Verein
            cache_key = (vorname.lower(), nachname.lower(), verein.pk)
            if cache_key in existing_cache:
                mitglied_mapping[alt_id] = existing_cache[cache_key]
                skipped += 1
                if self.verbose:
                    self._log_skipped("Vereinsmitglied", f"{vorname} {nachname} (bereits in {verein.name})")
                continue

            # Create new Vereinsmitglied
            vm = Vereinsmitglied.objects.create(
                vorname=vorname,
                nachname=nachname,
                geburtsdatum=date(1900, 1, 1),
                nationalitaet="DE",
                mitgliedsnummer=f"ALT-{alt_id}",
                verein=verein,
                beitrittsdatum=date(1900, 1, 1),
            )
            existing_cache[cache_key] = vm
            mitglied_mapping[alt_id] = vm
            self._store_mapping("schuetze", alt_id, vm.pk, "vereinsverwaltung.vereinsmitglied")
            created += 1
            self._log_created("Vereinsmitglied", f"{vorname} {nachname} ({verein.name})")

        self.stats["Vereinsmitglieder"] = {"created": created, "skipped": skipped}
        self.stdout.write(
            self.style.SUCCESS(f"   {created} erstellt, {skipped} übersprungen")
        )
        return mitglied_mapping

    def _step_mannschaftsmitglieder(self, schuetze_rows, mitglied_mapping, mannschaft_mapping):
        """Create Mannschaftsmitglieder linking schuetze to mannschaft."""
        created = 0
        skipped = 0

        # Track existing combinations to avoid duplicates within this run
        seen = set()

        # Pre-load existing combinations
        existing_pairs = set(
            Mannschaftsmitglied.objects.values_list("mannschaft_id", "vereinsmitglied_id")
        )

        for row in schuetze_rows:
            schuetze_id = row.get("id")
            mannschaft_alt_id = row.get("mannschaftID")
            if schuetze_id is None or mannschaft_alt_id is None:
                continue

            vereinsmitglied = mitglied_mapping.get(schuetze_id)
            mannschaft = mannschaft_mapping.get(mannschaft_alt_id)
            if not vereinsmitglied or not mannschaft:
                continue

            pair = (mannschaft.pk, vereinsmitglied.pk)
            if pair in existing_pairs or pair in seen:
                skipped += 1
                continue

            # Create the link
            rueckennummer = row.get("rueckNR")
            if rueckennummer is not None:
                try:
                    rueckennummer = int(rueckennummer)
                except (ValueError, TypeError):
                    rueckennummer = None

            Mannschaftsmitglied.objects.create(
                mannschaft=mannschaft,
                vereinsmitglied=vereinsmitglied,
                rueckennummer=rueckennummer,
            )
            seen.add(pair)
            created += 1

        self.stats["Mannschaftsmitglieder"] = {"created": created, "skipped": skipped}
        self.stdout.write(
            self.style.SUCCESS(f"   {created} erstellt, {skipped} übersprungen")
        )

    # -----------------------------------------------------------------------
    # Helpers
    # -----------------------------------------------------------------------

    def _store_mapping(self, tabelle, alt_id, neu_id, neu_typ):
        """Store an AltdatenMapping for idempotency tracking."""
        if self.dry_run:
            return
        AltdatenMapping.objects.get_or_create(
            import_quelle=self.import_quelle,
            tabelle=tabelle,
            alt_id=alt_id,
            defaults={"neu_id": neu_id, "neu_typ": neu_typ},
        )

    def _log_created(self, typ, name):
        if self.verbose:
            self.stdout.write(f"   + {typ}: {name}")

    def _log_skipped(self, typ, name):
        if self.verbose:
            self.stdout.write(f"   → {typ}: {name} (übersprungen)")

    def _print_dry_run_stats(self, liga_rows, saison_rows, mannschaft_rows, schuetze_rows):
        """Print statistics in dry-run mode without touching the database."""
        # Count unique clubs
        club_names = set()
        for row in mannschaft_rows:
            name = row.get("name", "")
            if name:
                cn = _extract_club_name(name)
                if cn:
                    club_names.add(cn)

        # Count existing clubs
        existing_clubs = set(Verein.objects.filter(name__in=club_names).values_list("name", flat=True))
        new_clubs = club_names - existing_clubs

        # Count league × saison combos with teams
        active_combos = set()
        for row in mannschaft_rows:
            liga_id = row.get("ligaID")
            saison_id = row.get("saisonID")
            if liga_id is not None and saison_id is not None:
                active_combos.add((liga_id, saison_id))

        # Parse saison sportjahre
        saison_set = set()
        for row in saison_rows:
            name = row.get("name", "")
            match = re.search(r"(\d{4})", name)
            if match:
                saison_set.add(match.group(0))

        # Count disciplines
        comp_count = sum(1 for row in liga_rows if "comp" in row.get("name", "").lower())
        recurve_count = len(liga_rows) - comp_count

        self.stdout.write(self.style.SUCCESS("\n══════════════════════════════════════════"))
        self.stdout.write(self.style.SUCCESS("📊 DRY-RUN Statistik"))
        self.stdout.write(self.style.SUCCESS("══════════════════════════════════════════"))
        self.stdout.write(f"  Saisons:             {len(saison_rows)} (Jahre: {', '.join(sorted(saison_set))})")
        self.stdout.write(f"  Ligen:               {len(liga_rows)} (Recurve: {recurve_count}, Compound: {comp_count})")
        self.stdout.write(f"  Mannschaften:        {len(mannschaft_rows)}")
        self.stdout.write(f"  Schützen:            {len(schuetze_rows)}")
        self.stdout.write(f"  Veranstaltungen:     {len(active_combos)} Liga×Saison-Kombinationen (mit Teams)")
        self.stdout.write(f"  Wettkampftage:       {len(active_combos)} (1 pro Veranstaltung)")
        self.stdout.write(f"  Vereine (gesamt):    {len(club_names)}")
        self.stdout.write(f"    → Neu anzulegen:   {len(new_clubs)}")
        self.stdout.write(f"    → Bereits da:      {len(existing_clubs)}")
        self.stdout.write(f"  Vereinsmitglieder:   {len(schuetze_rows)} (max, vor Deduplizierung)")
        self.stdout.write(self.style.SUCCESS("══════════════════════════════════════════"))
        self.stdout.write(self.style.WARNING("Dry-Run: Keine Daten in die DB geschrieben."))
