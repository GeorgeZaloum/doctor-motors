"""Reference data: makes, models and the feature list."""
from django.db import transaction
from django.db.models import QuerySet

from shared.exceptions import Conflict, NotFound

from ..models import CarModel, Feature, Make


def makes(*, include_inactive: bool = False) -> QuerySet[Make]:
    rows = Make.objects.all()
    return rows if include_inactive else rows.filter(is_active=True)


def models_of(*, make_id: int, include_inactive: bool = False) -> QuerySet[CarModel]:
    if not Make.objects.filter(pk=make_id).exists():
        raise NotFound("Make not found.")
    rows = CarModel.objects.filter(make_id=make_id)
    return rows if include_inactive else rows.filter(is_active=True)


def ensure_make_and_model(*, make_id: int | None, model_id: int | None) -> None:
    if make_id is not None and not Make.objects.filter(pk=make_id).exists():
        raise NotFound("Make not found.")
    if model_id is not None:
        models = CarModel.objects.filter(pk=model_id)
        if make_id is not None:
            models = models.filter(make_id=make_id)
        if not models.exists():
            raise NotFound("Model not found.")


def features() -> QuerySet[Feature]:
    return Feature.objects.all()


@transaction.atomic
def add_make(*, slug: str, name_ar: str, name_en: str, country: str = "") -> Make:
    if Make.objects.filter(slug=slug).exists():
        raise Conflict("This make already exists.")
    return Make.objects.create(slug=slug, name_ar=name_ar, name_en=name_en, country=country)


@transaction.atomic
def add_model(*, make_id: int, slug: str, name_ar: str, name_en: str, body_type: str = "") -> CarModel:
    if not Make.objects.filter(pk=make_id).exists():
        raise NotFound("Make not found.")
    if CarModel.objects.filter(make_id=make_id, slug=slug).exists():
        raise Conflict("This model already exists for the make.")
    return CarModel.objects.create(make_id=make_id, slug=slug, name_ar=name_ar, name_en=name_en, body_type=body_type)


@transaction.atomic
def add_feature(*, code: str, name_ar: str, name_en: str, category: str) -> Feature:
    if Feature.objects.filter(code=code).exists():
        raise Conflict("This feature already exists.")
    return Feature.objects.create(code=code, name_ar=name_ar, name_en=name_en, category=category)
