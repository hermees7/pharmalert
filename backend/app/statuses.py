"""Statuts de disponibilité communs à tous les grossistes.

Chaque connecteur traduit les libellés propres au grossiste vers ces statuts,
et conserve le libellé brut dans l'historique.
"""

from enum import StrEnum


class Availability(StrEnum):
    DISPONIBLE = "disponible"            # commandable immédiatement
    STOCK_LIMITE = "stock_limite"        # disponible en quantité limitée
    RUPTURE = "rupture"                  # indisponible (rupture temporaire)
    MANQUE_MAGASIN = "manque_magasin"    # indisponibilité locale / stock agence insuffisant
    NE_SE_FAIT_PLUS = "ne_se_fait_plus"  # arrêt de commercialisation ou déréférencement
    A_CONFIRMER = "a_confirmer"          # statut incertain ou non récupérable (erreur, MFA, etc.)
    NON_REFERENCE = "non_reference"      # absent du catalogue du grossiste


AVAILABLE = {Availability.DISPONIBLE, Availability.STOCK_LIMITE}
UNAVAILABLE = {
    Availability.RUPTURE,
    Availability.MANQUE_MAGASIN,
    Availability.NE_SE_FAIT_PLUS,
    Availability.NON_REFERENCE,
}

LABELS_FR = {
    Availability.DISPONIBLE: "Disponible",
    Availability.STOCK_LIMITE: "Stock limité",
    Availability.RUPTURE: "En rupture",
    Availability.MANQUE_MAGASIN: "Manque magasin",
    Availability.NE_SE_FAIT_PLUS: "Ne se fait plus",
    Availability.A_CONFIRMER: "Disponibilité à confirmer",
    Availability.NON_REFERENCE: "Non référencé",
}


def is_definite(status: Availability | str | None) -> bool:
    """Un statut « à confirmer » n'est jamais une information fiable."""
    return status is not None and Availability(status) != Availability.A_CONFIRMER


def should_notify(previous_definite: Availability | str | None, new: Availability | str) -> bool:
    """Règle d'alerte.

    - Indisponible -> disponible ou stock limité : alerte.
    - Stock limité -> disponible : alerte (le stock redevient pleinement disponible).
    - Aucune alerte tant que le médicament reste disponible.
    - Aucune alerte à la toute première vérification (pas d'état précédent connu).
    - Un statut « à confirmer » ne déclenche jamais d'alerte.
    """
    new = Availability(new)
    if previous_definite is None or new == Availability.A_CONFIRMER:
        return False
    previous = Availability(previous_definite)
    if previous in UNAVAILABLE and new in AVAILABLE:
        return True
    if previous == Availability.STOCK_LIMITE and new == Availability.DISPONIBLE:
        return True
    return False
