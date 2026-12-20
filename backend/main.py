
import os
import sqlite3

from pathlib import Path
from datetime import datetime, timezone, date, timedelta
from math import radians, sin, cos, sqrt, atan2
from typing import Optional

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field, model_validator
from sklearn.ensemble import RandomForestRegressor


# ==================================================
# CONFIGURATION
# ==================================================

BASE_DIR = Path(__file__).resolve().parent

DB_PATH = Path(
    os.environ.get(
        "RELIEFNET_DB_PATH",
        str(BASE_DIR / "reliefnet.db")
    )
)

VALID_ITEMS = [
    "Blankets",
    "Winter Jackets",
    "Sweaters"
]

VALID_URGENCY = [
    "Critical",
    "High",
    "Normal",
    "Low"
]

PRIORITY_ORDER = {
    "Critical": 1,
    "High": 2,
    "Normal": 3,
    "Low": 4
}

app = FastAPI(
    title="ReliefNet AI API",
    description="Smart disaster relief inventory and volunteer management API",
    version="2.3.0"
)

frontend_url = os.environ.get("FRONTEND_URL", "").strip()
cors_origins = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
]
if frontend_url:
    cors_origins.extend(
        origin.strip().rstrip("/")
        for origin in frontend_url.split(",")
        if origin.strip()
    )
else:
    cors_origins.append("*")

app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"]
)


# ==================================================
# DATABASE CONNECTION
# ==================================================

def get_connection():

    DB_PATH.parent.mkdir(parents=True, exist_ok=True)

    conn = sqlite3.connect(
        DB_PATH,
        timeout=15,
        check_same_thread=False
    )

    conn.row_factory = sqlite3.Row

    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA busy_timeout = 15000")

    return conn


# Compatibility with existing tests.
def get_db():
    return get_connection()


def get_collection_point_address_column(conn) -> str:
    cols = {
        row["name"]
        for row in conn.execute("PRAGMA table_info(collection_points)").fetchall()
    }
    return "address" if "address" in cols else "location"


# ==================================================
# DATABASE INITIALIZATION
# ==================================================

def init_db():

    conn = get_connection()

    conn.execute("PRAGMA journal_mode = WAL")

    conn.executescript("""
        CREATE TABLE IF NOT EXISTS collection_points (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            location TEXT NOT NULL,
            latitude REAL,
            longitude REAL,
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS inventory (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            collection_point_id INTEGER NOT NULL,
            item TEXT NOT NULL,
            quantity INTEGER NOT NULL DEFAULT 0,
            updated_at TEXT NOT NULL,
            FOREIGN KEY(collection_point_id)
                REFERENCES collection_points(id),
            UNIQUE(collection_point_id, item)
        );

        CREATE TABLE IF NOT EXISTS shelter_requests (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            shelter TEXT NOT NULL,
            item TEXT NOT NULL,
            quantity INTEGER NOT NULL,
            urgency TEXT NOT NULL,
            latitude REAL,
            longitude REAL,
            status TEXT NOT NULL DEFAULT 'Pending',
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS deliveries (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            request_id INTEGER NOT NULL,
            collection_point_id INTEGER NOT NULL,
            shelter TEXT NOT NULL,
            item TEXT NOT NULL,
            quantity INTEGER NOT NULL,
            status TEXT NOT NULL DEFAULT 'Available',
            volunteer TEXT,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            FOREIGN KEY(request_id)
                REFERENCES shelter_requests(id),
            FOREIGN KEY(collection_point_id)
                REFERENCES collection_points(id)
        );

        CREATE TABLE IF NOT EXISTS volunteers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            phone TEXT,
            created_at TEXT NOT NULL
        );
    """)

    now = datetime.now(timezone.utc).isoformat()

    count = conn.execute(
        "SELECT COUNT(*) FROM collection_points"
    ).fetchone()[0]

    if count == 0:

        cursor = conn.execute("""
            INSERT INTO collection_points
            (name, location, latitude, longitude, created_at)
            VALUES (?, ?, ?, ?, ?)
        """, (
            "Central Collection Point",
            "Hyderabad",
            17.3850,
            78.4867,
            now
        ))

        point_id = cursor.lastrowid

        initial_stock = {
            "Blankets": 850,
            "Winter Jackets": 320,
            "Sweaters": 180
        }

        for item, quantity in initial_stock.items():

            conn.execute("""
                INSERT INTO inventory
                (collection_point_id, item, quantity, updated_at)
                VALUES (?, ?, ?, ?)
            """, (
                point_id,
                item,
                quantity,
                now
            ))

    conn.commit()
    conn.close()


def initialize_database():
    init_db()


