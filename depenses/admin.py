from django.contrib import admin

from .models import CategorieDepense, Depense


@admin.register(CategorieDepense)
class CategorieDepenseAdmin(admin.ModelAdmin):
    list_display = ("nom", "entreprise")
    list_filter = ("entreprise",)
    search_fields = ("nom",)
    list_select_related = ("entreprise",)


@admin.register(Depense)
class DepenseAdmin(admin.ModelAdmin):
    list_display = ("date", "libelle", "categorie", "montant", "devise", "montant_reference", "entreprise")
    list_filter = ("devise", "entreprise")
    search_fields = ("libelle", "categorie__nom")
    date_hierarchy = "date"
    list_select_related = ("categorie", "entreprise")
    # L'entreprise n'est pas dans le formulaire : elle est déduite de la catégorie (save()).
    fields = ("categorie", "libelle", "date", "montant", "devise", "auteur",
              "taux_change", "montant_reference", "cree_le", "modifie_le")
    readonly_fields = ("taux_change", "montant_reference", "cree_le", "modifie_le")
