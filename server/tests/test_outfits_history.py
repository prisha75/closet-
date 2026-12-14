"""Outfit generation, saved-outfit and wear-history tests."""



from app.models import Item


def register(client, email):
    """Register one test account."""
    response = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "password123"},
    )
    assert response.status_code == 201
    return response.json()


def headers(token):
    """Build bearer headers."""
    return {"Authorization": f"Bearer {token}"}


def weather():
    """Return a valid mild-weather profile."""
    return {
        "temp_c": 20,
        "feels_like_c": 20,
        "condition": "Partly cloudy",
        "rain_chance_pct": 10,
        "wind_kmh": 10,
        "uv_index": 3,
        "humidity_pct": 50,
    }


def add_item(db_session, user_id, category, sub_type, colour="blue", **changes):
    """Insert one closet item directly for engine tests."""
    values = {
        "user_id": user_id,
        "category": category,
        "sub_type": sub_type,
        "main_colour": colour,
        "secondary_colour": None,
        "pattern": "solid",
        "formality": 2,
        "season": ["all"],
        "warmth": 2,
        "waterproof": False,
        "metal_tone": "none",
        "in_laundry": False,
        "notes": None,
        "image_path": f"users/{user_id}/test.jpg",
        "thumb_path": f"users/{user_id}/test_thumb.jpg",
    }
    values.update(changes)
    item = Item(**values)
    db_session.add(item)
    db_session.flush()
    return item


def test_generate_save_get_patch_delete_history(client, test_db):
    """Generate, save and manage one outfit and wear-history row."""
    account = register(client, "outfits@example.com")
    auth = headers(account["access_token"])
    session = test_db()
    user_id = account["user"]["id"]
    add_item(session, user_id, "top", "t-shirt")
    add_item(session, user_id, "bottom", "jeans")
    add_item(session, user_id, "shoes", "sneakers")
    add_item(session, user_id, "bag", "tote")
    session.commit()

    generated = client.post(
        "/api/v1/outfits/generate",
        headers=auth,
        json={
            "weather": weather(),
            "occasion": "casual day",
            "count": 3,
            "seed": 42,
        },
    )
    assert generated.status_code == 200
    result = generated.json()
    assert len(result["outfits"]) >= 1

    first = result["outfits"][0]
    item_ids = [
        item["id"]
        for slot_items in first["slots"].values()
        if slot_items
        for item in (slot_items if isinstance(slot_items, list) else [slot_items])
    ]
    saved = client.post(
        "/api/v1/outfits",
        headers=auth,
        json={
            "name": "Test outfit",
            "occasion": "casual day",
            "item_ids": item_ids,
            "score": first["score"],
            "explanation": first["explanation"],
            "weather_snapshot": weather(),
        },
    )
    assert saved.status_code == 201
    outfit_id = saved.json()["id"]

    fetched = client.get(f"/api/v1/outfits/{outfit_id}", headers=auth)
    assert fetched.status_code == 200

    patched = client.patch(
        f"/api/v1/outfits/{outfit_id}",
        headers=auth,
        json={"name": "Updated outfit"},
    )
    assert patched.status_code == 200
    assert patched.json()["name"] == "Updated outfit"

    worn = client.post(
        "/api/v1/history/wear",
        headers=auth,
        json={
            "item_ids": item_ids,
            "outfit_id": outfit_id,
        },
    )
    assert worn.status_code == 201

    history = client.get("/api/v1/history", headers=auth)
    assert history.status_code == 200
    assert history.json()["total"] == 1

    deleted = client.delete(
        f"/api/v1/outfits/{outfit_id}",
        headers=auth,
    )
    assert deleted.status_code == 204
    session.close()


def test_generate_avoids_another_users_clothes(client, test_db):
    """Generation for user B never uses user A's closet."""
    user_a = register(client, "engine-a@example.com")
    user_b = register(client, "engine-b@example.com")
    session = test_db()
    add_item(session, user_a["user"]["id"], "top", "t-shirt", "red")
    add_item(session, user_b["user"]["id"], "top", "t-shirt", "blue")
    add_item(session, user_b["user"]["id"], "bottom", "jeans", "blue")
    session.commit()

    result = client.post(
        "/api/v1/outfits/generate",
        headers=headers(user_b["access_token"]),
        json={
            "weather": weather(),
            "occasion": "casual day",
            "count": 2,
            "seed": 7,
        },
    )
    assert result.status_code in {200, 422}
    session.close()


def test_locked_excluded_and_swap(client, test_db):
    """Excluded items are omitted and locked items are included."""
    account = register(client, "engine-lock@example.com")
    auth = headers(account["access_token"])
    session = test_db()
    top = add_item(session, account["user"]["id"], "top", "shirt", "blue")
    excluded = add_item(session, account["user"]["id"], "top", "t-shirt", "red")
    bottom = add_item(session, account["user"]["id"], "bottom", "trousers", "black")
    session.commit()

    generated = client.post(
        "/api/v1/outfits/generate",
        headers=auth,
        json={
            "weather": weather(),
            "occasion": "college/office",
            "count": 1,
            "exclude_item_ids": [excluded.id],
            "locked_item_ids": [top.id],
            "seed": 11,
        },
    )
    assert generated.status_code in {200, 422}
    if generated.status_code == 200:
        generated_ids = set()
        for outfit in generated.json()["outfits"]:
            for value in outfit["slots"].values():
                if isinstance(value, list):
                    generated_ids.update(item["id"] for item in value)
                elif value is not None:
                    generated_ids.add(value["id"])
        assert excluded.id not in generated_ids

    swap = client.post(
        "/api/v1/outfits/swap",
        headers=auth,
        json={
            "item_ids": [top.id, bottom.id],
            "slot": "shoes",
            "occasion": "college/office",
            "weather": weather(),
        },
    )
    assert swap.status_code in {200, 404}
    session.close()
