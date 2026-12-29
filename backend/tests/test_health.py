import pytest
from django.test import Client
from django.urls import reverse


@pytest.mark.django_db
def test_health_returns_ok_envelope(client: Client) -> None:
    response = client.get(reverse("health"))

    assert response.status_code == 200
    assert response.json() == {"data": {"status": "ok"}}


def test_schema_endpoint_returns_openapi_document(client: Client) -> None:
    response = client.get(reverse("schema"))

    assert response.status_code == 200
    assert response["Content-Type"].startswith("application/vnd.oai.openapi")
    assert b"/api/v1/health/" in response.content
