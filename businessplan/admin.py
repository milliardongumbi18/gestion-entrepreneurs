from django.contrib import admin

from .models import ANNEES_PREVISION, ETAPES, BusinessPlan, PrevisionAnnuelle


class PrevisionAnnuelleInline(admin.TabularInline):
    model = PrevisionAnnuelle
    extra = 0
    max_num = ANNEES_PREVISION
    fields = ("annee", "chiffre_affaires", "cout_marchandises", "charges", "investissements")


@admin.register(BusinessPlan)
class BusinessPlanAdmin(admin.ModelAdmin):
    list_display = ("titre", "entreprise", "statut", "etape_courante", "avancement", "modifie_le")
    list_filter = ("statut", "entreprise")
    search_fields = ("titre",)
    list_select_related = ("entreprise",)
    readonly_fields = ("cree_le", "modifie_le", "finalise_le")
    inlines = [PrevisionAnnuelleInline]
    # Un bloc par étape, construit à partir de ETAPES (aucune liste de champs en double).
    fieldsets = [
        (None, {"fields": ("entreprise", "titre", "statut", "etape_courante", "finalise_le")}),
        *[(f"Étape {numero} — {titre}", {"fields": champs}) for numero, (titre, champs) in ETAPES.items()],
        ("Suivi", {"fields": ("cree_le", "modifie_le")}),
    ]

    @admin.display(description="avancement")
    def avancement(self, obj):
        return f"{obj.progression} %"
