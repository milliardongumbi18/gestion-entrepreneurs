from decimal import Decimal

from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Q

from entreprises.models import ModeleEntreprise

# ---------------------------------------------------------------------------
# Les 5 étapes de l'assistant : (titre, champs de texte remplis à cette étape)
# Les futurs formulaires de l'assistant liront cette liste : une seule source de vérité.
# ---------------------------------------------------------------------------
ETAPES = {
    1: ("Présentation", ["description_activite", "porteur_projet"]),
    2: ("Marché", ["clientele_cible", "concurrence"]),
    3: ("Offre", ["produits_services", "prix_positionnement"]),
    4: ("Stratégie", ["strategie_commerciale", "plan_action"]),
    5: ("Prévisions financières", ["hypotheses"]),
}
NOMBRE_ETAPES = len(ETAPES)
ANNEES_PREVISION = 3
CHAMPS_TEXTE = [champ for _, champs in ETAPES.values() for champ in champs]


class StatutBusinessPlan(models.TextChoices):
    BROUILLON = "brouillon", "Brouillon"
    FINALISE = "finalise", "Finalisé"


# ---------------------------------------------------------------------------
# Business plan
# ---------------------------------------------------------------------------

class BusinessPlan(ModeleEntreprise):
    titre = models.CharField("titre", max_length=200, default="Mon business plan")
    statut = models.CharField("statut", max_length=10, choices=StatutBusinessPlan.choices,
                              default=StatutBusinessPlan.BROUILLON)
    # Sauvegarde du brouillon : on reprend l'assistant à l'étape où l'on s'était arrêté.
    etape_courante = models.PositiveSmallIntegerField(
        "étape courante", default=1,
        validators=[MinValueValidator(1), MaxValueValidator(NOMBRE_ETAPES)],
    )
    finalise_le = models.DateTimeField("finalisé le", null=True, blank=True)

    # Étape 1 — Présentation
    description_activite = models.TextField(
        "description de l'activité", blank=True,
        help_text="Que vend votre entreprise ? Depuis quand ? Où êtes-vous installé ?",
    )
    porteur_projet = models.TextField(
        "porteur du projet et équipe", blank=True,
        help_text="Qui dirige l'entreprise ? Quelles compétences et quelle expérience ?",
    )
    # Étape 2 — Marché
    clientele_cible = models.TextField(
        "clientèle cible", blank=True,
        help_text="Qui sont vos clients ? Où sont-ils ? Combien sont-ils environ ?",
    )
    concurrence = models.TextField(
        "concurrence", blank=True,
        help_text="Qui vend la même chose près de chez vous ? Qu'est-ce qui vous distingue ?",
    )
    # Étape 3 — Offre
    produits_services = models.TextField(
        "produits et services", blank=True,
        help_text="Quels produits ou services proposez-vous ? Lesquels se vendent le mieux ?",
    )
    prix_positionnement = models.TextField(
        "prix et positionnement", blank=True,
        help_text="Vos prix sont-ils plus bas, égaux ou plus hauts que la concurrence ? Pourquoi ?",
    )
    # Étape 4 — Stratégie
    strategie_commerciale = models.TextField(
        "stratégie commerciale", blank=True,
        help_text="Comment attirez-vous et fidélisez-vous vos clients ? (bouche-à-oreille, WhatsApp, promotions…)",
    )
    plan_action = models.TextField(
        "plan d'action", blank=True,
        help_text="Quelles actions concrètes pour les 12 prochains mois ?",
    )
    # Étape 5 — Prévisions financières (les chiffres sont dans PrevisionAnnuelle)
    hypotheses = models.TextField(
        "hypothèses des prévisions", blank=True,
        help_text="Sur quoi reposent vos chiffres ? (nouveau point de vente, hausse des prix…)",
    )

    class Meta:
        verbose_name = "business plan"
        verbose_name_plural = "business plans"
        ordering = ["-modifie_le"]
        constraints = [
            models.CheckConstraint(
                condition=Q(etape_courante__gte=1, etape_courante__lte=NOMBRE_ETAPES),
                name="businessplan_etape_valide",
            ),
        ]

    def __str__(self):
        return self.titre

    @staticmethod
    def champs_etape(numero):
        """Noms des champs de texte d'une étape de l'assistant."""
        return ETAPES[numero][1]

    @property
    def progression(self):
        """Pourcentage des sections de texte remplies (0 à 100)."""
        remplis = sum(1 for champ in CHAMPS_TEXTE if getattr(self, champ).strip())
        return round(100 * remplis / len(CHAMPS_TEXTE))


# ---------------------------------------------------------------------------
# Prévision annuelle (années 1 à 3)
# ---------------------------------------------------------------------------

class PrevisionAnnuelle(models.Model):
    """
    Pas de champ entreprise : une prévision appartient à son business plan.
    Montants dans la devise de référence de l'entreprise.
    """

    business_plan = models.ForeignKey(
        BusinessPlan, on_delete=models.CASCADE, related_name="previsions", verbose_name="business plan",
    )
    annee = models.PositiveSmallIntegerField(
        "année", validators=[MinValueValidator(1), MaxValueValidator(ANNEES_PREVISION)],
    )
    chiffre_affaires = models.DecimalField("chiffre d'affaires", max_digits=14, decimal_places=2, default=0,
                                           validators=[MinValueValidator(Decimal("0"))])
    cout_marchandises = models.DecimalField("coût des marchandises vendues", max_digits=14, decimal_places=2,
                                            default=0, validators=[MinValueValidator(Decimal("0"))])
    charges = models.DecimalField("charges (loyer, salaires, transport…)", max_digits=14, decimal_places=2,
                                  default=0, validators=[MinValueValidator(Decimal("0"))])
    investissements = models.DecimalField("investissements", max_digits=14, decimal_places=2, default=0,
                                          validators=[MinValueValidator(Decimal("0"))])

    class Meta:
        verbose_name = "prévision annuelle"
        verbose_name_plural = "prévisions annuelles"
        ordering = ["business_plan", "annee"]
        constraints = [
            models.UniqueConstraint(fields=["business_plan", "annee"], name="prevision_annee_unique_par_plan"),
            models.CheckConstraint(
                condition=Q(annee__gte=1, annee__lte=ANNEES_PREVISION), name="prevision_annee_valide",
            ),
            models.CheckConstraint(
                condition=Q(chiffre_affaires__gte=0, cout_marchandises__gte=0, charges__gte=0, investissements__gte=0),
                name="prevision_montants_positifs",
            ),
        ]

    def __str__(self):
        return f"{self.business_plan} — année {self.annee}"

    @property
    def marge_brute(self):
        return self.chiffre_affaires - self.cout_marchandises

    @property
    def resultat(self):
        """Même règle que le module Gestion : CA − coût des marchandises − charges."""
        return self.chiffre_affaires - self.cout_marchandises - self.charges
