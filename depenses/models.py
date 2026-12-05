from decimal import Decimal

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import F, Q
from django.db.models.functions import Lower
from django.utils import timezone

from entreprises.devises import convertir
from entreprises.models import Devise, EntrepriseQuerySet, ModeleEntreprise


# ---------------------------------------------------------------------------
# Catégorie de dépense (propre à chaque entreprise)
# ---------------------------------------------------------------------------

class CategorieDepense(ModeleEntreprise):
    nom = models.CharField("nom", max_length=100)

    class Meta:
        verbose_name = "catégorie de dépense"
        verbose_name_plural = "catégories de dépenses"
        ordering = ["nom"]
        constraints = [
            models.UniqueConstraint(Lower("nom"), F("entreprise"), name="categorie_depense_nom_unique_par_entreprise"),
        ]

    def __str__(self):
        return self.nom


# ---------------------------------------------------------------------------
# Dépense
# ---------------------------------------------------------------------------

class DepenseQuerySet(EntrepriseQuerySet):
    def periode(self, debut, fin):
        """Dépenses entre deux dates, bornes incluses (utile pour le tableau de bord)."""
        return self.filter(date__range=(debut, fin))


class Depense(ModeleEntreprise):
    # PROTECT : une catégorie déjà utilisée ne peut pas être supprimée.
    categorie = models.ForeignKey(
        CategorieDepense, on_delete=models.PROTECT, related_name="depenses", verbose_name="catégorie",
    )
    libelle = models.CharField("libellé", max_length=200)
    date = models.DateField("date", default=timezone.localdate)
    montant = models.DecimalField(
        "montant", max_digits=14, decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))],
    )
    devise = models.CharField(
        "devise", max_length=3, choices=Devise.choices, blank=True,
        help_text="Laisser vide pour utiliser la devise de référence de l'entreprise.",
    )
    taux_change = models.DecimalField(
        "taux USD → CDF", max_digits=12, decimal_places=2, null=True, blank=True, editable=False,
        help_text="Copie figée du taux de l'entreprise au moment de la saisie.",
    )
    montant_reference = models.DecimalField(
        "montant (devise de référence)", max_digits=14, decimal_places=2, default=0, editable=False,
    )
    auteur = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="depenses_saisies", verbose_name="saisie par",
    )

    objects = DepenseQuerySet.as_manager()

    class Meta:
        verbose_name = "dépense"
        verbose_name_plural = "dépenses"
        ordering = ["-date", "-cree_le"]
        indexes = [models.Index(fields=["entreprise", "date"], name="depense_entreprise_date_idx")]
        constraints = [
            models.CheckConstraint(condition=Q(montant__gt=0), name="depense_montant_positif"),
            models.CheckConstraint(
                condition=Q(taux_change__gt=0) | Q(taux_change__isnull=True),
                name="depense_taux_positif",
            ),
        ]

    def save(self, *args, **kwargs):
        # 1. La dépense appartient TOUJOURS à l'entreprise de sa catégorie.
        if self.entreprise_id is None:
            self.entreprise_id = self.categorie.entreprise_id
        elif self.entreprise_id != self.categorie.entreprise_id:
            raise ValueError("La dépense et sa catégorie doivent appartenir à la même entreprise.")

        entreprise = self.entreprise
        # 2. Devise par défaut et taux figé à la PREMIÈRE saisie (jamais recopié ensuite).
        if not self.devise:
            self.devise = entreprise.devise_reference
        if self.taux_change is None:
            self.taux_change = entreprise.taux_usd_cdf

        # 3. Montant converti, recalculé à chaque enregistrement avec le taux figé.
        self.montant_reference = convertir(
            self.montant, self.devise, entreprise.devise_reference, self.taux_change
        )
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.libelle} ({self.montant} {self.devise})"