init_db()


# ==================================================
# PYDANTIC MODELS
# ==================================================

class ShelterRequest(BaseModel):

    shelter: str = Field(min_length=2)
    item: str
    quantity: int = Field(gt=0)
    urgency: str = "Normal"

    latitude: Optional[float] = None
    longitude: Optional[float] = None


class CollectionPoint(BaseModel):

    name: str = Field(min_length=2)
    location: str = Field(min_length=2)

    latitude: Optional[float] = None
    longitude: Optional[float] = None


class StockUpdate(BaseModel):

    item: str
    quantity: int = Field(ge=0)

    @model_validator(mode="after")
    def validate_item(self):

        if self.item not in VALID_ITEMS:
            raise ValueError("Invalid inventory item")

        return self


class VolunteerClaim(BaseModel):

    volunteer: str = Field(min_length=2)


class VolunteerCompletion(BaseModel):

    volunteer: str = Field(min_length=2)


class RequestUpdate(BaseModel):

    shelter: Optional[str] = None
    item: Optional[str] = None
    quantity: Optional[int] = None
    urgency: Optional[str] = None

    latitude: Optional[float] = None
    longitude: Optional[float] = None

    @model_validator(mode="after")
    def validate_fields(self):

        fields = self.model_fields_set

        if "item" in fields and self.item not in VALID_ITEMS:
            raise ValueError("Invalid inventory item")

        if "urgency" in fields and self.urgency not in VALID_URGENCY:
            raise ValueError("Invalid urgency level")

        if "quantity" in fields:
            if self.quantity is None or self.quantity <= 0:
                raise ValueError("Quantity must be greater than zero")

        if "shelter" in fields:
            if self.shelter is None or len(self.shelter.strip()) < 2:
                raise ValueError("Invalid shelter name")

        if ("latitude" in fields) != ("longitude" in fields):
            raise ValueError(
                "Latitude and longitude must be updated together"
            )

        return self


# ==================================================
# HELPER FUNCTIONS
# ==================================================

def now_utc():
    return datetime.now(timezone.utc).isoformat()


def calculate_distance(lat1, lon1, lat2, lon2):

    if None in (lat1, lon1, lat2, lon2):
        return 999999

    radius = 6371

    dlat = radians(lat2 - lat1)
    dlon = radians(lon2 - lon1)

    a = (
        sin(dlat / 2) ** 2
        + cos(radians(lat1))
        * cos(radians(lat2))
        * sin(dlon / 2) ** 2
    )

    c = 2 * atan2(
        sqrt(a),
        sqrt(1 - a)
    )

    return radius * c


def get_request_dict(row):
    return dict(row)


def get_delivery_dict(row):
    return dict(row)


# ==================================================
# HOME AND HEALTH
# ==================================================

@app.get("/")
def home():

    return {
        "message": "ReliefNet AI API is running",
        "version": "2.3.0"
    }


@app.get("/health")
def health():

    try:

        conn = get_connection()
        conn.execute("SELECT 1")
        conn.close()

        return {
            "status": "healthy",
            "database": "connected"
        }

    except Exception as error:

        raise HTTPException(
            status_code=500,
            detail=str(error)
        )


# ==================================================
# INVENTORY
# ==================================================

@app.get("/inventory")
def get_inventory():

    conn = get_connection()

    rows = conn.execute("""
        SELECT item, SUM(quantity) AS quantity
        FROM inventory
        GROUP BY item
    """).fetchall()

    conn.close()

    result = {
        item: 0 for item in VALID_ITEMS
    }

    for row in rows:
        result[row["item"]] = row["quantity"]

    return result


@app.get("/inventory/details")
def get_inventory_details():

    conn = get_connection()
    addr_col = get_collection_point_address_column(conn)

    rows = conn.execute(f"""
        SELECT
            i.id,
            i.collection_point_id,
            cp.name AS collection_point,
            cp.{addr_col} AS location,
            i.item,
            i.quantity,
            i.updated_at
        FROM inventory i
        JOIN collection_points cp
            ON cp.id = i.collection_point_id
        ORDER BY cp.name, i.item
    """).fetchall()

    conn.close()

    return [dict(row) for row in rows]


