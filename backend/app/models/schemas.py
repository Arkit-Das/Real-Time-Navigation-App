from pydantic import BaseModel, Field


class LatLng(BaseModel):
    lat: float
    lng: float


class GeocodeRequest(BaseModel):
    query: str = Field(min_length=2)


class ReverseGeocodeRequest(BaseModel):
    lat: float
    lng: float


class RouteRequest(BaseModel):
    source: str
    destination: str
    stops: list[str] = []
    optimize: bool = True
    alternatives: bool = True


class RouteSummary(BaseModel):
    distance_meters: float
    duration_seconds: float
    duration_in_traffic_seconds: float
    eta_text: str


class RouteOption(BaseModel):
    polyline: str
    points: list[LatLng]
    summary: RouteSummary
    traffic_level: str
    traffic_ratio: float
    legs: list[RouteSummary]


class RoutePlanResponse(BaseModel):
    ordered_stops: list[str]
    options: list[RouteOption]


class AssistantPlanRequest(BaseModel):
    input: str = Field(min_length=2)
    source: str


class AssistantWaypoint(BaseModel):
    name: str
    type: str
    priority: int


class AssistantConstraints(BaseModel):
    avoid_traffic: bool = False
    avoid_toll: bool = False
    avoid_construction: bool = False
    fastest_route: bool = True


class AssistantUiAction(BaseModel):
    screen: str = "map_screen"
    draw_route: bool = True
    show_eta: bool = True
    highlight_stops: bool = True
    enable_navigation_mode: bool = True


class AssistantPlanResponse(BaseModel):
    module: str = "navigation_assistant"
    intent_summary: str
    origin: str
    destination: str
    waypoints: list[AssistantWaypoint]
    constraints: AssistantConstraints
    route_strategy: str = "stop_optimized"
    final_route_order: list[str]
    assistant_notes: str
    ui_action: AssistantUiAction


class SmartRoutePlanTextRequest(BaseModel):
    input: str = Field(min_length=2)
    source: str = "current_location"
    current_location: LatLng | None = None


class ParsedRouteIntent(BaseModel):
    origin: str
    destination: str
    waypoints: list[str]
    stops: list[str]
    raw_text: str


class NavigationWaypoint(BaseModel):
    name: str
    type: str
    lat: float
    lng: float


class SmartRouteOption(BaseModel):
    id: int
    type: str
    distance: str
    duration: str
    traffic: str
    duration_in_traffic: str
    waypoints: list[str]
    ordered_navigation_points: list[NavigationWaypoint]
    path: str
    path_coordinates: list[LatLng] = Field(default_factory=list, exclude=True)


class SmartRoutePlanResponse(BaseModel):
    input_text: str
    parsed: ParsedRouteIntent
    routes: list[SmartRouteOption]


class SmartChatbotRequest(BaseModel):
    query: str = Field(min_length=2)
    current_location: LatLng | None = None
    current_city: str | None = None


class SmartChatbotPlaceItem(BaseModel):
    name: str
    type: str
    rating: float
    address: str
    distance: str
    lat: float | None = None
    lng: float | None = None


class SmartChatbotContextActions(BaseModel):
    open_map: bool = True
    search_location: str = ""
    start_navigation: bool = False
    open_routes: bool = False
    open_saved: bool = False
    enable_voice_input: bool = False


class SmartChatbotUiConfig(BaseModel):
    map_style: str = "google_maps"
    enable_3d_view: bool = True
    enable_traffic_layer: bool = True
    available_map_modes: list[str] = ["standard", "satellite", "terrain", "3d", "traffic"]
    show_chat_icon: bool = True
    chat_icon_position: str = "bottom_right"
    show_bottom_bar: bool = True
    bottom_bar_items: list[str] = ["voice", "routes", "saved"]
    active_map_mode: str = "standard"


class SmartChatbotResponse(BaseModel):
    module: str = "smart_chatbot"
    response_type: str
    response_text: str
    data: list[SmartChatbotPlaceItem] = []
    suggestions: list[str] = []
    context_actions: SmartChatbotContextActions
    ui_config: SmartChatbotUiConfig


class SavedLocationCreateRequest(BaseModel):
    name: str = Field(min_length=2)
    lat: float
    lng: float
    category: str = "Favorite"


class SavedLocationUpdateRequest(BaseModel):
    category: str = Field(min_length=2)


class SavedLocationResponse(BaseModel):
    id: str
    name: str
    lat: float
    lng: float
    category: str
    created_at: str
