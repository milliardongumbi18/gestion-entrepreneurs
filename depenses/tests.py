from datetime import date
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.db.models import ProtectedError
from django.test import TestCase
from django.urls import reverse

from entreprises.models import Devise, Entreprise

from .models import CategorieDepense, Depense
from .services import CATEGORIES_PAR_DEFAUT, creer_categories_par_defaut


def creer_entreprise(nom="Boutique Mama Grace", devise=Devise.CDF):
    return Entreprise.objects.create(nom=nom, devise_reference=devise, taux_usd_cdf=Decimal("2800"))


class CategorieDepenseTests(TestCase):

    def setUp(self):
        self.entreprise = creer_entreprise()

    def test_str_renvoie_le_nom(self):
        categorie = CategorieDepense.objects.create(entreprise=self.entreprise, nom="Loyer")
        self.assertEqual(str(categorie), "Loyer")

    def test_nom_unique_par_entreprise_sans_tenir_compte_de_la_casse(self):
        CategorieDepense.objects.create(entreprise=self.entreprise, nom="Loyer")
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                CategorieDepense.objects.create(entreprise=self.entreprise, nom="LOYER")

    def test_categories_par_defaut_sans_doublon(self):
        CategorieDepense.objects.create(entreprise=self.entreprise, nom="loyer")  # déjà présente, en minuscules
        creer_categories_par_defaut(self.entreprise)
        creer_categories_par_defaut(self.entreprise)  # relancée : aucun doublon
        self.assertEqual(self.entreprise.categoriedepenses.count(), len(CATEGORIES_PAR_DEFAUT))


class DepenseTests(TestCase):

    def setUp(self):
        self.entreprise = creer_entreprise()
        self.loyer = CategorieDepense.objects.create(entreprise=self.entreprise, nom="Loyer")

    def depense(self, **kwargs):
        valeurs = {"categorie": self.loyer, "libelle": "Loyer du magasin", "montant": Decimal("150000")}
        valeurs.update(kwargs)
        return Depense.objects.create(**valeurs)

    def test_depense_en_devise_de_reference(self):
        depense = self.depense(devise=Devise.CDF)
        self.assertEqual(depense.montant_reference, Decimal("150000.00"))

    def test_depense_en_usd_convertie_avec_taux_fige(self):
        depense = self.depense(montant=Decimal("100"), devise=Devise.USD)
        self.assertEqual(depense.taux_change, Decimal("2800"))
        self.assertEqual(depense.montant_reference, Decimal("280000.00"))
        # Le taux de l'entreprise change le lendemain…
        self.entreprise.taux_usd_cdf = Decimal("3000")
        self.entreprise.save()
        depense.refresh_from_db()
        depense.libelle = "Loyer de novembre"
        depense.save()
        # … mais la dépense garde le taux du jour de sa saisie.
        self.assertEqual(depense.montant_reference, Decimal("280000.00"))

    def test_devise_par_defaut_celle_de_l_entreprise(self):
        self.assertEqual(self.depense().devise, Devise.CDF)

    def test_montant_doit_etre_positif(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                self.depense(montant=Decimal("0"))

    def test_entreprise_deduite_de_la_categorie(self):
        self.assertEqual(self.depense().entreprise, self.entreprise)

    def test_categorie_d_une_autre_entreprise_refusee(self):
        autre = creer_entreprise("Dépôt Tshala")
        with self.assertRaises(ValueError):
            Depense(entreprise=autre, categorie=self.loyer, libelle="X", montant=Decimal("10")).save()

    def test_categorie_utilisee_protegee(self):
        self.depense()
        with self.assertRaises(ProtectedError):
            self.loyer.delete()

    def test_filtre_par_periode(self):
        self.depense(date=date(2026, 11, 30))
        debut = self.depense(date=date(2026, 12, 1))
        fin = self.depense(date=date(2026, 12, 31))
        self.depense(date=date(2027, 1, 1))
        decembre = Depense.objects.de(self.entreprise).periode(date(2026, 12, 1), date(2026, 12, 31))
        self.assertEqual(set(decembre), {debut, fin})


class DepenseAdminTests(TestCase):

    def setUp(self):
        admin = get_user_model().objects.create_superuser(email="admin@exemple.cd", password="x")
        self.client.force_login(admin)
        self.entreprise = creer_entreprise()
        self.loyer = CategorieDepense.objects.create(entreprise=self.entreprise, nom="Loyer")

    def test_liste_des_depenses(self):
        Depense.objects.create(categorie=self.loyer, libelle="Loyer de décembre", montant=Decimal("150000"))
        reponse = self.client.get(reverse("admin:depenses_depense_changelist"))
        self.assertContains(reponse, "Loyer de décembre")

    def test_ajout_par_l_admin_calcule_la_conversion(self):
        reponse = self.client.post(reverse("admin:depenses_depense_add"), {
            "categorie": self.loyer.pk,
            "libelle": "Loyer en dollars",
            "date": "2026-12-01",
            "montant": "100",
            "devise": "USD",
            "auteur": "",
        })
        self.assertEqual(reponse.status_code, 302)  # redirection = enregistrement réussi
        depense = Depense.objects.get(libelle="Loyer en dollars")
        self.assertEqual(depense.entreprise, self.entreprise)
        self.assertEqual(depense.montant_reference, Decimal("280000.00"))
