"""
Management-Command: python manage.py import_altdaten <sql_file> [--dry-run] [--verbose]

Importiert Altdaten aus einem bogenliga.de MariaDB-SQL-Dump in das neue BSApp-Liga-System.
Die 11 Import-Schritte laufen in strikter Reihenfolge, Abhängigkeiten werden aufgelöst und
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
 10. Matches (aus wettkampfdaten-Paaren, sec=0/1)
 11. Passen (Satzsummen-Verteilung auf 3 Schützen × 2 Pfeile)

Idempotent: Nachimport ohne Duplikate via AltdatenMapping und UniqueConstraints.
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
    Match,
    Passe,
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
                col_block = content[block_start + 1: block_end]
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
            full_insert = content[match.start(): match.end() + 2000]
            col_match = re.match(r"INSERT\s+INTO\s+\x60?\w+\x60?\s*\(\s*((?:\x60?\w+\x60?\s*,?\s*)*)\)\s*VALUES",
                                 full_insert, re.IGNORECASE)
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
                liga_rows, saison_rows, mannschaft_rows, schuetze_rows, tables
            )
            return

        # Real import — wrap everything in a transaction
        try:
            with transaction.atomic():
                self._do_import(
                    liga_rows, saison_rows, mannschaft_rows, schuetze_rows, tables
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

    def _do_import(self, liga_rows, saison_rows, mannschaft_rows, schuetze_rows, tables):
        """Execute all 11 import steps in order."""

        # Step 1: Region "WSV"
        self.stdout.write(
            self.style.HTTP_INFO("\n── Schritt 1/11: Region WSV ───────────────────────────────────────────"))
        wsv_region = self._step_region_wsv()

        # Step 2: Disziplinen
        self.stdout.write(
            self.style.HTTP_INFO("\n── Schritt 2/11: Disziplinen ──────────────────────────────────────────"))
        disziplin_recurve, disziplin_compound = self._step_disziplinen()

        # Step 3: Vereine
        self.stdout.write(
            self.style.HTTP_INFO("\n── Schritt 3/11: Vereine ──────────────────────────────────────────────"))
        verein_mapping = self._step_vereine(mannschaft_rows, wsv_region)

        # Step 4: Ligen
        self.stdout.write(
            self.style.HTTP_INFO("\n── Schritt 4/11: Ligen ────────────────────────────────────────────────"))
        liga_mapping = self._step_ligen(liga_rows, wsv_region, disziplin_recurve, disziplin_compound)

        # Step 5: Veranstaltungen
        self.stdout.write(
            self.style.HTTP_INFO("\n── Schritt 5/11: Veranstaltungen ──────────────────────────────────────"))
        veranstaltung_mapping = self._step_veranstaltungen(
            liga_mapping, saison_rows, mannschaft_rows
        )

        # Step 6: Wettkampftage
        self.stdout.write(
            self.style.HTTP_INFO("\n── Schritt 6/11: Wettkampftage ────────────────────────────────────────"))
        wtag_mapping = self._step_wettkampftage(veranstaltung_mapping)

        # Step 7: Mannschaften
        self.stdout.write(
            self.style.HTTP_INFO("\n── Schritt 7/11: Mannschaften ─────────────────────────────────────────"))
        mannschaft_mapping = self._step_mannschaften(
            mannschaft_rows, verein_mapping, veranstaltung_mapping, saison_rows
        )

        # Step 8: Vereinsmitglieder
        self.stdout.write(
            self.style.HTTP_INFO("\n── Schritt 8/11: Vereinsmitglieder ────────────────────────────────────"))
        mitglied_mapping = self._step_vereinsmitglieder(schuetze_rows, verein_mapping, mannschaft_mapping)

        # Step 9: Mannschaftsmitglieder
        self.stdout.write(
            self.style.HTTP_INFO("\n── Schritt 9/11: Mannschaftsmitglieder ─────────────────────────────────"))
        self._step_mannschaftsmitglieder(schuetze_rows, mitglied_mapping, mannschaft_mapping)

        # Step 10: Matches (from wettkampfdaten pairs)
        self.stdout.write(
            self.style.HTTP_INFO("\n── Schritt 10/11: Matches ─────────────────────────────────────────────"))
        created_matches = self._step_matches(tables, wtag_mapping, mannschaft_mapping)

        # Step 11: Passen (distribute set totals)
        self.stdout.write(
            self.style.HTTP_INFO("\n── Schritt 11/11: Passen ──────────────────────────────────────────────"))
        self._step_passen(created_matches)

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
                alt_id = abs(hash(club_name)) % (10 ** 9)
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
            alt_id = abs(hash(club_name)) % (10 ** 9)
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
    # Step 10: Matches (from wettkampfdaten pairs)
    # -----------------------------------------------------------------------

    def _step_matches(self, tables, wtag_mapping, mannschaft_mapping):
        """Import Matches from wettkampfdaten pairs (sec=0/home, sec=1/away).

        Each encounter is stored as two rows with the same (liga_ID, match, saison_ID):
          - sec=0 row: home team in 'mannschaft', away team in 'gegner'
          - sec=1 row: away team in 'mannschaft', home team in 'gegner'

        Within each round group, pairs are identified by:
          home_row['mannschaft'] == away_row['gegner']
          (or equivalently: home_row['gegner'] == away_row['mannschaft'])

        Returns a list of (match, row) tuples for Step 11 (Passen).
        """
        wettkampfdaten_rows = tables.get("wettkampfdaten", [])
        if not wettkampfdaten_rows:
            self.stdout.write(self.style.WARNING("   ⚠ Keine 'wettkampfdaten'-Daten gefunden — überspringe"))
            self.stats["Matches"] = {"created": 0, "skipped": 0}
            return []

        # Group rows by (liga_ID, match, saison_ID)
        groups = defaultdict(list)
        for row in wettkampfdaten_rows:
            key = (row.get("liga_ID"), row.get("match"), row.get("saison_ID"))
            groups[key].append(row)

        created = 0
        skipped = 0
        created_matches = []  # list of (match, row) for Step 11

        # Track processed row IDs to avoid duplicate processing within this run
        processed_ids = set()

        for (liga_id, match_nr, saison_id), rows in sorted(groups.items()):
            # Separate home (sec=0) and away (sec=1) rows
            home_rows = [r for r in rows if r.get("sec") == 0]
            away_rows = [r for r in rows if r.get("sec") == 1]

            # Look up Wettkampftag (once per group)
            wtag = wtag_mapping.get((liga_id, saison_id))
            if wtag is None:
                self.stdout.write(
                    self.style.WARNING(
                        f"   ⚠ Kein Wettkampftag für liga={liga_id} saison={saison_id} — "
                        f"überspringe Runde {match_nr}"
                    )
                )
                skipped += len(rows)
                continue

            # Build lookup: away_rows by their 'mannschaft' (which is the away team's ID)
            away_by_mannschaft = {}
            for a_row in away_rows:
                m_id = a_row.get("mannschaft")
                if m_id is not None:
                    away_by_mannschaft[m_id] = a_row

            # Pair home rows with away rows
            # home.mannschaft = home team → away.gegner should match this
            # home.gegner = away team → away.mannschaft should match this
            pairs = []  # list of (home_row, away_row)
            for h_row in home_rows:
                if h_row.get("id") in processed_ids:
                    continue
                gegner_id = h_row.get("gegner")
                a_row = away_by_mannschaft.get(gegner_id)
                if a_row and a_row.get("id") not in processed_ids:
                    # Verify the reverse mapping: home.mannschaft should match away.gegner
                    if a_row.get("gegner") == h_row.get("mannschaft"):
                        pairs.append((h_row, a_row))
                        processed_ids.add(h_row.get("id"))
                        processed_ids.add(a_row.get("id"))

            if not pairs:
                continue

            # Sort pairs by home mannschaft ID to determine begegnung
            pairs.sort(key=lambda p: p[0].get("mannschaft", 0))

            for begegnung, (home_row, away_row) in enumerate(pairs, start=1):
                # Create home and away Match objects
                for is_home, row, tabelle_name in [
                    (True, home_row, "wettkampfdaten"),
                    (False, away_row, "wettkampfdaten_away"),
                ]:
                    scheibennummer = (2 * begegnung - 1) if is_home else (2 * begegnung)

                    # Look up Mannschaft
                    mannschaft_alt_id = row.get("mannschaft")
                    mannschaft = mannschaft_mapping.get(mannschaft_alt_id)
                    if mannschaft is None:
                        self.stdout.write(
                            self.style.WARNING(
                                f"   ⚠ Keine Mannschaft für alt_id={mannschaft_alt_id} — "
                                f"überspringe Match ({'Heim' if is_home else 'Gast'})"
                            )
                        )
                        skipped += 1
                        continue

                    # Check idempotency via AltdatenMapping
                    alt_id = row.get("id")
                    if AltdatenMapping.objects.filter(
                            import_quelle=self.import_quelle,
                            tabelle=tabelle_name,
                            alt_id=alt_id,
                    ).exists():
                        mapping = AltdatenMapping.objects.get(
                            import_quelle=self.import_quelle,
                            tabelle=tabelle_name,
                            alt_id=alt_id,
                        )
                        match = Match.objects.get(pk=mapping.neu_id)
                        created_matches.append((match, row))
                        skipped += 1
                        self._log_skipped(
                            "Match",
                            f"nr={match_nr} begegnung={begegnung} Scheibe={scheibennummer} "
                            f"({'Heim' if is_home else 'Gast'})"
                        )
                        continue

                    # Create the Match
                    match = Match.objects.create(
                        wettkampftag=wtag,
                        nr=match_nr,
                        begegnung=begegnung,
                        mannschaft=mannschaft,
                        scheibennummer=scheibennummer,
                        satzpunkte=row.get("satzPlus"),
                        matchpunkte=row.get("matchPlus"),
                        strafpunkte_satz1=0,
                        strafpunkte_satz2=0,
                        strafpunkte_satz3=0,
                        strafpunkte_satz4=0,
                        strafpunkte_satz5=0,
                    )
                    created_matches.append((match, row))
                    self._store_mapping(tabelle_name, alt_id, match.pk, "wettkampf.match")
                    created += 1

                    self._log_created(
                        "Match",
                        f"nr={match_nr} begegnung={begegnung} Scheibe={scheibennummer} "
                        f"({'Heim' if is_home else 'Gast'}) — {mannschaft.verein.name}"
                    )

                    if self.verbose and is_home:
                        heim_name = mannschaft.verein.name
                        h_satz = home_row.get("satzPlus", 0)
                        a_satz = away_row.get("satzPlus", 0)
                        away_m = mannschaft_mapping.get(away_row.get("mannschaft"))
                        away_name = away_m.verein.name if away_m else "?"
                        self.stdout.write(
                            f"     Match nr={match_nr} begegnung={begegnung}: "
                            f"{heim_name} vs {away_name} — {h_satz}:{a_satz}"
                        )

        self.stats["Matches"] = {"created": created, "skipped": skipped}
        self.stdout.write(
            self.style.SUCCESS(f"   {created} erstellt, {skipped} übersprungen")
        )
        return created_matches

    # -----------------------------------------------------------------------
    # Step 11: Passen (distribute set totals to individual arrows)
    # -----------------------------------------------------------------------

    @staticmethod
    def _distribute_set(satz_total, match, mannschaftsmitglieder, lfd_nr):
        """Distribute a set total evenly across 3 archers × 2 arrows.

        Args:
            satz_total: sum of all 3 archers' scores for this set (e.g. 54)
            match: the Match object
            mannschaftsmitglieder: list of Mannschaftsmitglied objects for this team
            lfd_nr: sequential pass number (1-5, one per set)
        """
        if satz_total == 0:
            return  # No data for this set — skip

        num_schuetzen = len(mannschaftsmitglieder)
        if num_schuetzen == 0:
            return

        base_per_schuetze = satz_total // num_schuetzen
        remainder = satz_total % num_schuetzen

        for i, mm in enumerate(mannschaftsmitglieder):
            score = base_per_schuetze
            if i < remainder:
                score += 1  # distribute remainder to first archers

            p1 = score // 2
            p2 = score - p1

            Passe.objects.get_or_create(
                match=match,
                mannschaftsmitglied=mm,
                lfd_nr=lfd_nr,
                defaults={
                    "ringzahl_pfeil1": p1,
                    "ringzahl_pfeil2": p2,
                },
            )

    def _step_passen(self, created_matches):
        """Distribute set totals (satz1–satz5) to individual Passe objects."""
        if not created_matches:
            self.stdout.write(self.style.WARNING("   ⚠ Keine Matches — überspringe"))
            self.stats["Passen"] = {"created": 0, "skipped": 0}
            return

        # Pre-load Mannschaftsmitglieder for all mannschaften in these matches
        mannschaft_ids = set(m.match.mannschaft_id for m, _ in created_matches)
        mitglieder_cache = {}
        for mid in mannschaft_ids:
            mitglieder = list(
                Mannschaftsmitglied.objects.filter(mannschaft_id=mid).order_by(
                    "rueckennummer"
                )[:3]
            )
            mitglieder_cache[mid] = mitglieder

        created = 0
        skipped = 0
        skipped_sets = 0

        for match, row in created_matches:
            mannschaft_id = match.mannschaft_id
            mannschaftsmitglieder = mitglieder_cache.get(mannschaft_id, [])

            if not mannschaftsmitglieder:
                self.stdout.write(
                    self.style.WARNING(
                        f"   ⚠ Keine Mannschaftsmitglieder für Match "
                        f"nr={match.nr} begegnung={match.begegnung} — überspringe"
                    )
                )
                continue

            for lfd_nr in range(1, 6):
                satz_key = f"satz{lfd_nr}"
                satz_total = row.get(satz_key, 0)

                # Convert to int if it's a float from SQL parsing
                if satz_total is not None:
                    try:
                        satz_total = int(satz_total)
                    except (ValueError, TypeError):
                        satz_total = 0
                else:
                    satz_total = 0

                if satz_total == 0:
                    skipped_sets += 1
                    continue

                # Check if Passen already exist for this (match, lfd_nr)
                existing_count = Passe.objects.filter(
                    match=match, lfd_nr=lfd_nr
                ).count()
                if existing_count > 0:
                    skipped += existing_count
                    continue

                # Create Passen
                before_count = Passe.objects.filter(match=match, lfd_nr=lfd_nr).count()
                self._distribute_set(satz_total, match, mannschaftsmitglieder, lfd_nr)
                after_count = Passe.objects.filter(match=match, lfd_nr=lfd_nr).count()
                created += after_count - before_count

                if self.verbose:
                    base = satz_total // len(mannschaftsmitglieder) if mannschaftsmitglieder else 0
                    p1 = base // 2
                    p2 = base - p1
                    self.stdout.write(
                        f"     Satz {lfd_nr}: {satz_total} → {p1}+{p2} per Schütze "
                        f"(Match nr={match.nr} b={match.begegnung})"
                    )

        self.stats["Passen"] = {"created": created, "skipped": skipped}
        self.stats["Übersprungene Sets (0)"] = {"created": skipped_sets, "skipped": 0}
        self.stdout.write(
            self.style.SUCCESS(
                f"   {created} erstellt, {skipped} übersprungen, "
                f"{skipped_sets} Sets mit 0 (nicht gespielt)"
            )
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

    def _print_dry_run_stats(self, liga_rows, saison_rows, mannschaft_rows, schuetze_rows, tables):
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

        # --- Wettkampfdaten statistics (Steps 10+11) ---
        wettkampfdaten_rows = tables.get("wettkampfdaten", [])
        # Group into match-pairs
        match_groups = defaultdict(list)
        for row in wettkampfdaten_rows:
            key = (row.get("liga_ID"), row.get("match"), row.get("saison_ID"))
            match_groups[key].append(row)

        match_pairs = 0
        incomplete_pairs = 0
        for key, rows in match_groups.items():
            has_home = any(r.get("sec") == 0 for r in rows)
            has_away = any(r.get("sec") == 1 for r in rows)
            if has_home and has_away:
                match_pairs += 1
            else:
                incomplete_pairs += 1

        # Matches to create = 2 per pair (home + away)
        matches_to_create = match_pairs * 2

        # Passen to create: count non-zero sets per pair
        passen_to_create = 0
        skipped_sets = 0
        for key, rows in match_groups.items():
            has_home = any(r.get("sec") == 0 for r in rows)
            has_away = any(r.get("sec") == 1 for r in rows)
            if not (has_home and has_away):
                continue
            for row in rows:
                for n in range(1, 6):
                    satz_val = row.get(f"satz{n}", 0) or 0
                    try:
                        satz_val = int(satz_val)
                    except (ValueError, TypeError):
                        satz_val = 0
                    if satz_val > 0:
                        # 3 Passen per set (one per archer)
                        passen_to_create += 3
                    else:
                        skipped_sets += 1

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
        self.stdout.write(self.style.SUCCESS("──────────────────────────────────────────"))
        self.stdout.write(self.style.SUCCESS("📊 Wettkampfdaten (Steps 10+11)"))
        self.stdout.write(f"  wettkampfdaten-Zeilen: {len(wettkampfdaten_rows)}")
        self.stdout.write(f"  Match-Paare:           {match_pairs} (unvollständig: {incomplete_pairs})")
        self.stdout.write(f"  Matches zu erstellen:  {matches_to_create} (2 pro Paar)")
        self.stdout.write(f"  Passen zu erstellen:   {passen_to_create} (3 pro Set)")
        self.stdout.write(f"  Sets mit 0 (skip):     {skipped_sets}")
        self.stdout.write(self.style.SUCCESS("══════════════════════════════════════════"))
        self.stdout.write(self.style.WARNING("Dry-Run: Keine Daten in die DB geschrieben."))
