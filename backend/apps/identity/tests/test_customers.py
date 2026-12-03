import io
from datetime import date, timedelta

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from PIL import Image

from tests.support import data

pytestmark = pytest.mark.django_db


def png(name="license.png") -> SimpleUploadedFile:
    buffer = io.BytesIO()
    Image.new("RGB", (64, 40), (200, 30, 30)).save(buffer, format="PNG")
    return SimpleUploadedFile(name, buffer.getvalue(), content_type="image/png")


def fill_license(person, expiry=None):
    return data(person.client.patch("/api/v1/customers/me/profile/", {
        "driving_license_number": "DL-12345", "driving_license_expiry": str(expiry or date.today() + timedelta(days=400)),
        "national_id": "01020304050",
    }, format="json"))


def test_documents_are_images_only(customer):
    fake = SimpleUploadedFile("x.png", b"<?php system($_GET['c']); ?>", content_type="image/png")
    assert customer.client.post("/api/v1/customers/me/documents/", {"kind": "driving_license", "file": fake},
                                format="multipart").status_code == 422
    uploaded = data(customer.client.post("/api/v1/customers/me/documents/", {"kind": "driving_license",
                                                                              "file": png()}, format="multipart"))
    response = customer.client.get(f"/api/v1/customers/me/documents/{uploaded['id']}/file/")
    assert response.status_code == 200 and response["X-Content-Type-Options"] == "nosniff"
    assert b"".join(response.streaming_content).startswith(b"\x89PNG")


def test_customers_cannot_read_each_others_documents(customer, make_customer):
    uploaded = data(customer.client.post("/api/v1/customers/me/documents/", {"kind": "national_id", "file": png()},
                                         format="multipart"))
    other = make_customer("other@dm.test")
    assert other.client.get(f"/api/v1/customers/me/documents/{uploaded['id']}/file/").status_code == 404
    assert other.client.get(f"/api/v1/customers/{customer.user_id}/").status_code == 403


def test_license_verification_flow(customer, make_staff, branch):
    agent = make_staff("rental_agent", branch)
    verify = f"/api/v1/customers/{customer.user_id}/verify-license/"
    assert agent.client.post(verify).status_code == 422  # nothing entered yet
    fill_license(customer)
    assert agent.client.post(verify).status_code == 422  # no photo yet
    customer.client.post("/api/v1/customers/me/documents/", {"kind": "driving_license", "file": png()},
                         format="multipart")
    assert data(agent.client.post(verify))["license_verified"] is True
    # Editing the license afterwards clears the verification.
    changed = fill_license(customer, expiry=date.today() + timedelta(days=800))
    assert changed["license_verified"] is False


def test_expired_license_cannot_be_verified(customer, make_staff, branch):
    agent = make_staff("sales_agent", branch)
    fill_license(customer, expiry=date.today() - timedelta(days=1))
    customer.client.post("/api/v1/customers/me/documents/", {"kind": "driving_license", "file": png()},
                         format="multipart")
    assert agent.client.post(f"/api/v1/customers/{customer.user_id}/verify-license/").status_code == 422


def test_inspectors_do_not_see_customers(customer, make_staff, branch):
    inspector = make_staff("inspector", branch)
    assert inspector.client.get("/api/v1/customers/").status_code == 403
    assert inspector.client.get(f"/api/v1/customers/{customer.user_id}/documents/").status_code == 403


def test_staff_directory_search(customer, make_customer, make_staff, branch):
    make_customer("rania@dm.test", full_name="Rania Haddad")
    agent = make_staff("sales_agent", branch)
    found = agent.client.get("/api/v1/customers/?search=rania").json()["data"]
    assert [row["email"] for row in found] == ["rania@dm.test"]