@app.get("/inventory/alerts")
def inventory_alerts():

    conn = get_connection()
    addr_col = get_collection_point_address_column(conn)

    rows = conn.execute(f"""
        SELECT
            i.id,
            i.item,
            i.quantity,
            cp.name AS collection_point,
            cp.{addr_col} AS location
        FROM inventory i
        JOIN collection_points cp
            ON cp.id = i.collection_point_id
        ORDER BY i.quantity ASC
    """).fetchall()

    conn.close()

    alerts = []

    for row in rows:

        quantity = row["quantity"]

        if quantity <= 50:
            status = "Critical"
        elif quantity <= 150:
            status = "Low"
        else:
            status = "Healthy"

        alerts.append({
            **dict(row),
            "status": status
        })

    critical_count = sum(
        1 for x in alerts if x["status"] == "Critical"
    )
    low_count = sum(
        1 for x in alerts if x["status"] == "Low"
    )
    healthy_count = sum(
        1 for x in alerts if x["status"] == "Healthy"
    )

    return {
        "alerts": alerts,
        "total": len(alerts),
        "critical": critical_count,
        "low": low_count,
        "healthy": healthy_count,
        "total_items_monitored": len(alerts),
        "critical_items": critical_count,
        "low_stock_items": low_count,
        "healthy_items": healthy_count,
    }


@app.get("/collection-points/{point_id}/inventory")
def get_point_inventory(point_id: int):

    conn = get_connection()

    point = conn.execute("""
        SELECT * FROM collection_points
        WHERE id = ?
    """, (point_id,)).fetchone()

    if not point:

        conn.close()

        raise HTTPException(
            status_code=404,
            detail="Collection point not found"
        )

    rows = conn.execute("""
        SELECT * FROM inventory
        WHERE collection_point_id = ?
    """, (point_id,)).fetchall()

    conn.close()

    return {
        "collection_point": dict(point),
        "inventory": [dict(row) for row in rows]
    }


# ==================================================
# COLLECTION POINTS
# ==================================================

@app.get("/collection-points")
def get_collection_points():

    conn = get_connection()

    points = conn.execute("""
        SELECT * FROM collection_points
        ORDER BY id
    """).fetchall()

    inventory_rows = conn.execute("""
        SELECT collection_point_id, item, quantity
        FROM inventory
    """).fetchall()

    conn.close()

    inventory_by_point = {}
    for row in inventory_rows:
        pid = row["collection_point_id"]
        if pid not in inventory_by_point:
            inventory_by_point[pid] = {item: 0 for item in VALID_ITEMS}
        inventory_by_point[pid][row["item"]] = row["quantity"]

    result = []
    for point in points:
        point_dict = dict(point)
        point_dict["inventory"] = inventory_by_point.get(
            point["id"],
            {item: 0 for item in VALID_ITEMS}
        )
        result.append(point_dict)

    return result


@app.post("/collection-points")
def create_collection_point(point: CollectionPoint):

    if (point.latitude is None) != (point.longitude is None):
        raise HTTPException(
            status_code=400,
            detail="Latitude and longitude must be provided together"
        )

    conn = get_connection()
    now = now_utc()

    cursor = conn.execute("""
        INSERT INTO collection_points
        (name, location, latitude, longitude, created_at)
        VALUES (?, ?, ?, ?, ?)
    """, (
        point.name,
        point.location,
        point.latitude,
        point.longitude,
        now
    ))

    point_id = cursor.lastrowid

    for item in VALID_ITEMS:

        conn.execute("""
            INSERT INTO inventory
            (collection_point_id, item, quantity, updated_at)
            VALUES (?, ?, 0, ?)
        """, (
            point_id,
            item,
            now
        ))

    conn.commit()
    conn.close()

    return {
        "message": "Collection point created successfully",
        "id": point_id
    }


@app.post("/collection-points/{point_id}/stock")
def update_stock(point_id: int, stock: StockUpdate):

    conn = get_connection()

    point = conn.execute("""
        SELECT id FROM collection_points
        WHERE id = ?
    """, (point_id,)).fetchone()

    if not point:

        conn.close()

        raise HTTPException(
            status_code=404,
            detail="Collection point not found"
        )

    conn.execute("""
        UPDATE inventory
        SET quantity = ?, updated_at = ?
        WHERE collection_point_id = ?
        AND item = ?
    """, (
        stock.quantity,
        now_utc(),
        point_id,
        stock.item
    ))

    conn.commit()
    conn.close()

    return {
        "message": "Inventory updated successfully"
    }


# ==================================================
# SHELTER REQUESTS
# ==================================================

@app.get("/requests")
def get_requests():

    conn = get_connection()

    rows = conn.execute("""
        SELECT * FROM shelter_requests
        ORDER BY created_at DESC
    """).fetchall()

    conn.close()

    return [dict(row) for row in rows]


@app.get("/requests/priority-queue")
def priority_queue():

    conn = get_connection()

    rows = conn.execute("""
        SELECT * FROM shelter_requests
        WHERE status = 'Pending'
    """).fetchall()

    conn.close()

    requests = [dict(row) for row in rows]

    requests.sort(
        key=lambda x: (
            PRIORITY_ORDER.get(x["urgency"], 99),
            x["created_at"]
        )
    )

    return {
        "total_pending": len(requests),
        "priority_order": requests
    }


