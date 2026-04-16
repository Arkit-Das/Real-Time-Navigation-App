class GeoPoint {
  const GeoPoint({required this.lat, required this.lng});

  final double lat;
  final double lng;

  factory GeoPoint.fromJson(Map<String, dynamic> json) {
    return GeoPoint(
      lat: (json['lat'] as num).toDouble(),
      lng: (json['lng'] as num).toDouble(),
    );
  }
}

class RouteSummaryModel {
  const RouteSummaryModel({
    required this.distanceMeters,
    required this.durationSeconds,
    required this.durationInTrafficSeconds,
    required this.etaText,
  });

  final double distanceMeters;
  final double durationSeconds;
  final double durationInTrafficSeconds;
  final String etaText;

  factory RouteSummaryModel.fromJson(Map<String, dynamic> json) {
    return RouteSummaryModel(
      distanceMeters: (json['distance_meters'] as num).toDouble(),
      durationSeconds: (json['duration_seconds'] as num).toDouble(),
      durationInTrafficSeconds: (json['duration_in_traffic_seconds'] as num)
          .toDouble(),
      etaText: json['eta_text'] as String? ?? 'N/A',
    );
  }
}

class RouteOptionModel {
  const RouteOptionModel({
    required this.points,
    required this.summary,
    required this.trafficLevel,
    required this.trafficRatio,
    required this.trafficColor,
  });

  final List<GeoPoint> points;
  final RouteSummaryModel summary;
  final String trafficLevel;
  final double trafficRatio;
  final String trafficColor;

  factory RouteOptionModel.fromJson(Map<String, dynamic> json) {
    return RouteOptionModel(
      points: (json['points'] as List<dynamic>)
          .map((e) => GeoPoint.fromJson(e as Map<String, dynamic>))
          .toList(),
      summary: RouteSummaryModel.fromJson(
        json['summary'] as Map<String, dynamic>,
      ),
      trafficLevel: json['traffic_level'] as String? ?? 'light',
      trafficRatio: (json['traffic_ratio'] as num?)?.toDouble() ?? 1.0,
      trafficColor: json['traffic_color'] as String? ?? '#43A047',
    );
  }
}

class RoutePlanModel {
  const RoutePlanModel({required this.orderedStops, required this.options});

  final List<String> orderedStops;
  final List<RouteOptionModel> options;

  factory RoutePlanModel.fromJson(Map<String, dynamic> json) {
    return RoutePlanModel(
      orderedStops: (json['ordered_stops'] as List<dynamic>? ?? [])
          .map((e) => e.toString())
          .toList(),
      options: (json['options'] as List<dynamic>? ?? [])
          .map((e) => RouteOptionModel.fromJson(e as Map<String, dynamic>))
          .toList(),
    );
  }
}

class AssistantWaypointModel {
  const AssistantWaypointModel({
    required this.name,
    required this.type,
    required this.priority,
  });

  final String name;
  final String type;
  final int priority;

  factory AssistantWaypointModel.fromJson(Map<String, dynamic> json) {
    return AssistantWaypointModel(
      name: json['name'] as String? ?? '',
      type: json['type'] as String? ?? 'custom',
      priority: (json['priority'] as num?)?.toInt() ?? 0,
    );
  }
}

class AssistantConstraintsModel {
  const AssistantConstraintsModel({
    required this.avoidTraffic,
    required this.avoidToll,
    required this.avoidConstruction,
    required this.fastestRoute,
  });

  final bool avoidTraffic;
  final bool avoidToll;
  final bool avoidConstruction;
  final bool fastestRoute;

  factory AssistantConstraintsModel.fromJson(Map<String, dynamic> json) {
    return AssistantConstraintsModel(
      avoidTraffic: json['avoid_traffic'] as bool? ?? false,
      avoidToll: json['avoid_toll'] as bool? ?? false,
      avoidConstruction: json['avoid_construction'] as bool? ?? false,
      fastestRoute: json['fastest_route'] as bool? ?? true,
    );
  }
}

class AssistantUiActionModel {
  const AssistantUiActionModel({
    required this.screen,
    required this.drawRoute,
    required this.showEta,
    required this.highlightStops,
    required this.enableNavigationMode,
  });

  final String screen;
  final bool drawRoute;
  final bool showEta;
  final bool highlightStops;
  final bool enableNavigationMode;

