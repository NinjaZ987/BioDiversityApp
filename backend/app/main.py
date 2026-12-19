import json
from typing import Optional

from fastapi import Depends, FastAPI, File, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas import (
    MemberAdd,
    ObservationCreate,
    ProjectCreate,
    UserLogin,
    UserRegister,
)
from app.security import (
    create_access_token,
    get_current_user,
    hash_password,
    require_project_role,
    verify_password,
)
from app.storage import presigned_url, upload_observation_photo

app = FastAPI(title="Biodiversity Mapping API", version="1.0.0")

# Allow Vue web app + Capacitor iOS/Android origins
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "capacitor://localhost",
        "http://localhost",
        "https://localhost",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _attach_photo_urls(detail_raw) -> dict:
    detail = json.loads(detail_raw) if isinstance(detail_raw, str) else (detail_raw or {})
    photos = detail.get("photos", [])
    detail["photos"] = [
        {
            **p,
            "url": presigned_url(p["key"]),
            "thumbnail_url": presigned_url(p["thumbnail_key"]),
        }
        for p in photos
    ]
    return detail


# -------------------- AUTH --------------------

@app.post("/api/v1/auth/register", status_code=201)
def register(body: UserRegister, db: Session = Depends(get_db)):
    try:
        res = db.execute(
            text(
                """
                INSERT INTO users (email, password_hash, display_name)
                VALUES (:email, :hash, :name)
                """
            ),
            {
                "email": body.email.lower(),
                "hash": hash_password(body.password),
                "name": body.display_name,
            },
        )
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Email already registered")

    token = create_access_token(res.lastrowid, body.email.lower())
    return {"access_token": token, "token_type": "bearer", "user_id": res.lastrowid}


@app.post("/api/v1/auth/login")
def login(body: UserLogin, db: Session = Depends(get_db)):
    user = db.execute(
        text("SELECT id, email, password_hash, display_name FROM users WHERE email = :email"),
        {"email": body.email.lower()},
    ).mappings().first()

    if not user or not verify_password(body.password, user["password_hash"]):
        raise HTTPException(status_code=401, detail="Invalid credentials")

    token = create_access_token(user["id"], user["email"])
    return {
        "access_token": token,
        "token_type": "bearer",
        "user": {
            "id": user["id"],
            "email": user["email"],
            "display_name": user["display_name"],
        },
    }


# -------------------- PROJECTS & MEMBERS --------------------