@app.post("/requests")
def create_request(request: ShelterRequest):

    if request.item not in VALID_ITEMS:
        raise HTTPException(
            status_code=400,
            detail="Invalid inventory item"
        )

    if request.urgency not in VALID_URGENCY:
        raise HTTPException(
            status_code=400,
            detail="Invalid urgency level"
        )

    if (request.latitude is None) != (request.longitude is None):
        raise HTTPException(
            status_code=400,
            detail="Latitude and longitude must be provided together"
        )

    conn = get_connection()
    now = now_utc()

    cursor = conn.execute("""
        INSERT INTO shelter_requests
        (
            shelter,
            item,
            quantity,
            urgency,
            latitude,
            longitude,
            status,
            created_at,
            updated_at
        )
        VALUES (?, ?, ?, ?, ?, ?, 'Pending', ?, ?)
    """, (
        request.shelter,
        request.item,
        request.quantity,
        request.urgency,
        request.latitude,
        request.longitude,
        now,
        now
    ))

    request_id = cursor.lastrowid

    row = conn.execute("""
        SELECT * FROM shelter_requests
        WHERE id = ?
    """, (request_id,)).fetchone()

    conn.commit()
    conn.close()

    return dict(row)


@app.put("/requests/{request_id}")
def update_request(
    request_id: int,
    request: RequestUpdate
):

    updates = request.model_dump(exclude_unset=True)

    if not updates:
        raise HTTPException(
            status_code=400,
            detail="No update fields provided"
        )

    conn = get_connection()

    existing = conn.execute("""
        SELECT * FROM shelter_requests
        WHERE id = ?
    """, (request_id,)).fetchone()

    if not existing:

        conn.close()

        raise HTTPException(
            status_code=404,
            detail="Request not found"
        )

    if existing["status"] != "Pending":

        conn.close()

        raise HTTPException(
            status_code=409,
            detail="Only pending requests can be updated"
        )

    updates["updated_at"] = now_utc()

    set_clause = ", ".join(
        f"{field} = ?" for field in updates
    )

    values = list(updates.values())
    values.append(request_id)

    conn.execute(
        f"""
        UPDATE shelter_requests
        SET {set_clause}
        WHERE id = ?
        """,
        values
    )

    updated = conn.execute("""
        SELECT * FROM shelter_requests
        WHERE id = ?
    """, (request_id,)).fetchone()

    conn.commit()
    conn.close()

    return dict(updated)


@app.delete("/requests/{request_id}")
def cancel_request(request_id: int):

    conn = get_connection()

    try:

        conn.execute("BEGIN IMMEDIATE")

        request = conn.execute("""
            SELECT * FROM shelter_requests
            WHERE id = ?
        """, (request_id,)).fetchone()

        if not request:
            raise HTTPException(
                status_code=404,
                detail="Request not found"
            )

        if request["status"] != "Pending":
            raise HTTPException(
                status_code=409,
                detail="Only pending requests can be cancelled"
            )

        conn.execute("""
            UPDATE shelter_requests
            SET status = 'Cancelled',
                updated_at = ?
            WHERE id = ?
        """, (
            now_utc(),
            request_id
        ))

        conn.commit()

        return {
            "message": "Request cancelled successfully"
        }

    except HTTPException:
        conn.rollback()
        raise

    except Exception:
        conn.rollback()
        raise

    finally:
        conn.close()


# ==================================================
# COLLECTION POINT MATCHING
# ==================================================

@app.get("/requests/{request_id}/matches")
def match_collection_points(request_id: int):

    conn = get_connection()

    request = conn.execute("""
        SELECT * FROM shelter_requests
        WHERE id = ?
    """, (request_id,)).fetchone()

    if not request:

        conn.close()

        raise HTTPException(
            status_code=404,
            detail="Request not found"
        )

    points = conn.execute("""
        SELECT
            cp.*,
            i.quantity
        FROM collection_points cp
        JOIN inventory i
            ON cp.id = i.collection_point_id
        WHERE i.item = ?
        AND i.quantity >= ?
    """, (
        request["item"],
        request["quantity"]
    )).fetchall()

    matches = []

    for point in points:

        distance = calculate_distance(
            request["latitude"],
            request["longitude"],
            point["latitude"],
            point["longitude"]
        )

        stock_score = point["quantity"] / (
            point["quantity"] + request["quantity"]
        )

        distance_score = 1 / (1 + distance)

        score = (
            0.6 * stock_score
            + 0.4 * distance_score
        )

        matches.append({
            "collection_point_id": point["id"],
            "name": point["name"],
            "location": point["location"],
            "available_stock": point["quantity"],
            "distance_km": round(distance, 2),
            "match_score": round(score, 4)
        })

    conn.close()

    matches.sort(
        key=lambda x: x["match_score"],
        reverse=True
    )

    return {
        "request_id": request_id,
        "matches": matches
    }