  factory AssistantUiActionModel.fromJson(Map<String, dynamic> json) {
    return AssistantUiActionModel(
      screen: json['screen'] as String? ?? 'map_screen',
      drawRoute: json['draw_route'] as bool? ?? true,
      showEta: json['show_eta'] as bool? ?? true,
      highlightStops: json['highlight_stops'] as bool? ?? true,
      enableNavigationMode: json['enable_navigation_mode'] as bool? ?? true,
    );
  }
}

class AssistantPlanModel {
  const AssistantPlanModel({
    required this.module,
    required this.intentSummary,
    required this.origin,
    required this.destination,
    required this.waypoints,
    required this.constraints,
    required this.routeStrategy,
    required this.finalRouteOrder,
    required this.assistantNotes,
    required this.uiAction,
  });

  final String module;
  final String intentSummary;
  final String origin;
  final String destination;
  final List<AssistantWaypointModel> waypoints;
  final AssistantConstraintsModel constraints;
  final String routeStrategy;
  final List<String> finalRouteOrder;
  final String assistantNotes;
  final AssistantUiActionModel uiAction;

  // Compatibility getters retained for older UI widgets.
  Map<String, dynamic> get parsedIntent => {
    'origin': origin,
    'destination': destination,
    'constraints': {
      'avoid_traffic': constraints.avoidTraffic,
      'avoid_toll': constraints.avoidToll,
      'avoid_construction': constraints.avoidConstruction,
      'fastest_route': constraints.fastestRoute,
    },
    'waypoints': waypoints
        .map((w) => {'name': w.name, 'type': w.type, 'priority': w.priority})
        .toList(),
  };

  List<String> get stopsAdded => waypoints.map((w) => w.name).toList();

  String get reasoning => assistantNotes;

  String get eta => 'N/A';

  String get distance => 'N/A';

  RoutePlanModel get optimizedRoute =>
      const RoutePlanModel(orderedStops: [], options: []);

  factory AssistantPlanModel.fromJson(Map<String, dynamic> json) {
    return AssistantPlanModel(
      module: json['module'] as String? ?? 'navigation_assistant',
      intentSummary: json['intent_summary'] as String? ?? '',
      origin: json['origin'] as String? ?? 'current_location',
      destination: json['destination'] as String? ?? '',
      waypoints: (json['waypoints'] as List<dynamic>? ?? [])
          .map(
            (e) => AssistantWaypointModel.fromJson(e as Map<String, dynamic>),
          )
          .toList(),
      constraints: AssistantConstraintsModel.fromJson(
        json['constraints'] as Map<String, dynamic>? ?? {},
      ),
      routeStrategy: json['route_strategy'] as String? ?? 'stop_optimized',
      finalRouteOrder: (json['final_route_order'] as List<dynamic>? ?? [])
          .map((e) => e.toString())
          .toList(),
      assistantNotes: json['assistant_notes'] as String? ?? '',
      uiAction: AssistantUiActionModel.fromJson(
        json['ui_action'] as Map<String, dynamic>? ?? {},
      ),
    );
  }
}

class SavedLocationModel {
  const SavedLocationModel({
    required this.id,
    required this.name,
    required this.lat,
    required this.lng,
    required this.category,
    required this.createdAt,
  });

  final String id;
  final String name;
  final double lat;
  final double lng;
  final String category;
  final String createdAt;

  factory SavedLocationModel.fromJson(Map<String, dynamic> json) {
    return SavedLocationModel(
      id: json['id'] as String? ?? '',
      name: json['name'] as String? ?? '',
      lat: (json['lat'] as num).toDouble(),
      lng: (json['lng'] as num).toDouble(),
      category: json['category'] as String? ?? 'Favorite',
      createdAt: json['created_at'] as String? ?? '',
    );
  }
}

class SmartChatbotPlaceModel {
  const SmartChatbotPlaceModel({
    required this.name,
    required this.type,
    required this.rating,
    required this.address,
    required this.distance,
    required this.lat,
    required this.lng,
  });

  final String name;
  final String type;
  final double rating;
  final String address;
  final String distance;
  final double? lat;
  final double? lng;