@app.post("/api/v1/projects", status_code=201)
def create_project(
    body: ProjectCreate,
    user: dict = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    res = db.execute(
        text(
            """
            INSERT INTO projects (name, description, owner_id, is_public)
            VALUES (:name, :desc, :uid, :is_public)
            """
        ),
        {
            "name": body.name,
            "desc": body.description,
            "uid": user["id"],
            "is_public": int(body.is_public),
        },
    )
    project_id = res.lastrowid

    db.execute(
        text(
            """
            INSERT INTO project_members (project_id, user_id, role)
            VALUES (:pid, :uid, 'owner')
            """
        ),
        {"pid": project_id, "uid": user["id"]},
    )
    db.commit()
    return {"id": project_id, "name": body.name, "role": "owner"}


@app.get("/api/v1/projects")
def list_projects(
    user: dict = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = db.execute(
        text(
            """
            SELECT p.id, p.name, p.description, p.is_public, p.created_at, pm.role
            FROM projects p
            JOIN project_members pm ON pm.project_id = p.id
            WHERE pm.user_id = :uid
            ORDER BY p.created_at DESC
            """
        ),
        {"uid": user["id"]},
    ).mappings().all()
    return [dict(r) for r in rows]


@app.post("/api/v1/projects/{project_id}/members", status_code=201)
def add_project_member(
    project_id: int,
    body: MemberAdd,
    _auth=Depends(require_project_role(["owner"])),
    db: Session = Depends(get_db),
):
    target = db.execute(
        text("SELECT id, display_name FROM users WHERE email = :email"),
        {"email": body.email.lower()},
    ).mappings().first()
    if not target:
        raise HTTPException(status_code=404, detail="User with this email not found")

    db.execute(
        text(
            """
            INSERT INTO project_members (project_id, user_id, role)
            VALUES (:pid, :uid, :role)
            ON DUPLICATE KEY UPDATE role = VALUES(role)
            """
        ),
        {"pid": project_id, "uid": target["id"], "role": body.role},
    )
    db.commit()
    return {"project_id": project_id, "user_id": target["id"], "role": body.role}


# -------------------- OBSERVATIONS --------------------

@app.post("/api/v1/projects/{project_id}/observations", status_code=201)
def create_observation(
    project_id: int,
    body: ObservationCreate,
    auth=Depends(require_project_role(["owner", "editor"])),
    db: Session = Depends(get_db),
):
    # MySQL 8 SRID 4326 expects POINT(latitude, longitude)
    res = db.execute(
        text(
            """
            INSERT INTO observations (
                project_id, user_id, location, suggested_species,
                common_name, taxon_group, notes, detail, observed_at
            )
            VALUES (
                :pid, :uid, ST_SRID(POINT(:lon, :lat), 4326), :species,
                :common, :taxon, :notes, :detail, :obs_at
            )
            """
        ),
        {
            "pid": project_id,
            "uid": auth["user"]["id"],
            "lat": body.latitude,
            "lon": body.longitude,
            "species": body.suggested_species,
            "common": body.common_name,
            "taxon": body.taxon_group,
            "notes": body.notes,
            "detail": json.dumps(body.detail or {}),
            "obs_at": body.observed_at,
        },
    )
    db.commit()
    return {"id": res.lastrowid, "project_id": project_id}


@app.post("/api/v1/projects/{project_id}/observations/{obs_id}/photos", status_code=201)
async def upload_photo(
    project_id: int,
    obs_id: int,
    file: UploadFile = File(...),
    _auth=Depends(require_project_role(["owner", "editor"])),
    db: Session = Depends(get_db),
):
    obs = db.execute(
        text("SELECT id, detail FROM observations WHERE id = :oid AND project_id = :pid"),
        {"oid": obs_id, "pid": project_id},
    ).mappings().first()
    if not obs:
        raise HTTPException(status_code=404, detail="Observation not found")

    file_bytes = await file.read()
    photo_meta = upload_observation_photo(file_bytes, project_id, obs_id)

    detail = json.loads(obs["detail"]) if isinstance(obs["detail"], str) else (obs["detail"] or {})
    photos = detail.get("photos", [])
    photos.append(photo_meta)
    detail["photos"] = photos

    db.execute(
        text("UPDATE observations SET detail = :detail WHERE id = :oid"),
        {"detail": json.dumps(detail), "oid": obs_id},
    )
    db.commit()

    return {
        **photo_meta,
        "url": presigned_url(photo_meta["key"]),
        "thumbnail_url": presigned_url(photo_meta["thumbnail_key"]),
    }


@app.get("/api/v1/projects/{project_id}/observations")
def list_observations_table(
    project_id: int,
    page: int = Query(1, ge=1),
    limit: int = Query(50, ge=1, le=200),
    taxon_group: Optional[str] = None,
    search: Optional[str] = None,
    _auth=Depends(require_project_role(["owner", "editor", "viewer"])),
    db: Session = Depends(get_db),
):
    """Paginated Table View endpoint."""
    where = ["o.project_id = :pid"]
    params = {"pid": project_id, "limit": limit, "offset": (page - 1) * limit}

    if taxon_group:
        where.append("o.taxon_group = :taxon")
        params["taxon"] = taxon_group
    if search:
        where.append(
            "(o.suggested_species LIKE :q OR o.common_name LIKE :q OR o.notes LIKE :q)"
        )
        params["q"] = f"%{search}%"

    where_sql = " AND ".join(where)
    rows = db.execute(
        text(
            f"""
            SELECT
                o.id, o.project_id, o.user_id, u.display_name AS observer_name,
                ST_Latitude(o.location) AS latitude,
                ST_Longitude(o.location) AS longitude,
                o.suggested_species, o.common_name, o.taxon_group,
                o.notes, o.detail, o.observed_at, o.created_at
            FROM observations o
            JOIN users u ON u.id = o.user_id
            WHERE {where_sql}
            ORDER BY o.observed_at DESC, o.created_at DESC
            LIMIT :limit OFFSET :offset
            """
        ),
        params,
    ).mappings().all()

    items = []
    for r in rows:
        item = dict(r)
        item["detail"] = _attach_photo_urls(item["detail"])
        items.append(item)

    return {"page": page, "limit": limit, "items": items}


@app.get("/api/v1/projects/{project_id}/observations/geojson")
def list_observations_map(
    project_id: int,
    bbox: Optional[str] = Query(
        None, description="minLon,minLat,maxLon,maxLat"
    ),
    _auth=Depends(require_project_role(["owner", "editor", "viewer"])),
    db: Session = Depends(get_db),
):
    """GeoJSON FeatureCollection for Leaflet Map View."""
    where = ["o.project_id = :pid"]
    params = {"pid": project_id}

    if bbox:
        try:
            min_lon, min_lat, max_lon, max_lat = [float(x) for x in bbox.split(",")]
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid bbox format")
        # MySQL 8 SRID 4326 polygon uses lat-lon pairs
        wkt = (
            f"POLYGON(({min_lat} {min_lon}, {min_lat} {max_lon}, "
            f"{max_lat} {max_lon}, {max_lat} {min_lon}, {min_lat} {min_lon}))"
        )
        where.append("MBRContains(ST_GeomFromText(:wkt, 4326), o.location)")
        params["wkt"] = wkt

    rows = db.execute(
        text(
            f"""
            SELECT
                o.id,
                ST_Latitude(o.location) AS latitude,
                ST_Longitude(o.location) AS longitude,
                o.suggested_species, o.common_name, o.taxon_group,
                o.observed_at, o.detail
            FROM observations o
            WHERE {" AND ".join(where)}
            """
        ),
        params,
    ).mappings().all()

    features = []
    for r in rows:
        detail = _attach_photo_urls(r["detail"])
        thumb = detail["photos"][0]["thumbnail_url"] if detail["photos"] else None
        features.append(
            {
                "type": "Feature",
                "geometry": {
                    "type": "Point",
                    "coordinates": [r["longitude"], r["latitude"]],  # GeoJSON is [lon, lat]
                },
                "properties": {
                    "id": r["id"],
                    "suggested_species": r["suggested_species"],
                    "common_name": r["common_name"],
                    "taxon_group": r["taxon_group"],
                    "observed_at": r["observed_at"].isoformat() if r["observed_at"] else None,
                    "thumbnail_url": thumb,
                },
            }
        )

    return {"type": "FeatureCollection", "features": features}
