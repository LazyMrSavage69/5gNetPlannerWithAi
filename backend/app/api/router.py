from fastapi import APIRouter

from app.api.v1.endpoints import (
	auth,
	buildings,
	datasets,
	digital_twin,
	environment,
	gnb,
	gnodeb_plans,
	health,
	kpi,
	optimization,
	projects,
	scenario_management,
	simulation,
	training,
	users,
)

api_router = APIRouter()
api_router.include_router(auth.router, prefix="/auth", tags=["auth"])
api_router.include_router(users.router, prefix="/users", tags=["users"])
api_router.include_router(projects.router, prefix="/projects", tags=["projects"])
api_router.include_router(scenario_management.router, prefix="/projects", tags=["scenario_management"])
api_router.include_router(gnodeb_plans.router, prefix="/projects", tags=["gnodeb_plans"])
api_router.include_router(gnodeb_plans.router, prefix="/gnodeb_plans", tags=["gnodeb_plans"])
api_router.include_router(gnb.router, prefix="/gnb", tags=["gnb"])
api_router.include_router(simulation.router, prefix="/simulation", tags=["simulation"])
api_router.include_router(environment.router, prefix="/simulation", tags=["simulation"])
api_router.include_router(optimization.router, prefix="/optimization", tags=["optimization"])
api_router.include_router(datasets.router, prefix="/datasets", tags=["datasets"])
api_router.include_router(training.router, prefix="/training", tags=["training"])
api_router.include_router(kpi.router, prefix="/kpi", tags=["kpi"])
api_router.include_router(buildings.router, prefix="/projects", tags=["buildings"])
api_router.include_router(digital_twin.router, prefix="/api/digital-twin", tags=["digital_twin"])
api_router.include_router(health.router, prefix="/health", tags=["health"])
