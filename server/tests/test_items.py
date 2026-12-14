"""Clothing item upload, ownership and signed-image tests."""

from io import BytesIO

from PIL import Image


def make_png(width=40, height=40):
    """Create one tiny valid PNG test image."""
    data = BytesIO()
    Image.new("RGB", (width, height), "blue").save(data, "PNG")
    return data.getvalue()


def tags_json():
    """Return valid JSON tags for a test upload."""
    return (
        '{"category":"top","subType":"t-shirt","color":"blue","secondaryColor":null,'
        '"pattern":"solid","formality":2,"season":["summer"],"warmth":1,'
        '"waterproof":false,"metalTone":"none","laundry":false,"notes":"Test shirt"}'
    )


def register(client, email):
    """Register and return one account."""
    response = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "password123"},
    )
    assert response.status_code == 201
    return response.json()


def headers(token):
    """Build bearer headers."""
    return {"Authorization": f"Bearer {token}"}


def test_upload_filters_patch_delete_and_idempotency(client):
    """Item CRUD and client_ref idempotency work."""
    account = register(client, "items@example.com")
    auth = headers(account["access_token"])

    uploaded = client.post(
        "/api/v1/items",
        headers=auth,
        data={"tags": tags_json(), "client_ref": "guest-1"},
        files={"image": ("not-a-name.png", make_png(), "application/octet-stream")},
    )
    assert uploaded.status_code == 201
    item = uploaded.json()
    assert item["category"] == "top"
    assert item["image_url"].startswith("http://127.0.0.1:8000/")

    repeated = client.post(
        "/api/v1/items",
        headers=auth,
        data={"tags": tags_json(), "client_ref": "guest-1"},
        files={"image": ("ignored.jpg", make_png(), "image/jpeg")},
    )
    assert repeated.status_code == 201
    assert repeated.json()["id"] == item["id"]

    listed = client.get(
        "/api/v1/items",
        headers=auth,
        params={"category": "top", "colour": "blue", "limit": 10, "sort": "created_desc"},
    )
    assert listed.status_code == 200
    assert listed.json()["total"] == 1

    patched = client.patch(
        f"/api/v1/items/{item['id']}",
        headers=auth,
        json={"in_laundry": True, "warmth": 3},
    )
    assert patched.status_code == 200
    assert patched.json()["in_laundry"] is True

    deleted = client.delete(f"/api/v1/items/{item['id']}", headers=auth)
    assert deleted.status_code == 204


def test_item_isolation(client):
    """User B cannot read or mutate User A's item."""
    user_a = register(client, "a-items@example.com")
    user_b = register(client, "b-items@example.com")
    uploaded = client.post(
        "/api/v1/items",
        headers=headers(user_a["access_token"]),
        data={"tags": tags_json()},
        files={"image": ("a.png", make_png(), "image/png")},
    )
    item_id = uploaded.json()["id"]

    for method in ("get", "patch", "delete"):
        if method == "get":
            response = client.get(
                f"/api/v1/items/{item_id}",
                headers=headers(user_b["access_token"]),
            )
        elif method == "patch":
            response = client.patch(
                f"/api/v1/items/{item_id}",
                headers=headers(user_b["access_token"]),
                json={"in_laundry": True},
            )
        else:
            response = client.delete(
                f"/api/v1/items/{item_id}",
                headers=headers(user_b["access_token"]),
            )
        assert response.status_code == 404
        assert response.json()["error"]["code"] == "NOT_FOUND"


def test_upload_rejects_fake_and_oversized_files(client):
    """Client headers are not trusted and file size is enforced."""
    account = register(client, "validation@example.com")
    auth = headers(account["access_token"])

    fake = client.post(
        "/api/v1/items",
        headers=auth,
        data={"tags": tags_json()},
        files={"image": ("a.jpg", b"not an image", "image/jpeg")},
    )
    assert fake.status_code == 422
    assert fake.json()["error"]["code"] == "HTTP_ERROR"

    oversized = client.post(
        "/api/v1/items",
        headers=auth,
        data={"tags": tags_json()},
        files={"image": ("large.png", b"x" * (9 * 1024 * 1024), "image/png")},
    )
    assert oversized.status_code == 413


def test_signed_image_valid_and_tampered(client):
    """Signed image URLs work and reject tampering."""
    account = register(client, "images@example.com")
    auth = headers(account["access_token"])
    uploaded = client.post(
        "/api/v1/items",
        headers=auth,
        data={"tags": tags_json()},
        files={"image": ("image.png", make_png(), "image/png")},
    )
    assert uploaded.status_code == 201
    item = uploaded.json()

    valid_url = item["image_url"]
    valid = client.get(valid_url.replace("http://127.0.0.1:8000", "", 1))
    assert valid.status_code == 200
    assert valid.headers["cache-control"] == "private, max-age=300"

    token_marker = "?t="
    before, query = valid_url.split(token_marker, 1)
    token = query.split("&size=", 1)[0]
    replacement = ("A" if token[-1] != "A" else "B")
    tampered = before + token_marker + token[:-1] + replacement + "&size=full"
    response = client.get(tampered.replace("http://127.0.0.1:8000", "", 1))
    assert response.status_code == 401
