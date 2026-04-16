import 'package:navigate/model/navigation_models.dart';

/// High-level UI and orchestration state for the navigation experience.
enum NavigationFlowState {
  idle,
  listening,
  transcribing,
  processing,
  routeReady,
  navigationActive,
  error,
}

class NavigationSession {
  const NavigationSession({
    required this.id,
    required this.source,
    this.transcript = '',
    this.destination = '',
    this.selectedLat,
    this.selectedLng,
    this.stops = const [],
    this.routePlan,
    this.assistantPlan,
    this.selectedRouteIndex = 0,
    this.lastError,
  });

  final String id;
  final String source;
  final String transcript;
  final String destination;
  final double? selectedLat;
  final double? selectedLng;
  final List<String> stops;
  final RoutePlanModel? routePlan;
  final AssistantPlanModel? assistantPlan;
  final int selectedRouteIndex;
  final String? lastError;

  NavigationSession copyWith({
    String? transcript,
    String? destination,
    double? selectedLat,
    double? selectedLng,
    List<String>? stops,
    RoutePlanModel? routePlan,
    AssistantPlanModel? assistantPlan,
    int? selectedRouteIndex,
    String? lastError,
  }) {
    return NavigationSession(
      id: id,
      source: source,
      transcript: transcript ?? this.transcript,
      destination: destination ?? this.destination,
      selectedLat: selectedLat ?? this.selectedLat,
      selectedLng: selectedLng ?? this.selectedLng,
      stops: stops ?? this.stops,
      routePlan: routePlan ?? this.routePlan,
      assistantPlan: assistantPlan ?? this.assistantPlan,
      selectedRouteIndex: selectedRouteIndex ?? this.selectedRouteIndex,
      lastError: lastError,
    );
  }
}

class RoutePreviewData {
  const RoutePreviewData({
    required this.destination,
    required this.stops,
    required this.options,
    required this.selectedIndex,
  });

  final String destination;
  final List<String> stops;
  final List<RouteOptionModel> options;
  final int selectedIndex;
}
