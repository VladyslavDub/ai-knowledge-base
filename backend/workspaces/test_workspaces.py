import pytest

from workspaces.models import Membership, Workspace

pytestmark = pytest.mark.django_db


def test_create_workspace_makes_requester_the_owner(alice, client_for):
    response = client_for(alice).post("/api/workspaces/", {"name": "  Acme  "}, format="json")

    assert response.status_code == 201
    assert response.data["name"] == "Acme"
    assert response.data["role"] == "owner"
    assert response.data["member_count"] == 1
    workspace = Workspace.objects.get(pk=response.data["id"])
    assert workspace.owner == alice
    assert Membership.objects.get(workspace=workspace, user=alice).role == Membership.Role.OWNER


def test_create_workspace_rejects_blank_name(alice, client_for):
    response = client_for(alice).post("/api/workspaces/", {"name": "   "}, format="json")

    assert response.status_code == 400


def test_anonymous_user_cannot_list_workspaces(client_for):
    assert client_for().get("/api/workspaces/").status_code == 401


def test_list_shows_only_workspaces_the_user_belongs_to(alice, bob, client_for, make_workspace):
    own = make_workspace(alice, "Alice space")
    shared = make_workspace(bob, "Bob shares with Alice", members=[alice])
    make_workspace(bob, "Bob private")

    response = client_for(alice).get("/api/workspaces/")

    assert response.status_code == 200
    assert {item["id"] for item in response.data["results"]} == {own.id, shared.id}


# ---------- Isolation: Bob is not a member of Alice's workspace ----------


def test_outsider_cannot_retrieve_workspace(alice, bob, client_for, make_workspace):
    workspace = make_workspace(alice)

    assert client_for(bob).get(f"/api/workspaces/{workspace.id}/").status_code == 404


def test_outsider_cannot_update_workspace(alice, bob, client_for, make_workspace):
    workspace = make_workspace(alice)

    response = client_for(bob).patch(f"/api/workspaces/{workspace.id}/", {"name": "Hacked"}, format="json")

    assert response.status_code == 404
    workspace.refresh_from_db()
    assert workspace.name == "Acme Support"


def test_outsider_cannot_delete_workspace(alice, bob, client_for, make_workspace):
    workspace = make_workspace(alice)

    assert client_for(bob).delete(f"/api/workspaces/{workspace.id}/").status_code == 404
    assert Workspace.objects.filter(pk=workspace.id).exists()


# ---------- Members vs owner ----------


def test_member_can_read_but_not_change_workspace(alice, bob, client_for, make_workspace):
    workspace = make_workspace(alice, members=[bob])
    client = client_for(bob)

    detail = client.get(f"/api/workspaces/{workspace.id}/")
    assert detail.status_code == 200
    assert detail.data["role"] == "member"
    assert detail.data["member_count"] == 2

    assert client.patch(f"/api/workspaces/{workspace.id}/", {"name": "X"}, format="json").status_code == 403
    assert client.delete(f"/api/workspaces/{workspace.id}/").status_code == 403
    workspace.refresh_from_db()
    assert workspace.name == "Acme Support"


def test_owner_can_update_and_delete_workspace(alice, client_for, make_workspace):
    workspace = make_workspace(alice)
    client = client_for(alice)

    response = client.patch(f"/api/workspaces/{workspace.id}/", {"description": "Support docs"}, format="json")
    assert response.status_code == 200
    assert response.data["description"] == "Support docs"

    assert client.delete(f"/api/workspaces/{workspace.id}/").status_code == 204
    assert not Workspace.objects.filter(pk=workspace.id).exists()


def test_owner_field_cannot_be_reassigned(alice, bob, client_for, make_workspace):
    workspace = make_workspace(alice)

    client_for(alice).patch(f"/api/workspaces/{workspace.id}/", {"owner": bob.email}, format="json")

    workspace.refresh_from_db()
    assert workspace.owner == alice
