"""Run a beginner-friendly end-to-end API smoke test."""

import sys
from io import BytesIO

import httpx
from PIL import Image

BASE_URL = "http://127.0.0.1:8000/api/v1"


def main() -> int:
    """Register, upload, save preferences, generate and save an outfit."""
    image = BytesIO()
    Image.new("RGB", (40, 40), "blue").save(image, "PNG")

    with httpx.Client(base_url=BASE_URL, timeout=30) as client:
        registered = client.post(
            "/auth/register",
            json={
                "email": "smoke@example.com",
                "password": "smokepassword123",
                "display_name": "Smoke User",
            },
        )
        if registered.status_code not in {201, 409}:
            print(registered.text)
            return 1
        if registered.status_code == 409:
            registered = client.post(
                "/auth/login",
                json={
                    "email": "smoke@example.com",
                    "password": "smokepassword123",
                },
            )
        token = registered.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        top_tags = (
            '{"category":"top","subType":"t-shirt","color":"blue",'
            '"secondaryColor":null,"pattern":"solid","formality":2,'
            '"season":["summer"],"warmth":1,"waterproof":false,'
            '"metalTone":"none","laundry":false,"notes":"Smoke shirt"}'
        )
        uploaded_top = client.post(
            "/items",
            headers=headers,
            data={"tags": top_tags, "client_ref": "smoke-top"},
            files={"image": ("smoke.png", image.getvalue(), "image/png")},
        )
        uploaded_top.raise_for_status()

        bottom_tags = (
            '{"category":"bottom","subType":"jeans","color":"blue",'
            '"secondaryColor":null,"pattern":"solid","formality":2,'
            '"season":["all"],"warmth":2,"waterproof":false,'
            '"metalTone":"none","laundry":false,"notes":"Smoke jeans"}'
        )
        uploaded_bottom = client.post(
            "/items",
            headers=headers,
            data={"tags": bottom_tags, "client_ref": "smoke-bottom"},
            files={"image": ("smoke-bottom.png", image.getvalue(), "image/png")},
        )
        uploaded_bottom.raise_for_status()

        preferences = client.put(
            "/preferences",
            headers=headers,
            json={
                "favourite_colours": ["blue"],
                "avoid_colours": [],
                "styles": ["casual"],
                "comfort": {
                    "loose_fits": True,
                    "modest_coverage": False,
                    "no_heels": False,
                    "comfortable_shoes": True,
                    "light_layers": False,
                },
                "metal_tone": "none",
                "units": "metric",
                "default_location": None,
            },
        )
        preferences.raise_for_status()

        generated = client.post(
            "/outfits/generate",
            headers=headers,
            json={
                "weather": {
                    "temp_c": 20,
                    "feels_like_c": 20,
                    "condition": "Partly cloudy",
                    "rain_chance_pct": 10,
                    "wind_kmh": 10,
                    "uv_index": 3,
                    "humidity_pct": 50,
                },
                "occasion": "casual day",
                "count": 1,
                "seed": 123,
            },
        )
        generated.raise_for_status()
        print("Registered:", registered.status_code)
        print("Uploaded:", uploaded_top.status_code, uploaded_bottom.status_code)
        print("Preferences:", preferences.status_code)
        print("Generated:", generated.status_code)
        print(generated.json())
        deleted = client.request(
            "DELETE",
            "/account",
            headers=headers,
            json={"password": "smokepassword123"},
        )
        print("Deleted:", deleted.status_code)
    return 0


if __name__ == "__main__":
    sys.exit(main())