# ==================================================
# INVENTORY ALLOCATION
# ==================================================

@app.post("/requests/{request_id}/allocate")
def allocate_inventory(request_id: int):

    conn = get_connection()

    try:

        conn.execute("BEGIN IMMEDIATE")

        request = conn.execute("""
            SELECT * FROM shelter_requests
            WHERE id = ?
        """, (request_id,)).fetchone()

        if not request:
            raise HTTPException(
                status_code=404,
                detail="Request not found"
            )

        if request["status"] != "Pending":
            raise HTTPException(
                status_code=409,
                detail="Request is not pending"
            )

        points = conn.execute("""
            SELECT
                cp.*,
                i.quantity
            FROM collection_points cp
            JOIN inventory i
                ON cp.id = i.collection_point_id
            WHERE i.item = ?
            AND i.quantity >= ?
        """, (
            request["item"],
            request["quantity"]
        )).fetchall()

        if not points:
            raise HTTPException(
                status_code=400,
                detail="Insufficient inventory at all collection points"
            )

        best_point = None
        best_score = -1

        for point in points:

            distance = calculate_distance(
                request["latitude"],
                request["longitude"],
                point["latitude"],
                point["longitude"]
            )

            stock_score = point["quantity"] / (
                point["quantity"] + request["quantity"]
            )

            distance_score = 1 / (1 + distance)

            score = (
                0.6 * stock_score
                + 0.4 * distance_score
            )

            if score > best_score:
                best_score = score
                best_point = point

        stock_before = best_point["quantity"]
        quantity = request["quantity"]
        remaining_stock = stock_before - quantity
        now = now_utc()

        update = conn.execute("""
            UPDATE inventory
            SET quantity = quantity - ?,
                updated_at = ?
            WHERE collection_point_id = ?
            AND item = ?
            AND quantity >= ?
        """, (
            quantity,
            now,
            best_point["id"],
            request["item"],
            quantity
        ))

        if update.rowcount != 1:
            raise HTTPException(
                status_code=409,
                detail="Inventory changed; retry allocation"
            )

        cursor = conn.execute("""
            INSERT INTO deliveries
            (
                request_id,
                collection_point_id,
                shelter,
                item,
                quantity,
                status,
                volunteer,
                created_at,
                updated_at
            )
            VALUES (?, ?, ?, ?, ?, 'Available', NULL, ?, ?)
        """, (
            request_id,
            best_point["id"],
            request["shelter"],
            request["item"],
            quantity,
            now,
            now
        ))

        delivery_id = cursor.lastrowid

        conn.execute("""
            UPDATE shelter_requests
            SET status = 'Allocated',
                updated_at = ?
            WHERE id = ?
        """, (
            now,
            request_id
        ))

        delivery = conn.execute("""
            SELECT * FROM deliveries
            WHERE id = ?
        """, (delivery_id,)).fetchone()

        conn.commit()

        return {
            "message": "Inventory allocated successfully",
            "delivery": dict(delivery),
            "allocation_details": {
                "available_stock_before": stock_before,
                "allocated_quantity": quantity,
                "remaining_stock": remaining_stock
            }
        }

    except HTTPException:
        conn.rollback()
        raise

    except Exception:
        conn.rollback()
        raise

    finally:
        conn.close()


# ==================================================
# DELIVERIES
# ==================================================

@app.get("/deliveries")
def get_deliveries():

    conn = get_connection()

    rows = conn.execute("""
        SELECT * FROM deliveries
        ORDER BY id DESC
    """).fetchall()

    conn.close()

    return [dict(row) for row in rows]


