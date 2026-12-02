"""Codes d'identification des médicaments : CIP7, CIP13, EAN-13, GTIN (DataMatrix).

En France, le code EAN-13 imprimé sur une boîte de médicament est le CIP13
(préfixe 3400). Le DataMatrix GS1 contient un GTIN-14 = « 0 » + CIP13.
"""

import re
from dataclasses import dataclass


def ean13_check_digit(first12: str) -> int:
    total = sum(int(d) * (3 if i % 2 else 1) for i, d in enumerate(first12))
    return (10 - total % 10) % 10


def is_valid_ean13(code: str) -> bool:
    return bool(re.fullmatch(r"\d{13}", code)) and ean13_check_digit(code[:12]) == int(code[12])


@dataclass(frozen=True)
class ParsedCode:
    kind: str  # "cip13" | "cip7"
    value: str


def parse_identifier(raw: str) -> ParsedCode | None:
    """Reconnaît un CIP7, un CIP13/EAN-13, un GTIN-14 ou une chaîne GS1 issue d'un DataMatrix.

    Renvoie None si la saisie ne ressemble pas à un code (recherche par nom).
    """
    text = raw.strip().replace(" ", "")
    # Chaîne GS1 d'un DataMatrix : (01)GTIN14... ou 01GTIN14...
    gs1 = re.match(r"^(?:\(01\)|01)(\d{14})", text)
    if gs1:
        text = gs1.group(1)
    if re.fullmatch(r"\d{14}", text) and text.startswith("0"):
        text = text[1:]
    if re.fullmatch(r"\d{13}", text):
        return ParsedCode("cip13", text) if is_valid_ean13(text) else None
    if re.fullmatch(r"\d{7}", text):
        return ParsedCode("cip7", text)
    return None


def looks_like_code(raw: str) -> bool:
    return bool(re.fullmatch(r"[\d\s()]{7,}", raw.strip()))
