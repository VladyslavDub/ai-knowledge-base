import pytest
from rest_framework.authtoken.models import Token
from rest_framework.test import APIClient

from conftest import PASSWORD
from users.models import User

pytestmark = pytest.mark.django_db


def test_register_creates_user_and_returns_token():
    response = APIClient().post(
        "/api/auth/register/",
        {"email": "New.User@Test.Example.com", "password": PASSWORD, "first_name": "New"},
        format="json",
    )

    assert response.status_code == 201
    assert response.data["user"]["email"] == "new.user@test.example.com"
    assert "password" not in response.data["user"]
    user = User.objects.get(email="new.user@test.example.com")
    assert user.check_password(PASSWORD)
    assert Token.objects.get(user=user).key == response.data["token"]


def test_register_rejects_duplicate_email(alice):
    response = APIClient().post(
        "/api/auth/register/", {"email": "ALICE@test.example.com", "password": PASSWORD}, format="json"
    )

    assert response.status_code == 400
    assert "email" in response.data


def test_register_rejects_weak_password():
    response = APIClient().post(
        "/api/auth/register/", {"email": "weak@test.example.com", "password": "12345"}, format="json"
    )

    assert response.status_code == 400
    assert not User.objects.filter(email="weak@test.example.com").exists()


def test_login_returns_token(alice):
    response = APIClient().post(
        "/api/auth/login/", {"email": "Alice@test.example.com", "password": PASSWORD}, format="json"
    )

    assert response.status_code == 200
    assert response.data["user"]["id"] == alice.id
    assert response.data["token"]


def test_login_with_wrong_password_fails(alice):
    response = APIClient().post(
        "/api/auth/login/", {"email": alice.email, "password": "wrong-password"}, format="json"
    )

    assert response.status_code == 400
    assert "token" not in response.data


def test_me_requires_authentication():
    assert APIClient().get("/api/auth/me/").status_code == 401


def test_me_with_token_returns_current_user(alice):
    token = Token.objects.create(user=alice)
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION=f"Token {token.key}")

    response = client.get("/api/auth/me/")

    assert response.status_code == 200
    assert response.data["email"] == alice.email


def test_logout_invalidates_token(alice):
    token = Token.objects.create(user=alice)
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION=f"Token {token.key}")

    assert client.post("/api/auth/logout/").status_code == 204
    assert client.get("/api/auth/me/").status_code == 401