@app.post("/deliveries/{delivery_id}/claim")
def claim_delivery(
    delivery_id: int,
    claim: VolunteerClaim
):

    conn = get_connection()

    try:

        conn.execute("BEGIN IMMEDIATE")

        delivery = conn.execute("""
            SELECT * FROM deliveries
            WHERE id = ?
        """, (delivery_id,)).fetchone()

        if not delivery:
            raise HTTPException(
                status_code=404,
                detail="Delivery not found"
            )

        if delivery["status"] != "Available":
            raise HTTPException(
                status_code=409,
                detail="Delivery already claimed"
            )

        now = now_utc()

        conn.execute("""
            INSERT INTO volunteers
            (name, phone, created_at)
            VALUES (?, NULL, ?)
        """, (
            claim.volunteer,
            now
        ))

        update = conn.execute("""
            UPDATE deliveries
            SET status = 'Claimed',
                volunteer = ?,
                updated_at = ?
            WHERE id = ?
            AND status = 'Available'
        """, (
            claim.volunteer,
            now,
            delivery_id
        ))

        if update.rowcount != 1:
            raise HTTPException(
                status_code=409,
                detail="Delivery already claimed"
            )

        updated_delivery = conn.execute("""
            SELECT * FROM deliveries
            WHERE id = ?
        """, (delivery_id,)).fetchone()

        conn.commit()

        return {
            "message": "Delivery claimed successfully",
            "delivery": dict(updated_delivery)
        }

    except HTTPException:
        conn.rollback()
        raise

    except Exception:
        conn.rollback()
        raise

    finally:
        conn.close()


@app.post("/deliveries/{delivery_id}/complete")
def complete_delivery(
    delivery_id: int,
    completion: VolunteerCompletion
):

    conn = get_connection()

    try:

        conn.execute("BEGIN IMMEDIATE")

        delivery = conn.execute("""
            SELECT * FROM deliveries
            WHERE id = ?
        """, (delivery_id,)).fetchone()

        if not delivery:
            raise HTTPException(
                status_code=404,
                detail="Delivery not found"
            )

        if delivery["status"] == "Completed":
            raise HTTPException(
                status_code=409,
                detail="Delivery already completed"
            )

        if delivery["status"] != "Claimed":
            raise HTTPException(
                status_code=409,
                detail="Delivery must be claimed first"
            )

        if delivery["volunteer"] != completion.volunteer:
            raise HTTPException(
                status_code=403,
                detail="Only the assigned volunteer can complete this delivery"
            )

        conn.execute("""
            UPDATE deliveries
            SET status = 'Completed',
                updated_at = ?
            WHERE id = ?
        """, (
            now_utc(),
            delivery_id
        ))

        updated_delivery = conn.execute("""
            SELECT * FROM deliveries
            WHERE id = ?
        """, (delivery_id,)).fetchone()

        conn.commit()

        return {
            "message": "Delivery completed successfully",
            "delivery": dict(updated_delivery)
        }

    except HTTPException:
        conn.rollback()
        raise

    except Exception:
        conn.rollback()
        raise

    finally:
        conn.close()


# ==================================================
# VOLUNTEERS
# ==================================================

@app.get("/volunteers")
def get_volunteers():

    conn = get_connection()

    rows = conn.execute("""
        SELECT
            v.name,
            COUNT(d.id) AS total_deliveries,
            COUNT(d.id) AS total_claims,
            COALESCE(
                SUM(
                    CASE
                        WHEN d.status = 'Completed' THEN 1
                        ELSE 0
                    END
                ),
                0
            ) AS completed_deliveries
        FROM volunteers v
        LEFT JOIN deliveries d
            ON d.volunteer = v.name
        GROUP BY v.name
        ORDER BY v.name
    """).fetchall()

    conn.close()

    return [dict(row) for row in rows]


# ==================================================
# AI DEMAND FORECASTING
# ==================================================

def build_forecast_features(values, current_index):

    previous_7_days = values[
        current_index - 7:current_index
    ]

    return [
        values[current_index - 1],
        values[current_index - 7],
        sum(previous_7_days) / 7
    ]


URGENCY_WEIGHTS = {
    "Critical": 1.5,
    "High": 1.25,
    "Normal": 1.0,
    "Low": 0.75,
}


