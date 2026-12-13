"""Verification for one-class-per-door configuration and balanced scan routing."""
from __future__ import annotations

import asyncio
import sys
import tempfile
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch

import cv2
import httpx
import numpy as np
from pydantic import ValidationError

SERVER_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(SERVER_ROOT))

from main import app
from app.core import model as scan_model
from app.core import routes as scan_routes
from app.fleet import db
from app.fleet.config import fleet_settings
from app.fleet.schemas import BinConfigUpdateRequest

_OPEN_DB_CONNECTION = db.get_db_connection


@contextmanager
def _closed_db_connection():
    connection = _OPEN_DB_CONNECTION()
    try:
        yield connection
    finally:
        connection.close()


def verify_config_schema() -> None:
    many_classes = [f"class_{index}" for index in range(20)]
    payload = BinConfigUpdateRequest(
        door_mapping={
            "door1": many_classes[19],
            "door2": many_classes[19],
            "door3": many_classes[0],
        }
    )
    assert payload.door_mapping["door1"] == many_classes[19]
    assert payload.door_mapping["door2"] == many_classes[19]
    assert payload.door_mapping["door3"] == many_classes[0]

    legacy = BinConfigUpdateRequest(
        door_mapping={"can": "door1", "glass": "door2"}
    )
    assert legacy.door_mapping == {
        "door1": "can",
        "door2": "glass",
        "door3": None,
    }

    try:
        BinConfigUpdateRequest(
            door_mapping={"can": "door1", "plastic": "door1"}
        )
    except ValidationError:
        pass
    else:
        raise AssertionError("Conflicting legacy classes for one door must be rejected")


def verify_prediction_door_colors() -> None:
    mapping = {"door1": "plastic", "door2": "glass", "door3": "bottle"}
    assert scan_model._annotation_color_for_class("plastic", mapping) == (192, 101, 21)
    assert scan_model._annotation_color_for_class("glass", mapping) == (143, 131, 0)
    assert scan_model._annotation_color_for_class("bottle", mapping) == (50, 125, 46)

    duplicate_mapping = {"door1": "plastic", "door2": "plastic", "door3": None}
    assert scan_model._annotation_color_for_class(
        "plastic", duplicate_mapping, {"door1": 0.8, "door2": 0.2}
    ) == (143, 131, 0)
    assert scan_model._annotation_color_for_class(
        "plastic", duplicate_mapping, {"door1": 0.2, "door2": 0.2}
    ) == (192, 101, 21)
    assert scan_model._annotation_color_for_class("other", {}) == (128, 128, 128)


async def verify_scan_routing() -> None:
    previous_db_path = fleet_settings.DB_PATH
    with tempfile.TemporaryDirectory() as temp_dir:
        fleet_settings.DB_PATH = Path(temp_dir) / "routing.db"
        db.init_db()
        db.create_basket("SC-ABC123", "Routing Test", "")
        db.upsert_bin_config(
            basket_id="SC-ABC123",
            door_mapping={"door1": "plastic", "door2": "plastic", "door3": "glass"},
            confidence_thresholds={"plastic": 0.7, "glass": 0.7},
        )

        with db.get_db_connection() as conn:
            conn.execute(
                """
                UPDATE baskets SET count_door1 = 4, count_door2 = 1,
                    capacity_door1 = 5, capacity_door2 = 5 WHERE id = ?
                """,
                ("SC-ABC123",),
            )
            conn.commit()

        ok, encoded = cv2.imencode(".jpg", np.zeros((8, 8, 3), dtype=np.uint8))
        assert ok
        image_bytes = encoded.tobytes()
        transport = httpx.ASGITransport(app=app)

        try:
            with (
                patch.object(
                    scan_routes,
                    "predict_image",
                    return_value=(0, "plastic", 0.92, 1.0, None, None),
                ) as predict_mock,
                patch.object(scan_routes, "_save_scan_artifacts", lambda *args: None),
            ):
                async with httpx.AsyncClient(
                    transport=transport, base_url="http://test"
                ) as client:
                    config_response = await client.put(
                        "/api/baskets/SC-ABC123/config",
                        json={
                            "door_mapping": {
                                "door1": "plastic",
                                "door2": "plastic",
                                "door3": "glass",
                            },
                            "confidence_thresholds": {
                                "plastic": 0.7,
                                "glass": 0.7,
                            },
                            "model_name": "best.pt",
                        },
                    )
                    assert config_response.status_code == 200, config_response.text
                    assert config_response.json()["allowed_classes"] == ["glass", "plastic"]
                    config_response = await client.get(
                        "/api/baskets/SC-ABC123/config"
                    )
                    assert config_response.status_code == 200
                    assert config_response.json()["door_mapping"]["door2"] == "plastic"
                    fleet_response = await client.get("/api/baskets")
                    assert fleet_response.status_code == 200, fleet_response.text
                    basket_row = next(
                        basket
                        for basket in fleet_response.json()["baskets"]
                        if basket["id"] == "SC-ABC123"
                    )
                    assert basket_row["door_mapping"]["door2"] == "plastic"

                    headers = {
                        "Content-Type": "image/jpeg",
                        "X-Basket-ID": "SC-ABC123",
                    }
                    response = await client.post("/scan", content=image_bytes, headers=headers)
                    assert response.status_code == 200, response.text
                    assert response.json()["door"] == "door2"
                    prediction_args = predict_mock.call_args.kwargs
                    assert prediction_args["door_mapping"] == {
                        "door1": "plastic",
                        "door2": "plastic",
                        "door3": "glass",
                    }
                    assert prediction_args["door_fill_ratios"]["door1"] == 0.8
                    assert prediction_args["door_fill_ratios"]["door2"] == 0.2

                    with db.get_db_connection() as conn:
                        conn.execute(
                            "UPDATE baskets SET count_door1 = 2, count_door2 = 2 WHERE id = ?",
                            ("SC-ABC123",),
                        )
                        conn.commit()

                    response = await client.post("/scan", content=image_bytes, headers=headers)
                    assert response.status_code == 200, response.text
                    assert response.json()["door"] == "door1"

                    db.upsert_bin_config(
                        basket_id="SC-ABC123",
                        door_mapping={"door1": None, "door2": None, "door3": "glass"},
                        confidence_thresholds={"plastic": 0.7},
                    )
                    response = await client.post("/scan", content=image_bytes, headers=headers)
                    assert response.status_code == 200, response.text
                    assert response.json()["action"] == "reject"
                    assert response.json()["door"] is None

                    db.upsert_bin_config(
                        basket_id="SC-ABC123",
                        door_mapping={"door1": "plastic", "door2": None, "door3": None},
                        confidence_thresholds={"plastic": 0.99},
                    )
                    response = await client.post("/scan", content=image_bytes, headers=headers)
                    assert response.status_code == 200, response.text
                    assert response.json()["action"] == "reject"
                    assert response.json()["door"] is None

                    with db.get_db_connection() as conn:
                        basket = conn.execute(
                            "SELECT count_reject, last_item_class FROM baskets WHERE id = ?",
                            ("SC-ABC123",),
                        ).fetchone()
                        assert basket["count_reject"] == 2
                        assert basket["last_item_class"] == "plastic"
        finally:
            fleet_settings.DB_PATH = previous_db_path


async def main() -> None:
    with (
        patch.object(db, "get_db_connection", _closed_db_connection),
        patch.object(scan_routes, "get_db_connection", _closed_db_connection),
    ):
        verify_config_schema()
        verify_prediction_door_colors()
        await verify_scan_routing()
    print("Door/class assignment and balanced scan routing checks passed.")


if __name__ == "__main__":
    asyncio.run(main())
