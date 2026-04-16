from fastapi import APIRouter, File, Form, HTTPException, UploadFile

from app.models.schemas import (
    AssistantPlanRequest,
    LatLng,
    SmartChatbotRequest,
    SmartRoutePlanTextRequest,
)
from app.services.assistant_service import AssistantService
from app.services.smart_chatbot_service import SmartChatbotService
from app.services.smart_route_planner_service import SmartRoutePlannerService
from app.services.speech_service import SpeechService

router = APIRouter()
assistant_service = AssistantService()
smart_chatbot_service = SmartChatbotService()
smart_planner_service = SmartRoutePlannerService()
speech_service = SpeechService()


@router.post("/plan")
async def assistant_plan(payload: AssistantPlanRequest) -> dict:
    try:
        result = await assistant_service.build_plan(
            user_input=payload.input,
            source=payload.source,
        )
        return result.model_dump()
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Assistant planning failed: {exc}") from exc


@router.post("/chat")
async def assistant_chat(payload: SmartChatbotRequest) -> dict:
    try:
        result = await smart_chatbot_service.respond(
            query=payload.query,
            current_location=payload.current_location,
            current_city=payload.current_city,
        )
        return result.model_dump()
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Smart chatbot failed: {exc}") from exc


@router.post("/smart-plan")
async def smart_plan(payload: SmartRoutePlanTextRequest) -> dict:
    try:
        result = await smart_planner_service.build_from_text(
            user_input=payload.input,
            source=payload.source,
            current_location=payload.current_location,
        )
        return result.model_dump()
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Smart route planning failed: {exc}") from exc


@router.post("/smart-plan/audio")
async def smart_plan_from_audio(
    audio: UploadFile = File(...),
    source: str = Form("current_location"),
    current_lat: float | None = Form(None),
    current_lng: float | None = Form(None),
) -> dict:
    try:
        audio_bytes = await audio.read()
        text = await speech_service.speech_to_text(audio_bytes=audio_bytes, filename=audio.filename or "audio.wav")
        current_location = None
        if current_lat is not None and current_lng is not None:
            current_location = LatLng(lat=current_lat, lng=current_lng)

        result = await smart_planner_service.build_from_text(
            user_input=text,
            source=source,
            current_location=current_location,
        )
        return result.model_dump()
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Audio smart route planning failed: {exc}") from exc
