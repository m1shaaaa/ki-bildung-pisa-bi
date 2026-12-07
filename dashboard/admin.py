"""Django Admin registration (read-only) for inspecting the Star Schema Data Warehouse."""
from django.contrib import admin

from .models import (
    DimCountry,
    DimSubject,
    DimYear,
    FactAiEducation,
    FactCovidClosure,
    FactMacroIndicator,
    FactPisaScore,
    FactPrediction,
)


class ReadOnlyWarehouseAdmin(admin.ModelAdmin):
    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(DimCountry)
class DimCountryAdmin(ReadOnlyWarehouseAdmin):
    list_display = ("iso3", "country_name_de", "region_de", "income_level_de", "is_oecd", "is_eu")
    search_fields = ("iso3", "country_name_de", "country_name")
    list_filter = ("region_de", "income_level_de", "is_oecd", "is_eu")


@admin.register(DimYear)
class DimYearAdmin(ReadOnlyWarehouseAdmin):
    list_display = ("pisa_cycle_year", "era", "is_standard_cycle", "is_post_covid", "is_genai_era")


@admin.register(DimSubject)
class DimSubjectAdmin(ReadOnlyWarehouseAdmin):
    list_display = ("subject_code", "subject_name_de", "oecd_baseline")


@admin.register(FactPisaScore)
class FactPisaScoreAdmin(ReadOnlyWarehouseAdmin):
    list_display = ("iso3", "year", "subject_code", "score_both", "delta_vs_2022", "diff_to_oecd")
    list_filter = ("year", "subject_code")
    search_fields = ("iso3",)


@admin.register(FactAiEducation)
class FactAiEducationAdmin(ReadOnlyWarehouseAdmin):
    list_display = ("iso3", "ai_adoption_pct", "eu_stud_ai_any", "eu_stud_ai_edu", "shadow_ai_gap_pp", "ai_pubs_per_mio")
    search_fields = ("iso3",)


@admin.register(FactMacroIndicator)
class FactMacroIndicatorAdmin(ReadOnlyWarehouseAdmin):
    list_display = ("iso3", "year", "gdp_per_capita_ppp", "edu_exp_pct_gdp", "hdi", "gini_index")
    list_filter = ("year",)
    search_fields = ("iso3",)


@admin.register(FactCovidClosure)
class FactCovidClosureAdmin(ReadOnlyWarehouseAdmin):
    list_display = ("iso3", "weeks_full_closure", "weeks_mandatory_closure", "closure_intensity_tier")
    search_fields = ("iso3",)


@admin.register(FactPrediction)
class FactPredictionAdmin(ReadOnlyWarehouseAdmin):
    list_display = ("iso3", "subject_code", "actual_latest", "predicted_2028", "delta_vs_latest")
    list_filter = ("subject_code",)
    search_fields = ("iso3",)
