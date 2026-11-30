import pytest
from rest_framework.test import APIClient

from users.models import User
from workspaces.models import Membership, Workspace

PASSWORD = "Str0ng-pass-123"


@pytest.fixture(autouse=True)
def _test_settings(settings):
    settings.REST_FRAMEWORK = {**settings.REST_FRAMEWORK, "DEFAULT_THROTTLE_CLASSES": []}
    # Tests never use real API keys, even if a local .env has them.
    settings.GEMINI_API_KEY = ""
    settings.OPENAI_API_KEY = ""
    settings.ANTHROPIC_API_KEY = ""


@pytest.fixture
def make_user(db):
    def make(email, password=PASSWORD, **extra):
        return User.objects.create_user(email, password, **extra)

    return make


@pytest.fixture
def alice(make_user):
    return make_user("alice@test.example.com", first_name="Alice")


@pytest.fixture
def bob(make_user):
    return make_user("bob@test.example.com", first_name="Bob")


@pytest.fixture
def client_for():
    def make(user=None):
        client = APIClient()
        if user is not None:
            client.force_authenticate(user)
        return client

    return make


@pytest.fixture
def make_workspace(db):
    def make(owner, name="Acme Support", members=()):
        workspace = Workspace.objects.create(name=name, owner=owner)
        Membership.objects.create(workspace=workspace, user=owner, role=Membership.Role.OWNER)
        for member in members:
            Membership.objects.create(workspace=workspace, user=member, role=Membership.Role.MEMBER)
        return workspace

    return make