  factory SmartChatbotPlaceModel.fromJson(Map<String, dynamic> json) {
    return SmartChatbotPlaceModel(
      name: json['name'] as String? ?? '',
      type: json['type'] as String? ?? 'place',
      rating: (json['rating'] as num?)?.toDouble() ?? 0.0,
      address: json['address'] as String? ?? '',
      distance: json['distance'] as String? ?? '',
      lat: (json['lat'] as num?)?.toDouble(),
      lng: (json['lng'] as num?)?.toDouble(),
    );
  }
}

class SmartChatbotContextActionsModel {
  const SmartChatbotContextActionsModel({
    required this.openMap,
    required this.searchLocation,
    required this.startNavigation,
    required this.openRoutes,
    required this.openSaved,
    required this.enableVoiceInput,
  });

  final bool openMap;
  final String searchLocation;
  final bool startNavigation;
  final bool openRoutes;
  final bool openSaved;
  final bool enableVoiceInput;

  factory SmartChatbotContextActionsModel.fromJson(Map<String, dynamic> json) {
    return SmartChatbotContextActionsModel(
      openMap: json['open_map'] as bool? ?? true,
      searchLocation: json['search_location'] as String? ?? '',
      startNavigation: json['start_navigation'] as bool? ?? false,
      openRoutes: json['open_routes'] as bool? ?? false,
      openSaved: json['open_saved'] as bool? ?? false,
      enableVoiceInput: json['enable_voice_input'] as bool? ?? false,
    );
  }
}

class SmartChatbotUiConfigModel {
  const SmartChatbotUiConfigModel({
    required this.mapStyle,
    required this.enable3dView,
    required this.enableTrafficLayer,
    required this.availableMapModes,
    required this.showChatIcon,
    required this.chatIconPosition,
    required this.showBottomBar,
    required this.bottomBarItems,
    required this.activeMapMode,
  });

  final String mapStyle;
  final bool enable3dView;
  final bool enableTrafficLayer;
  final List<String> availableMapModes;
  final bool showChatIcon;
  final String chatIconPosition;
  final bool showBottomBar;
  final List<String> bottomBarItems;
  final String activeMapMode;

  factory SmartChatbotUiConfigModel.fromJson(Map<String, dynamic> json) {
    return SmartChatbotUiConfigModel(
      mapStyle: json['map_style'] as String? ?? 'google_maps',
      enable3dView: json['enable_3d_view'] as bool? ?? true,
      enableTrafficLayer: json['enable_traffic_layer'] as bool? ?? true,
      availableMapModes:
          (json['available_map_modes'] as List<dynamic>? ?? const [])
              .map((item) => item.toString())
              .toList(),
      showChatIcon: json['show_chat_icon'] as bool? ?? true,
      chatIconPosition: json['chat_icon_position'] as String? ?? 'bottom_right',
      showBottomBar: json['show_bottom_bar'] as bool? ?? true,
      bottomBarItems: (json['bottom_bar_items'] as List<dynamic>? ?? const [])
          .map((item) => item.toString())
          .toList(),
      activeMapMode: json['active_map_mode'] as String? ?? 'standard',
    );
  }
}

class SmartChatbotResponseModel {
  const SmartChatbotResponseModel({
    required this.module,
    required this.responseType,
    required this.responseText,
    required this.data,
    required this.suggestions,
    required this.contextActions,
    required this.uiConfig,
  });

  final String module;
  final String responseType;
  final String responseText;
  final List<SmartChatbotPlaceModel> data;
  final List<String> suggestions;
  final SmartChatbotContextActionsModel contextActions;
  final SmartChatbotUiConfigModel uiConfig;

  factory SmartChatbotResponseModel.fromJson(Map<String, dynamic> json) {
    return SmartChatbotResponseModel(
      module: json['module'] as String? ?? 'smart_chatbot',
      responseType: json['response_type'] as String? ?? 'text',
      responseText: json['response_text'] as String? ?? '',
      data: (json['data'] as List<dynamic>? ?? const [])
          .map(
            (item) =>
                SmartChatbotPlaceModel.fromJson(item as Map<String, dynamic>),
          )
          .toList(),
      suggestions: (json['suggestions'] as List<dynamic>? ?? const [])
          .map((item) => item.toString())
          .toList(),
      contextActions: SmartChatbotContextActionsModel.fromJson(
        json['context_actions'] as Map<String, dynamic>? ?? const {},
      ),
      uiConfig: SmartChatbotUiConfigModel.fromJson(
        json['ui_config'] as Map<String, dynamic>? ?? const {},
      ),
    );
  }
}
