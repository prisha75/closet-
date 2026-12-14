"""Per-user preference API tests."""


def register(client, email):
    """Register one test account."""
    response = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "password123"},
    )
    assert response.status_code == 201
    return response.json()


def headers(token):
    """Build one bearer authorization header."""
    return {"Authorization": f"Bearer {token}"}


def valid_preferences():
    """Return one valid full preference document."""
    return {
        "favourite_colours": ["blue", "cream"],
        "avoid_colours": ["orange"],
        "styles": ["minimal", "casual"],
        "comfort": {
            "loose_fits": True,
            "modest_coverage": False,
            "no_heels": True,
            "comfortable_shoes": True,
            "light_layers": False,
        },
        "metal_tone": "gold",
        "units": "metric",
        "default_location": {
            "name": "Mumbai, India",
            "latitude": 19.076,
            "longitude": 72.8777,
        },
    }


def test_new_user_gets_defaults(client):
    """A user without saved preferences receives defaults."""
    account = register(client, "pref-default@example.com")
    response = client.get(
        "/api/v1/preferences",
        headers=headers(account["access_token"]),
    )
    assert response.status_code == 200
    assert response.json()["data"]["favourite_colours"] == []
    assert response.json()["data"]["units"] == "metric"
    assert response.json()["updated_at"] is None


def test_full_replace_round_trip(client):
    """A full preference replacement survives another GET."""
    account = register(client, "pref-save@example.com")
    auth = headers(account["access_token"])
    payload = valid_preferences()

    put = client.put("/api/v1/preferences", headers=auth, json=payload)
    assert put.status_code == 200
    assert put.json()["data"] == payload

    get = client.get("/api/v1/preferences", headers=auth)
    assert get.status_code == 200
    assert get.json()["data"] == payload


def test_invalid_values_and_unknown_fields_rejected(client):
    """Unknown values and fields use validation errors."""
    account = register(client, "pref-invalid@example.com")
    auth = headers(account["access_token"])

    invalid_colour = valid_preferences()
    invalid_colour["avoid_colours"] = ["not-a-colour"]
    assert client.put(
        "/api/v1/preferences", headers=auth, json=invalid_colour
    ).status_code == 422

    unknown_field = valid_preferences()
    unknown_field["theme"] = "dark"
    assert client.put(
        "/api/v1/preferences", headers=auth, json=unknown_field
    ).status_code == 422


def test_preferences_are_isolated(client):
    """User B cannot see or replace User A preferences."""
    user_a = register(client, "pref-a@example.com")
    user_b = register(client, "pref-b@example.com")

    put = client.put(
        "/api/v1/preferences",
        headers=headers(user_a["access_token"]),
        json=valid_preferences(),
    )
    assert put.status_code == 200

    get = client.get(
        "/api/v1/preferences",
        headers=headers(user_b["access_token"]),
    )
    assert get.status_code == 200
    assert get.json()["data"]["favourite_colours"] == []

    replace = client.put(
        "/api/v1/preferences",
        headers=headers(user_b["access_token"]),
        json={**valid_preferences(), "favourite_colours": ["red"]},
    )
    assert replace.status_code == 200

    a_get = client.get(
        "/api/v1/preferences",
        headers=headers(user_a["access_token"]),
    )
    assert a_get.json()["data"]["favourite_colours"] == ["blue", "cream"]
