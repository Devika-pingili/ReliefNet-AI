
import json
from math import radians, sin, cos, sqrt, atan2

PRIORITY = {
    "Critical": 1,
    "High": 2,
    "Normal": 3,
    "Low": 4
}


def distance_km(lat1, lon1, lat2, lon2):
    # Do not assume zero distance when coordinates are missing.
    if None in (lat1, lon1, lat2, lon2):
        return None

    lat1 = float(lat1)
    lon1 = float(lon1)
    lat2 = float(lat2)
    lon2 = float(lon2)

    radius = 6371

    dlat = radians(lat2 - lat1)
    dlon = radians(lon2 - lon1)

    a = (
        sin(dlat / 2) ** 2
        + cos(radians(lat1))
        * cos(radians(lat2))
        * sin(dlon / 2) ** 2
    )

    return 2 * radius * atan2(sqrt(a), sqrt(1 - a))


def lambda_handler(event, context):
    try:
        payload = event

        if isinstance(event, dict) and "body" in event:
            payload = event["body"]

            if isinstance(payload, str):
                payload = json.loads(payload)

        requests = payload.get("requests", [])
        points = payload.get("collection_points", [])

        if not isinstance(requests, list) or not isinstance(points, list):
            raise ValueError(
                "requests and collection_points must be lists"
            )

        # Simulate reservations without modifying the real database.
        stock = {
            point["id"]: dict(point.get("inventory", {}))
            for point in points
        }

        ordered = sorted(
            [
                r for r in requests
                if r.get("status", "Pending") == "Pending"
            ],
            key=lambda r: (
                PRIORITY.get(r.get("urgency", "Normal"), 99),
                r.get("created_at", ""),
                r.get("id", 0)
            )
        )

        recommendations = []

        for request in ordered:
            item = request["item"]
            quantity = int(request["quantity"])

            candidates = []

            for point in points:
                available = int(
                    stock[point["id"]].get(item, 0)
                )

                if available < quantity:
                    continue

                distance = distance_km(
                    request.get("latitude"),
                    request.get("longitude"),
                    point.get("latitude"),
                    point.get("longitude")
                )

                stock_score = (
                    available / (available + quantity)
                )

                if distance is not None:
                    distance_score = 1 / (1 + distance)

                    score = (
                        0.6 * stock_score
                        + 0.4 * distance_score
                    )

                    score_basis = "stock_and_distance"
                else:
                    # When location is unknown, rank using stock only.
                    score = stock_score
                    score_basis = "stock_availability_only"

                candidates.append({
                    "collection_point_id": point["id"],
                    "name": point["name"],
                    "location": point.get("location", ""),
                    "available_stock": available,
                    "distance_km": (
                        round(distance, 2)
                        if distance is not None
                        else None
                    ),
                    "distance_available": distance is not None,
                    "match_score": round(score, 4),
                    "score_basis": score_basis
                })

            candidates.sort(
                key=lambda x: x["match_score"],
                reverse=True
            )

            if candidates:
                best = candidates[0]

                # Reserve stock only inside this recommendation simulation.
                stock[best["collection_point_id"]][item] -= quantity

                recommendations.append({
                    "request_id": request["id"],
                    "shelter": request["shelter"],
                    "item": item,
                    "quantity": quantity,
                    "urgency": request.get("urgency", "Normal"),
                    "status": "Recommended",
                    "recommended_collection_point": best,
                    "other_matches": candidates[1:]
                })

            else:
                total_available = sum(
                    int(stock[p["id"]].get(item, 0))
                    for p in points
                )

                recommendations.append({
                    "request_id": request["id"],
                    "shelter": request["shelter"],
                    "item": item,
                    "quantity": quantity,
                    "urgency": request.get("urgency", "Normal"),
                    "status": "Insufficient stock",
                    "total_available_stock": total_available,
                    "shortage": max(
                        0,
                        quantity - total_available
                    )
                })

        result = {
            "engine": "ReliefNet AI Allocation Intelligence",
            "total_pending_requests": len(ordered),
            "recommended": sum(
                1 for r in recommendations
                if r["status"] == "Recommended"
            ),
            "insufficient_stock": sum(
                1 for r in recommendations
                if r["status"] == "Insufficient stock"
            ),
            "recommendations": recommendations,
            "note": (
                "Recommendations only. No real inventory "
                "or requests were changed."
            )
        }

        return {
            "statusCode": 200,
            "headers": {
                "Content-Type": "application/json"
            },
            "body": json.dumps(result)
        }

    except (
        ValueError,
        KeyError,
        TypeError,
        json.JSONDecodeError
    ) as exc:
        return {
            "statusCode": 400,
            "headers": {
                "Content-Type": "application/json"
            },
            "body": json.dumps({
                "error": str(exc)
            })
        }
