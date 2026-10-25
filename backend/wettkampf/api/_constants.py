"""Statische Spielplan-Templates und Konstanten."""

_SPIELPLAN_8: list[tuple[int, int, int, int]] = [
    (1, 1, 5, 4), (1, 2, 2, 7), (1, 3, 1, 8), (1, 4, 3, 6),
    (2, 1, 3, 5), (2, 2, 8, 4), (2, 3, 7, 1), (2, 4, 6, 2),
    (3, 1, 4, 7), (3, 2, 1, 6), (3, 3, 2, 5), (3, 4, 8, 3),
    (4, 1, 8, 2), (4, 2, 7, 3), (4, 3, 6, 4), (4, 4, 1, 5),
    (5, 1, 7, 6), (5, 2, 5, 8), (5, 3, 3, 2), (5, 4, 4, 1),
    (6, 1, 1, 3), (6, 2, 4, 2), (6, 3, 8, 6), (6, 4, 5, 7),
    (7, 1, 2, 1), (7, 2, 6, 5), (7, 3, 4, 3), (7, 4, 7, 8),
]

_SPIELPLAN_6: list[tuple[int, int, int, int]] = [
    (1, 1, 1, 6), (1, 2, 2, 5), (1, 3, 3, 4),
    (2, 1, 3, 6), (2, 2, 4, 2), (2, 3, 5, 1),
    (3, 1, 2, 6), (3, 2, 3, 1), (3, 3, 4, 5),
    (4, 1, 5, 6), (4, 2, 1, 4), (4, 3, 2, 3),
    (5, 1, 4, 6), (5, 2, 5, 3), (5, 3, 1, 2),
]

_SPIELPLAN_4: list[tuple[int, int, int, int]] = [
    (1, 1, 1, 4), (1, 2, 2, 3),
    (2, 1, 1, 3), (2, 2, 2, 4),
    (3, 1, 1, 2), (3, 2, 3, 4),
    (4, 1, 4, 1), (4, 2, 3, 2),
    (5, 1, 3, 1), (5, 2, 4, 2),
    (6, 1, 2, 1), (6, 2, 4, 3),
]

_SPIELPLAENE: dict[int, list[tuple[int, int, int, int]]] = {
    4: _SPIELPLAN_4,
    6: _SPIELPLAN_6,
    8: _SPIELPLAN_8,
}

_KO_SPIELPLAN_4: list[tuple[int, int, int, int, int, int, int, int, int]] = [
    (1, 1, 1, 4, 3, 4, 0, 0, 0),
    (1, 2, 2, 3, 5, 6, 0, 0, 0),
    # Runde 2 = Bronze-Finale (Verlierer — zuerst gespielt), Runde 3 = Gold-Finale (Gewinner — zuletzt)
    (2, 1, 0, 0, 3, 4, 1, 1, 2),
    (3, 1, 0, 0, 3, 4, 1, 1, 2),
]

_KO_SPIELPLAN_8: list[tuple[int, int, int, int, int, int, int, int, int]] = [
    (1, 1, 1, 8, 1, 2, 0, 0, 0),
    (1, 2, 2, 7, 3, 4, 0, 0, 0),
    (1, 3, 3, 6, 5, 6, 0, 0, 0),
    (1, 4, 4, 5, 7, 8, 0, 0, 0),
    (2, 1, 0, 0, 3, 4, 1, 1, 2),
    (2, 2, 0, 0, 5, 6, 1, 3, 4),
    # Runde 3 = Bronze-Finale (Verlierer — zuerst gespielt), Runde 4 = Gold-Finale (Gewinner — zuletzt)
    (3, 1, 0, 0, 3, 4, 2, 1, 2),
    (4, 1, 0, 0, 3, 4, 2, 1, 2),
]

_KO_SPIELPLAENE: dict[int, list[tuple[int, int, int, int, int, int, int, int, int]]] = {
    4: _KO_SPIELPLAN_4,
    8: _KO_SPIELPLAN_8,
}

# PDFme-Dokumenttypen, die bereits auf die neue Vorlagen-Engine migriert sind (WP2-WP9, #75-#82).
_PDFME_DOKUMENTE: tuple[str, ...] = (
    'rueckennummern', 'lizenzen', 'setzliste', 'bogenkontrollliste', 'meldezettel', 'schusszettel',
    'urkunde', 'mannschaftsschild', 'abrechnung', 'finalbaum', 'aushang',
)
