"""Règles métier des dépenses."""
from .models import CategorieDepense

# Catégories proposées à chaque nouvelle entreprise (modifiables ensuite).
CATEGORIES_PAR_DEFAUT = [
    "Loyer",
    "Salaires",
    "Transport",
    "Électricité et eau",
    "Communication (crédit, internet)",
    "Taxes et impôts",
    "Entretien et réparations",
    "Autres",
]


def creer_categories_par_defaut(entreprise):
    """
    Crée les catégories courantes si elles n'existent pas encore.
    Peut être relancée sans risque : nom__iexact évite les doublons (« loyer » = « Loyer »).
    """
    for nom in CATEGORIES_PAR_DEFAUT:
        CategorieDepense.objects.get_or_create(
            entreprise=entreprise, nom__iexact=nom, defaults={"nom": nom}
        )
