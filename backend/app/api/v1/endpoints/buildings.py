from __future__ import annotations

import time
from typing import Any

import osmnx as ox
from fastapi import APIRouter, Body, Depends, HTTPException, status
from geoalchemy2.elements import WKTElement
from pydantic import BaseModel, Field
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.db.session import get_db_session
from app.models.building import Building
from app.models.project import Project
from app.models.user import User

router = APIRouter()


class BBoxRequest(BaseModel):
    lat_min: float = Field(..., ge=-90, le=90)
    lat_max: float = Field(..., ge=-90, le=90)
    lon_min: float = Field(..., ge=-180, le=180)
    lon_max: float = Field(..., ge=-180, le=180)


class BuildingResponse(BaseModel):
    id: str
    project_id: str
    footprint: str  # WKT
    height_m: float
    osm_id: int | None
    building_type: str | None


@router.post("/{project_id}/fetch-buildings")
async def fetch_buildings(
    project_id: str,
    bbox: BBoxRequest,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> dict[str, Any]:
    """Fetch buildings from OSMnx and store in database"""
    # Validate project ownership
    project_result = await session.execute(
        select(Project).where(Project.id == project_id, Project.user_id == current_user.id)
    )
    project = project_result.scalar_one_or_none()
    if project is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")

    # Calculate bbox area and validate (max 50 km²)
    lat_span = bbox.lat_max - bbox.lat_min
    lon_span = bbox.lon_max - bbox.lon_min
    # Approximate area in km² (simplified)
    area_km2 = abs(lat_span * lon_span * 111 * 111)  # 111 km per degree
    if area_km2 > 50:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Bbox area {area_km2:.1f} km² exceeds maximum 50 km²"
        )

    start_time = time.time()
    
    try:
        # Fetch buildings from OSMnx
        buildings = ox.features_from_bbox(
            north=bbox.lat_max,
            south=bbox.lat_min,
            east=bbox.lon_max,
            west=bbox.lon_min,
            tags={"building": True},
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Failed to fetch OSM data: {str(e)}"
        )

    if buildings.empty:
        return {
            "buildings_fetched": 0,
            "duration_seconds": round(time.time() - start_time, 2),
            "message": "No buildings found in specified bbox"
        }

    # Delete existing buildings for this project
    await session.execute(delete(Building).where(Building.project_id == project_id))
    await session.flush()

    # Process and insert buildings
    building_records = []
    for _, row in buildings.iterrows():
        # Extract height
        height = 10.0  # default
        if "height" in row and row["height"] is not None:
            try:
                height = float(str(row["height"]).replace("m", "").strip())
            except (ValueError, TypeError):
                pass
        elif "building:levels" in row and row["building:levels"] is not None:
            try:
                levels = float(row["building:levels"])
                height = levels * 3.0  # 3m per level
            except (ValueError, TypeError):
                pass

        # Convert geometry to WKT
        footprint_wkt = row.geometry.wkt
        
        # Extract building type
        building_type = row.get("building", "unknown")
        osm_id = row.get("osm_id")

        building_records.append(Building(
            project_id=project_id,
            footprint=footprint_wkt,
            height_m=height,
            osm_id=osm_id,
            building_type=building_type,
            created_at=time.strftime("%Y-%m-%d %H:%M:%S+00")
        ))

    # Bulk insert
    session.add_all(building_records)
    await session.commit()

    return {
        "buildings_fetched": len(building_records),
        "duration_seconds": round(time.time() - start_time, 2),
        "bbox_area_km2": round(area_km2, 2)
    }


@router.get("/{project_id}/buildings")
async def get_project_buildings(
    project_id: str,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> dict[str, Any]:
    """Get all buildings for a project"""
    # Validate project ownership
    project_result = await session.execute(
        select(Project).where(Project.id == project_id, Project.user_id == current_user.id)
    )
    project = project_result.scalar_one_or_none()
    if project is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")

    # Fetch buildings
    buildings_result = await session.execute(
        select(Building).where(Building.project_id == project_id)
    )
    buildings = buildings_result.scalars().all()

    # Convert to response format
    building_data = []
    for building in buildings:
        # Parse WKT to extract coordinates (simplified - assuming POLYGON)
        footprint_coords = []
        try:
            # Extract coordinates from WKT POLYGON format
            wkt = building.footprint
            if "POLYGON ((" in wkt:
                coords_str = wkt.replace("POLYGON ((", "").replace("))", "")
                coord_pairs = coords_str.split(", ")
                for pair in coord_pairs:
                    lon, lat = map(float, pair.split())
                    footprint_coords.append([lon, lat])
        except Exception:
            continue

        building_data.append({
            "id": str(building.id),
            "footprint": footprint_coords,
            "height_m": float(building.height_m),
            "osm_id": building.osm_id,
            "building_type": building.building_type
        })

    return {
        "project_id": project_id,
        "buildings": building_data,
        "total_count": len(building_data)
    }
