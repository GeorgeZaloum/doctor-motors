"""Abstract model bases only. The shared kernel owns no tables."""
from django.db import models


class TimeStampedModel(models.Model):
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class BilingualNameModel(models.Model):
    """A name kept in Arabic and English. `name(lang)` picks one, falling back to Arabic."""

    name_ar = models.CharField(max_length=150)
    name_en = models.CharField(max_length=150)

    class Meta:
        abstract = True

    def name(self, lang: str = "ar") -> str:
        return self.name_en if lang == "en" and self.name_en else self.name_ar
