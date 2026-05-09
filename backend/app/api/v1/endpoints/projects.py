import uuid
from io import BytesIO

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import StreamingResponse
from geoalchemy2.elements import WKTElement
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.db.session import get_db_session
from app.models.gnodeb_plan import GNodeBPlan
from app.models.project import Project
from app.models.scenario_result import ScenarioResult
from app.models.user import User
from app.schemas.project import ProjectCreate, ProjectRead

router = APIRouter()


@router.post("", response_model=ProjectRead, status_code=status.HTTP_201_CREATED)
async def create_project(
    payload: ProjectCreate,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> Project:
    project = Project(
        user_id=current_user.id,
        city_name=payload.city_name,
        bbox=WKTElement(payload.bbox_wkt, srid=4326),
    )
    session.add(project)
    try:
        await session.commit()
        await session.refresh(project)
    except SQLAlchemyError as exc:
        await session.rollback()
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Invalid project geometry (bbox_wkt)",
        ) from exc
    return project


@router.get("", response_model=list[ProjectRead])
async def list_projects(
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> list[Project]:
    result = await session.execute(select(Project).where(Project.user_id == current_user.id))
    return list(result.scalars().all())


@router.get("/{project_id}", response_model=ProjectRead)
async def get_project(
    project_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> Project:
    result = await session.execute(
        select(Project).where(Project.id == project_id, Project.user_id == current_user.id)
    )
    project = result.scalar_one_or_none()
    if project is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")
    return project


@router.get("/{project_id}/report.pdf")
async def get_project_report_pdf(
    project_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> StreamingResponse:
    try:
        from reportlab.lib.pagesizes import A4
        from reportlab.pdfgen import canvas
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="PDF reporting dependency is not installed",
        ) from exc

    project_result = await session.execute(
        select(Project).where(Project.id == project_id, Project.user_id == current_user.id)
    )
    project = project_result.scalar_one_or_none()
    if project is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")

    plans_result = await session.execute(
        select(
            GNodeBPlan.id,
            GNodeBPlan.tx_power_dbm,
            GNodeBPlan.azimuth,
            GNodeBPlan.tilt,
            GNodeBPlan.frequency_band,
            GNodeBPlan.mechanical_tilt_deg,
            GNodeBPlan.electrical_tilt_deg,
        ).where(GNodeBPlan.project_id == project_id)
    )
    plans = plans_result.all()

    scenario_result = await session.execute(
        select(ScenarioResult)
        .where(ScenarioResult.project_id == project_id)
        .order_by(ScenarioResult.created_at.desc())
        .limit(1)
    )
    scenario = scenario_result.scalar_one_or_none()
    kpi = scenario.kpi_results if scenario is not None else {}

    above_85 = float(kpi.get("rsrp_above_minus85_pct", 0.0))
    above_95 = float(kpi.get("rsrp_above_minus100_pct", 0.0))
    avg_sinr = float(kpi.get("avg_sinr_db", 0.0))
    throughput = float(kpi.get("throughput_mbps", 0.0)) if isinstance(kpi, dict) else 0.0

    buffer = BytesIO()
    pdf = canvas.Canvas(buffer, pagesize=A4)
    width, height = A4
    y = height - 40

    def line(text: str, step: int = 16) -> None:
        nonlocal y
        pdf.drawString(40, y, text)
        y -= step

    pdf.setFont("Helvetica-Bold", 16)
    line(f"5G Planning Report - {project.city_name}", 24)
    pdf.setFont("Helvetica", 10)
    line(f"Project ID: {project.id}")
    line(f"Generated: {project.created_at.isoformat()}")
    y -= 8

    pdf.setFont("Helvetica-Bold", 12)
    line("Coverage statistics")
    pdf.setFont("Helvetica", 10)
    line(f"% area above -85 dBm: {above_85:.2f}%")
    line(f"% area above -95 dBm (approx from -100 metric): {above_95:.2f}%")
    line(f"Average SINR: {avg_sinr:.2f} dB")
    line(f"Estimated throughput: {throughput:.2f} Mbps")
    y -= 8

    pdf.setFont("Helvetica-Bold", 12)
    line("Per-cell KPI / antenna configuration")
    pdf.setFont("Helvetica", 9)
    if not plans:
        line("No gNodeB cells configured yet.")
    else:
        for idx, row in enumerate(plans, start=1):
            line(
                f"Cell {idx}: id={row[0]} power={float(row[1]):.1f}dBm az={int(row[2])} tilt={int(row[3])} "
                f"mech={float(row[5]):.1f} elec={float(row[6]):.1f} band={row[4]}"
            )
            if y < 80:
                pdf.showPage()
                y = height - 40
                pdf.setFont("Helvetica", 9)

    y -= 8
    pdf.setFont("Helvetica-Oblique", 9)
    line("Heatmap screenshots can be embedded by client-side capture and upload in a later iteration.")

    pdf.showPage()
    pdf.save()
    buffer.seek(0)
    return StreamingResponse(
        buffer,
        media_type="application/pdf",
        headers={"Content-Disposition": f"attachment; filename=project-{project_id}.report.pdf"},
    )
