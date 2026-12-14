"""
Django ORM Models for the Worldmap BI Lite Star Schema (data/warehouse/pisa_bi.db).
Read-only unmanaged models mapping OECD PISA (2000–2025), KI & Bildung (2025) & Makro-Indikatoren.
"""
from __future__ import annotations

from django.db import models


class DimCountry(models.Model):
    country_key = models.IntegerField(primary_key=True)
    iso3 = models.CharField(max_length=8, unique=True)
    iso2 = models.CharField(max_length=4, null=True, blank=True)
    country_name = models.CharField(max_length=128)
    region = models.CharField(max_length=128, null=True, blank=True)
    income_level = models.CharField(max_length=64, null=True, blank=True)
    capital = models.CharField(max_length=128, null=True, blank=True)
    longitude = models.FloatField(null=True, blank=True)
    latitude = models.FloatField(null=True, blank=True)
    country_name_de = models.CharField(max_length=128)
    region_de = models.CharField(max_length=128, null=True, blank=True)
    income_level_de = models.CharField(max_length=64, null=True, blank=True)
    is_oecd = models.IntegerField(default=0)
    is_eu = models.IntegerField(default=0)
    is_dach = models.IntegerField(default=0)

    class Meta:
        managed = False
        db_table = "dim_country"
        ordering = ["country_name_de"]
        verbose_name = "Dimension: Land"
        verbose_name_plural = "Dimension: Länder"

    def __str__(self) -> str:
        return f"{self.country_name_de} ({self.iso3})"


class DimYear(models.Model):
    year_key = models.IntegerField(primary_key=True)
    pisa_cycle_year = models.IntegerField()
    era = models.CharField(max_length=64, null=True, blank=True)
    is_standard_cycle = models.IntegerField(default=1)
    is_post_covid = models.IntegerField(default=0)
    is_genai_era = models.IntegerField(default=0)

    class Meta:
        managed = False
        db_table = "dim_year"
        ordering = ["pisa_cycle_year"]
        verbose_name = "Dimension: Jahr"
        verbose_name_plural = "Dimension: Jahre"

    def __str__(self) -> str:
        return f"PISA {self.pisa_cycle_year}"


class DimSubject(models.Model):
    subject_key = models.IntegerField(primary_key=True)
    subject_code = models.CharField(max_length=16, unique=True)
    subject_name_de = models.CharField(max_length=64)
    subject_name_en = models.CharField(max_length=64)
    oecd_baseline = models.FloatField(default=500.0)

    class Meta:
        managed = False
        db_table = "dim_subject"
        ordering = ["subject_key"]
        verbose_name = "Dimension: Kompetenzbereich"
        verbose_name_plural = "Dimension: Kompetenzbereiche"

    def __str__(self) -> str:
        return f"{self.subject_name_de} ({self.subject_code})"


class FactPisaScore(models.Model):
    fact_id = models.IntegerField(primary_key=True)
    iso3 = models.CharField(max_length=8)
    year = models.IntegerField()
    score_both = models.FloatField(null=True, blank=True)
    score_boys = models.FloatField(null=True, blank=True)
    score_girls = models.FloatField(null=True, blank=True)
    subject_code = models.CharField(max_length=16)
    oecd_mean = models.FloatField(null=True, blank=True)
    gender_gap = models.FloatField(null=True, blank=True)
    diff_to_oecd = models.FloatField(null=True, blank=True)
    rank_in_year = models.IntegerField(null=True, blank=True)
    delta_prev_cycle = models.FloatField(null=True, blank=True)
    delta_vs_2018 = models.FloatField(null=True, blank=True)
    delta_vs_2022 = models.FloatField(null=True, blank=True)
    country = models.ForeignKey(DimCountry, db_column="country_key", on_delete=models.DO_NOTHING, related_name="pisa_scores")
    year_dim = models.ForeignKey(DimYear, db_column="year_key", on_delete=models.DO_NOTHING, related_name="pisa_scores")
    subject = models.ForeignKey(DimSubject, db_column="subject_key", on_delete=models.DO_NOTHING, related_name="pisa_scores")

    class Meta:
        managed = False
        db_table = "fact_pisa_scores"
        verbose_name = "Fakt: PISA Score"
        verbose_name_plural = "Fakten: PISA Scores"

    def __str__(self) -> str:
        return f"{self.iso3} {self.year} {self.subject_code}: {self.score_both}"


class FactAiEducation(models.Model):
    country = models.OneToOneField(DimCountry, primary_key=True, db_column="country_key", on_delete=models.DO_NOTHING, related_name="ai_education")
    iso3 = models.CharField(max_length=8, unique=True)
    ai_adoption_pct = models.FloatField(null=True, blank=True)
    ai_paid_pct = models.FloatField(null=True, blank=True)
    ai_workforce_pct = models.FloatField(null=True, blank=True)
    ai_researchers_pct = models.FloatField(null=True, blank=True)
    ai_microsoft_rank = models.FloatField(null=True, blank=True)
    eu_stud_ai_any = models.FloatField(null=True, blank=True)
    eu_stud_ai_edu = models.FloatField(null=True, blank=True)
    shadow_ai_gap_pp = models.FloatField(null=True, blank=True)
    ai_education_divide_pp = models.FloatField(null=True, blank=True)
    ai_pubs_2024 = models.FloatField(null=True, blank=True)
    ai_pubs_per_mio = models.FloatField(null=True, blank=True)
    ai_pubs_growth_pct = models.FloatField(null=True, blank=True)

    class Meta:
        managed = False
        db_table = "fact_ai_education"
        verbose_name = "Fakt: KI & Bildung"
        verbose_name_plural = "Fakten: KI & Bildung"

    def __str__(self) -> str:
        return f"KI {self.iso3} ({self.ai_adoption_pct}%)"


class FactMacroIndicator(models.Model):
    rowid = models.IntegerField(primary_key=True, db_column="rowid")
    iso3 = models.CharField(max_length=8)
    year = models.IntegerField()
    gdp_per_capita_ppp = models.FloatField(null=True, blank=True)
    edu_exp_pct_gdp = models.FloatField(null=True, blank=True)
    hdi = models.FloatField(null=True, blank=True)
    gini_index = models.FloatField(null=True, blank=True)
    country = models.ForeignKey(DimCountry, db_column="country_key", on_delete=models.DO_NOTHING, related_name="macro_indicators")
    year_dim = models.ForeignKey(DimYear, db_column="year_key", on_delete=models.DO_NOTHING, related_name="macro_indicators")

    class Meta:
        managed = False
        db_table = "fact_macro_indicators"
        verbose_name = "Fakt: Makro-Indikator"
        verbose_name_plural = "Fakten: Makro-Indikatoren"

    def __str__(self) -> str:
        return f"Makro {self.iso3} {self.year}"