def build_cold_start_forecast(conn, item, history_days, days_with_requests):

    pending_rows = conn.execute("""
        SELECT quantity, urgency
        FROM shelter_requests
        WHERE item = ?
        AND status = 'Pending'
    """, (item,)).fetchall()

    recent_demand = conn.execute("""
        SELECT COALESCE(SUM(quantity), 0) AS total
        FROM shelter_requests
        WHERE item = ?
        AND status != 'Cancelled'
    """, (item,)).fetchone()["total"]

    available_inventory = conn.execute("""
        SELECT COALESCE(SUM(quantity), 0) AS total
        FROM inventory
        WHERE item = ?
    """, (item,)).fetchone()["total"]

    pending_units = sum(row["quantity"] for row in pending_rows)
    weighted_pending = sum(
        row["quantity"] * URGENCY_WEIGHTS.get(row["urgency"], 1.0)
        for row in pending_rows
    )

    if weighted_pending == 0 and recent_demand == 0:
        return {
            "item": item,
            "status": "insufficient_history",
            "forecast_method": "cold_start_baseline",
            "model": "ColdStartBaseline",
            "confidence": "low",
            "history_days": history_days,
            "days_with_requests": days_with_requests,
            "minimum_history_days": 21,
            "available_inventory": available_inventory,
            "forecast_days": 7,
            "forecast": [],
            "total_predicted_demand": 0,
            "message": "No pending or historical request data available to estimate demand.",
            "explanation": (
                "No pending or historical requests exist for this item. "
                "Unable to estimate demand without inventing values."
            ),
        }

    daily_from_pending = weighted_pending / 7.0
    daily_from_history = (recent_demand / max(1, history_days)) if history_days > 0 else 0.0
    base_daily = max(1, round(max(daily_from_pending, daily_from_history)))

    today = date.today()
    forecast_results = [
        {
            "date": (today + timedelta(days=day)).isoformat(),
            "predicted_demand": base_daily,
        }
        for day in range(1, 8)
    ]

    confidence = "medium" if (days_with_requests >= 3 or len(pending_rows) >= 2) else "low"
    explanation = (
        f"Cold-start baseline estimate derived from {len(pending_rows)} pending request(s) "
        f"({pending_units} units), {recent_demand} recent requested unit(s), and "
        f"{available_inventory} unit(s) in stock. Not a trained ML prediction."
    )

    return {
        "item": item,
        "status": "forecast_available",
        "forecast_method": "cold_start_baseline",
        "model": "ColdStartBaseline",
        "confidence": confidence,
        "history_days": history_days,
        "days_with_requests": days_with_requests,
        "minimum_history_days": 21,
        "available_inventory": available_inventory,
        "forecast_days": 7,
        "forecast": forecast_results,
        "total_predicted_demand": sum(x["predicted_demand"] for x in forecast_results),
        "message": explanation,
        "explanation": explanation,
    }


@app.get("/forecast/demand")
def forecast_demand():

    conn = get_connection()

    results = []

    for item in VALID_ITEMS:

        rows = conn.execute("""
            SELECT
                DATE(created_at) AS request_date,
                SUM(quantity) AS total_quantity
            FROM shelter_requests
            WHERE item = ?
            AND status != 'Cancelled'
            GROUP BY DATE(created_at)
            ORDER BY request_date
        """, (item,)).fetchall()

        if not rows:

            results.append(build_cold_start_forecast(conn, item, 0, 0))

            continue

        daily_data = {
            row["request_date"]: row["total_quantity"]
            for row in rows
        }

        first_date = date.fromisoformat(
            min(daily_data.keys())
        )

        last_date = date.fromisoformat(
            max(daily_data.keys())
        )

        values = []
        dates = []

        current_date = first_date

        while current_date <= last_date:

            values.append(
                daily_data.get(
                    current_date.isoformat(),
                    0
                )
            )

            dates.append(current_date)

            current_date += timedelta(days=1)

        history_days = len(values)

        days_with_requests = sum(
            1 for value in values if value > 0
        )

        if history_days < 21 or days_with_requests < 5:

            results.append(build_cold_start_forecast(conn, item, history_days, days_with_requests))

            continue

        samples = []
        targets = []

        for index in range(7, len(values)):

            features = build_forecast_features(
                values,
                index
            )

            features.append(
                dates[index].weekday()
            )

            samples.append(features)
            targets.append(values[index])

        if len(samples) < 14:

            results.append(build_cold_start_forecast(conn, item, history_days, days_with_requests))

            continue

        split_index = max(
            1,
            len(samples) - 7
        )

        X_train = samples[:split_index]
        y_train = targets[:split_index]

        X_test = samples[split_index:]
        y_test = targets[split_index:]

        validation_model = RandomForestRegressor(
            n_estimators=150,
            max_depth=5,
            min_samples_leaf=1,
            random_state=42
        )

        validation_model.fit(X_train, y_train)

        predictions = validation_model.predict(X_test)

        mae = sum(
            abs(actual - predicted)
            for actual, predicted in zip(
                y_test,
                predictions
            )
        ) / len(y_test)

        model = RandomForestRegressor(
            n_estimators=150,
            max_depth=5,
            min_samples_leaf=1,
            random_state=42
        )

        model.fit(samples, targets)

        future_values = values.copy()
        forecast_results = []

        for day in range(1, 8):

            next_index = len(future_values)

            features = build_forecast_features(
                future_values,
                next_index
            )

            next_date = last_date + timedelta(days=day)

            features.append(next_date.weekday())

            predicted = float(
                model.predict([features])[0]
            )

            predicted = max(0, round(predicted))

            future_values.append(predicted)

            forecast_results.append({
                "date": next_date.isoformat(),
                "predicted_demand": predicted
            })

        rf_confidence = "high" if mae <= 10 else "medium"
        rf_explanation = (
            f"Trained RandomForestRegressor on {len(samples)} daily samples "
            f"across {history_days} calendar days (validation MAE: {round(mae, 2)} units)."
        )

        results.append({
            "item": item,
            "status": "forecast_available",
            "forecast_method": "random_forest",
            "confidence": rf_confidence,
            "history_days": history_days,
            "days_with_requests": days_with_requests,
            "minimum_history_days": 21,
            "training_samples": len(samples),
            "model": "RandomForestRegressor",
            "validation_mae": round(mae, 2),
            "forecast_days": 7,
            "forecast": forecast_results,
            "total_predicted_demand": sum(
                x["predicted_demand"]
                for x in forecast_results
            ),
            "message": rf_explanation,
            "explanation": rf_explanation,
        })

    conn.close()

    return {
        "message": "Demand forecasting analysis completed",
        "forecast_results": results
    }


