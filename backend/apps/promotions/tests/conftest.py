import io

import pytest
from django.core.management import call_command
from django.test import Client


@pytest.fixture
def seeded_make_model(db) -> tuple[int, int]:
    """A real make and model, created by the catalog's own seed command."""
    call_command("seed_catalog", stdout=io.StringIO())
    makes = Client().get("/api/v1/catalog/makes/").json()["data"]
    toyota = next(m for m in makes if m["slug"] == "toyota")
    models = Client().get(f"/api/v1/catalog/makes/{toyota['id']}/models/").json()["data"]
    return toyota["id"], models[0]["id"]
