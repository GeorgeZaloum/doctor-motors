"""Test helpers shared by every test package (no fixtures here)."""
import io
import re

from django.core.files.uploadedfile import SimpleUploadedFile
from PIL import Image

from rest_framework.test import APIClient

PASSWORD = "Str0ng-Test-Pass!42"  # test-only credential


def client_for(access: str) -> APIClient:
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")
    return client


def login(email: str, password: str = PASSWORD) -> dict:
    response = APIClient().post("/api/v1/auth/login/", {"email": email, "password": password}, format="json")
    assert response.status_code == 200, response.content
    return response.json()["data"]


def link_token(outbox, email: str) -> str:
    messages = [m for m in outbox if email in m.to and "token=" in m.body]
    assert messages, f"no link emailed to {email}"
    return re.search(r"token=([\w-]+)", messages[-1].body).group(1)


def data(response) -> dict:
    assert response.status_code in (200, 201), response.content
    return response.json()["data"]


def jpeg(name: str = "car.jpg") -> SimpleUploadedFile:
    buffer = io.BytesIO()
    Image.new("RGB", (80, 60), (20, 90, 160)).save(buffer, format="JPEG")
    return SimpleUploadedFile(name, buffer.getvalue(), content_type="image/jpeg")
