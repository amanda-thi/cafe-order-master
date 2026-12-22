import uuid

import pytest

from app.models import CafeMembership, Role

ME = "/api/v1/auth/me"
MEMBERSHIPS = "/api/v1/auth/memberships"


@pytest.mark.parametrize("path", [ME, "/test/staff", "/test/admin"])
@pytest.mark.parametrize("user,foreign", [("admin_a", "b"), ("cashier_a", "b"), ("admin_b", "a"), ("cashier_b", "a")])
def test_cross_tenant_access_is_denied(client, world, headers, path, user, foreign):
    response = client.get(path, headers=headers(user, world["cafes"][foreign]))
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "CAFE_ACCESS_DENIED"


def test_unknown_cafe_looks_the_same_as_a_foreign_cafe(client, world, headers):
    auth = headers("admin_a")
    unknown = client.get(ME, headers={**auth, "X-Cafe-Id": str(uuid.uuid4())})
    foreign = client.get(ME, headers={**auth, "X-Cafe-Id": str(world["cafes"]["b"].id)})
    assert (unknown.status_code, unknown.json()) == (foreign.status_code, foreign.json())


def test_user_without_membership_has_no_access(client, world, headers):
    assert client.get(MEMBERSHIPS, headers=headers("nobody")).json()["data"]["items"] == []
    assert client.get("/test/staff", headers=headers("nobody", world["cafes"]["a"])).status_code == 403


def test_membership_list_only_contains_own_cafes(client, world, headers):
    items = client.get(MEMBERSHIPS, headers=headers("admin_a")).json()["data"]["items"]
    assert [item["cafe_slug"] for item in items] == ["cafe-a"]


def test_role_is_per_cafe(client, world, headers):
    cafes, auth = world["cafes"], headers("both")
    in_a = {**auth, "X-Cafe-Id": str(cafes["a"].id)}
    in_b = {**auth, "X-Cafe-Id": str(cafes["b"].id)}
    assert client.get("/test/admin", headers=in_a).json() == {"cafe_id": str(cafes["a"].id), "role": "ADMIN"}
    denied = client.get("/test/admin", headers=in_b)
    assert denied.status_code == 403 and denied.json()["error"]["code"] == "ROLE_FORBIDDEN"
    assert client.get("/test/staff", headers=in_b).json()["role"] == "CASHIER"
    assert client.get(ME, headers=in_b).json()["data"]["active_membership"]["role"] == "CASHIER"


def test_cafe_header_is_required_and_validated(client, world, headers):
    auth = headers("admin_a")
    assert client.get("/test/staff", headers=auth).json()["error"]["code"] == "CAFE_CONTEXT_REQUIRED"
    assert client.get("/test/staff", headers={**auth, "X-Cafe-Id": "1 OR 1=1"}).status_code == 422
    # Without a token the header alone grants nothing.
    assert client.get("/test/staff", headers={"X-Cafe-Id": str(world["cafes"]["a"].id)}).status_code == 401


def test_cafe_id_in_query_is_ignored(client, world, headers):
    cafes = world["cafes"]
    response = client.get(f"/test/staff?cafe_id={cafes['b'].id}", headers=headers("admin_a", cafes["a"]))
    assert response.json()["cafe_id"] == str(cafes["a"].id)


@pytest.mark.parametrize("target", ["membership", "cafe"])
def test_deactivation_applies_to_already_issued_tokens(client, world, headers, db, target):
    auth = headers("admin_a", world["cafes"]["a"])
    assert client.get("/test/admin", headers=auth).status_code == 200
    row = world["memberships"][("admin_a", "a")] if target == "membership" else world["cafes"]["a"]
    db.get(type(row), row.id).is_active = False
    db.commit()
    assert client.get("/test/admin", headers=auth).status_code == 403
    assert client.get(MEMBERSHIPS, headers=auth).json()["data"]["items"] == []


def test_role_change_applies_to_already_issued_tokens(client, world, headers, db):
    auth = headers("admin_a", world["cafes"]["a"])
    db.get(CafeMembership, world["memberships"][("admin_a", "a")].id).role = Role.CASHIER
    db.commit()
    assert client.get("/test/admin", headers=auth).status_code == 403


def test_one_membership_per_user_and_cafe(world, db):
    from sqlalchemy.exc import IntegrityError

    original = world["memberships"][("admin_a", "a")]
    db.add(CafeMembership(cafe_id=original.cafe_id, user_id=original.user_id, role=Role.CASHIER))
    with pytest.raises(IntegrityError):
        db.commit()
