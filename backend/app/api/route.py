from fastapi import APIRouter, HTTPException

from app.models.schemas import RouteRequest
from app.services.routing_service import RoutingService
from app.services.traffic_service import congestion_color

router = APIRouter()
routing_service = RoutingService()


@router.post("/plan")
async def plan_route(payload: RouteRequest) -> dict:
    try:
        plan = await routing_service.route_by_locations(
            source=payload.source,
            destination=payload.destination,
            stops=payload.stops,
            optimize=payload.optimize,
            alternatives=payload.alternatives,
        )
        return {
            "ordered_stops": plan.ordered_stops,
            "options": [
                {
                    **opt.model_dump(),
                    "traffic_color": congestion_color(opt.traffic_level),
                }
                for opt in plan.options
            ],
        }
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Route planning failed: {exc}") from exc
