"""Conversion entre francs congolais et dollars, partagée par les ventes et les dépenses."""
from decimal import ROUND_HALF_UP, Decimal

from .models import Devise

CENTIME = Decimal("0.01")


def convertir(montant, devise_source, devise_cible, taux_usd_cdf):
    """Convertit un montant entre CDF et USD, arrondi au centime (arrondi commercial)."""
    if devise_source == devise_cible:
        resultat = montant
    elif devise_source == Devise.USD:  # USD -> CDF
        resultat = montant * taux_usd_cdf
    else:  # CDF -> USD
        resultat = montant / taux_usd_cdf
    return Decimal(resultat).quantize(CENTIME, rounding=ROUND_HALF_UP)
