"""Règles métier du business plan."""
from django.db import transaction

from .models import ANNEES_PREVISION, BusinessPlan, PrevisionAnnuelle


@transaction.atomic
def creer_business_plan(entreprise, titre="Mon business plan"):
    """Crée un brouillon avec ses 3 années de prévisions (vides), en une seule transaction."""
    plan = BusinessPlan.objects.create(entreprise=entreprise, titre=titre)
    PrevisionAnnuelle.objects.bulk_create(
        [PrevisionAnnuelle(business_plan=plan, annee=annee) for annee in range(1, ANNEES_PREVISION + 1)]
    )
    return plan
