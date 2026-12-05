from decimal import Decimal

from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse

from entreprises.models import Entreprise

from .models import ETAPES, NOMBRE_ETAPES, BusinessPlan, PrevisionAnnuelle, StatutBusinessPlan
from .services import creer_business_plan


def creer_entreprise(nom="Boutique Mama Grace"):
    return Entreprise.objects.create(nom=nom, taux_usd_cdf=Decimal("2800"))


class BusinessPlanTests(TestCase):

    def setUp(self):
        self.entreprise = creer_entreprise()

    def test_str_renvoie_le_titre(self):
        plan = BusinessPlan.objects.create(entreprise=self.entreprise, titre="Plan 2027")
        self.assertEqual(str(plan), "Plan 2027")

    def test_etape_hors_limites_refusee(self):
        for etape in (0, NOMBRE_ETAPES + 1):
            with self.subTest(etape=etape):
                with self.assertRaises(IntegrityError):
                    with transaction.atomic():
                        BusinessPlan.objects.create(entreprise=self.entreprise, etape_courante=etape)

    def test_progression_selon_les_sections_remplies(self):
        plan = BusinessPlan.objects.create(entreprise=self.entreprise)
        self.assertEqual(plan.progression, 0)
        plan.description_activite = "Vente de pagnes au marché central."
        plan.porteur_projet = "Grace, 8 ans d'expérience."
        plan.clientele_cible = "Femmes actives de Kinshasa."
        plan.concurrence = "   "  # des espaces ne comptent pas comme une section remplie
        self.assertEqual(plan.progression, 33)  # 3 sections sur 9

    def test_etapes_de_l_assistant(self):
        self.assertEqual(NOMBRE_ETAPES, 5)
        self.assertEqual(BusinessPlan.champs_etape(2), ["clientele_cible", "concurrence"])
        self.assertEqual(ETAPES[5][0], "Prévisions financières")

    def test_creer_business_plan_avec_trois_annees(self):
        plan = creer_business_plan(self.entreprise)
        self.assertEqual(plan.statut, StatutBusinessPlan.BROUILLON)
        self.assertEqual(plan.etape_courante, 1)
        self.assertEqual(list(plan.previsions.values_list("annee", flat=True)), [1, 2, 3])

    def test_isolation_par_entreprise(self):
        mien = creer_business_plan(self.entreprise)
        creer_business_plan(creer_entreprise("Dépôt Tshala"))
        self.assertQuerySetEqual(BusinessPlan.objects.de(self.entreprise), [mien])

    def test_suppression_du_plan_supprime_ses_previsions(self):
        plan = creer_business_plan(self.entreprise)
        plan.delete()
        self.assertFalse(PrevisionAnnuelle.objects.exists())


class PrevisionAnnuelleTests(TestCase):

    def setUp(self):
        self.plan = creer_business_plan(creer_entreprise())

    def test_annee_unique_par_plan(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                PrevisionAnnuelle.objects.create(business_plan=self.plan, annee=1)

    def test_annee_hors_limites_refusee(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                PrevisionAnnuelle.objects.create(business_plan=self.plan, annee=4)

    def test_montant_negatif_refuse(self):
        prevision = self.plan.previsions.get(annee=1)
        prevision.charges = Decimal("-1")
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                prevision.save()

    def test_marge_brute_et_resultat(self):
        prevision = self.plan.previsions.get(annee=1)
        prevision.chiffre_affaires = Decimal("60000000")
        prevision.cout_marchandises = Decimal("45000000")
        prevision.charges = Decimal("9000000")
        self.assertEqual(prevision.marge_brute, Decimal("15000000"))
        self.assertEqual(prevision.resultat, Decimal("6000000"))


class BusinessPlanAdminTests(TestCase):

    def setUp(self):
        admin = get_user_model().objects.create_superuser(email="admin@exemple.cd", password="x")
        self.client.force_login(admin)
        self.plan = creer_business_plan(creer_entreprise(), titre="Plan 2027")

    def test_liste_des_business_plans(self):
        reponse = self.client.get(reverse("admin:businessplan_businessplan_changelist"))
        self.assertContains(reponse, "Plan 2027")
        self.assertContains(reponse, "0 %")

    def test_fiche_avec_etapes_et_previsions(self):
        reponse = self.client.get(reverse("admin:businessplan_businessplan_change", args=[self.plan.pk]))
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Étape 3 — Offre")
        self.assertContains(reponse, "previsions-TOTAL_FORMS")
