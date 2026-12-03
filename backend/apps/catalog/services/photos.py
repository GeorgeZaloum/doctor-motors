"""A car's photo gallery (public once the car is listed). Uploads are sanitised images only."""
from django.db import transaction

from shared.context import RequestContext
from shared.exceptions import NotFound, RuleViolation
from shared.uploads import clean_image

from ..models import VehiclePhoto
from . import access
from .vehicles import locked_vehicle

MAX_PHOTOS = 30


@transaction.atomic
def add(*, actor: RequestContext, vehicle_id: int, upload, caption: str = "", is_cover: bool = False) -> VehiclePhoto:
    vehicle = locked_vehicle(vehicle_id)
    access.ensure_can_manage(actor, vehicle)
    count = vehicle.photos.count()
    if count >= MAX_PHOTOS:
        raise RuleViolation(f"A car can have at most {MAX_PHOTOS} photos.")
    if is_cover or count == 0:
        vehicle.photos.update(is_cover=False)
        is_cover = True
    return VehiclePhoto.objects.create(vehicle=vehicle, image=clean_image(upload), caption=caption,
                                       position=count, is_cover=is_cover)


def _photo(vehicle_id: int, photo_id: int) -> VehiclePhoto:
    photo = VehiclePhoto.objects.filter(pk=photo_id, vehicle_id=vehicle_id).first()
    if photo is None:
        raise NotFound("Photo not found.")
    return photo


@transaction.atomic
def make_cover(*, actor: RequestContext, vehicle_id: int, photo_id: int) -> VehiclePhoto:
    vehicle = locked_vehicle(vehicle_id)
    access.ensure_can_manage(actor, vehicle)
    photo = _photo(vehicle_id, photo_id)
    vehicle.photos.update(is_cover=False)
    photo.is_cover = True
    photo.save(update_fields=["is_cover", "updated_at"])
    return photo


@transaction.atomic
def reorder(*, actor: RequestContext, vehicle_id: int, photo_ids: list[int]) -> None:
    vehicle = locked_vehicle(vehicle_id)
    access.ensure_can_manage(actor, vehicle)
    photos = {photo.id: photo for photo in vehicle.photos.all()}
    if set(photo_ids) != set(photos):
        raise RuleViolation("List every photo of the car exactly once.")
    for position, photo_id in enumerate(photo_ids):
        photos[photo_id].position = position
    VehiclePhoto.objects.bulk_update(photos.values(), ["position"])


@transaction.atomic
def remove(*, actor: RequestContext, vehicle_id: int, photo_id: int) -> None:
    vehicle = locked_vehicle(vehicle_id)
    access.ensure_can_manage(actor, vehicle)
    photo = _photo(vehicle_id, photo_id)
    if vehicle.status == "available" and vehicle.photos.count() == 1:
        raise RuleViolation("A listed car must keep at least one photo.")
    was_cover = photo.is_cover
    photo.image.delete(save=False)
    photo.delete()
    if was_cover:
        first = vehicle.photos.order_by("position", "id").first()
        if first is not None:
            first.is_cover = True
            first.save(update_fields=["is_cover", "updated_at"])