# ==================================================
# AWS LAMBDA RELIEF RECOMMENDATIONS
# ==================================================

@app.get("/aws/relief-recommendations")
def aws_relief_recommendations():

    import json
    from urllib.request import Request, urlopen
    from urllib.error import HTTPError, URLError

    conn = get_connection()

    try:
        requests = [
            dict(row) for row in conn.execute("""
                SELECT * FROM shelter_requests
                WHERE status = 'Pending'
            """).fetchall()
        ]

        points = [
            dict(row) for row in conn.execute("""
                SELECT * FROM collection_points
                ORDER BY id
            """).fetchall()
        ]

        stock_rows = conn.execute("""
            SELECT collection_point_id, item, quantity
            FROM inventory
        """).fetchall()

    finally:
        conn.close()

    inventory_by_point = {
        point["id"]: {item: 0 for item in VALID_ITEMS}
        for point in points
    }

    for row in stock_rows:
        inventory_by_point[row["collection_point_id"]][row["item"]] = row["quantity"]

    for point in points:
        point["inventory"] = inventory_by_point[point["id"]]

    payload = {
        "requests": requests,
        "collection_points": points
    }

    lambda_url = os.environ.get("RELIEFNET_LAMBDA_URL", "").strip()

    if lambda_url:
        req = Request(
            lambda_url,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST"
        )

        try:
            with urlopen(req, timeout=20) as response:
                result = json.loads(response.read().decode("utf-8"))
                if not isinstance(result, dict):
                    raise HTTPException(
                        status_code=502,
                        detail="Invalid JSON response from AWS Lambda"
                    )
                result.setdefault("engine", "aws_lambda")
                return result

        except HTTPError as exc:
            raise HTTPException(
                status_code=502,
                detail=f"AWS Lambda returned HTTP {exc.code}"
            )

        except URLError as exc:
            raise HTTPException(
                status_code=502,
                detail=f"Could not connect to AWS Lambda: {exc.reason}"
            )

        except json.JSONDecodeError:
            raise HTTPException(
                status_code=502,
                detail="Invalid JSON response from AWS Lambda"
            )

    # In-process fallback using aws/src/app.py when RELIEFNET_LAMBDA_URL is not configured.
    import importlib.util

    lambda_module_path = BASE_DIR.parent / "aws" / "src" / "app.py"
    if not lambda_module_path.exists():
        raise HTTPException(
            status_code=500,
            detail="Allocation engine module not found"
        )

    spec = importlib.util.spec_from_file_location(
        "reliefnet_aws_lambda",
        str(lambda_module_path)
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    try:
        lambda_resp = module.lambda_handler(payload, None)
        if not isinstance(lambda_resp, dict) or "statusCode" not in lambda_resp:
            raise HTTPException(
                status_code=502,
                detail="Invalid response from in-process allocation engine"
            )

        status_code = lambda_resp.get("statusCode")
        body = lambda_resp.get("body", "{}")
        parsed = json.loads(body) if isinstance(body, str) else body

        if status_code != 200:
            error_msg = (
                parsed.get("error")
                if isinstance(parsed, dict)
                else "Allocation engine error"
            )
            raise HTTPException(
                status_code=502,
                detail=f"In-process allocation engine error: {error_msg}"
            )

        if not isinstance(parsed, dict):
            raise HTTPException(
                status_code=502,
                detail="Invalid body format from in-process allocation engine"
            )

        parsed["engine"] = "in_process_fallback"
        return parsed

    except HTTPException:
        raise

    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"In-process allocation engine failed: {str(exc)}"
        )
