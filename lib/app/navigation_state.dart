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

/// Sentinel wrapper used by [NavigationSession.copyWith] so that callers can
/// explicitly set a nullable field to [null] (rather than meaning "keep the
/// current value", which is what the normal `??` pattern gives you).
///
/// Usage: `copyWith(routePlan: NullableVal(myPlan))` to set a value, or
///        `copyWith(routePlan: const NullableVal(null))` to clear it.
class NullableVal<T> {
  const NullableVal(this.value);
  final T value;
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

  /// Creates a copy with updated fields.
  ///
  /// Nullable fields ([routePlan], [assistantPlan], [selectedLat],
  /// [selectedLng], [lastError]) use [NullableVal] wrappers so that callers
  /// can pass an explicit [null] to *clear* the field. Passing nothing keeps
  /// the existing value. Non-nullable fields keep using the standard `??` pattern.
  NavigationSession copyWith({
    String? transcript,
    String? destination,
    NullableVal<double?>? selectedLat,
    NullableVal<double?>? selectedLng,
    List<String>? stops,
    NullableVal<RoutePlanModel?>? routePlan,
    NullableVal<AssistantPlanModel?>? assistantPlan,
    int? selectedRouteIndex,
    String? lastError,
  }) {
    return NavigationSession(
      id: id,
      source: source,
      transcript: transcript ?? this.transcript,
      destination: destination ?? this.destination,
      selectedLat: selectedLat != null ? selectedLat.value : this.selectedLat,
      selectedLng: selectedLng != null ? selectedLng.value : this.selectedLng,
      stops: stops ?? this.stops,
      routePlan: routePlan != null ? routePlan.value : this.routePlan,
      assistantPlan:
          assistantPlan != null ? assistantPlan.value : this.assistantPlan,
      selectedRouteIndex: selectedRouteIndex ?? this.selectedRouteIndex,
      lastError: lastError,
    );
  }

  // ── Convenience helpers so call-sites stay readable ──────────────────────

  NavigationSession clearRoutePlan() => copyWith(
        routePlan: const NullableVal(null),
        assistantPlan: const NullableVal(null),
      );

  NavigationSession withRoutePlan(
    RoutePlanModel plan, {
    required String destination,
    required double selectedLat,
    required double selectedLng,
    int selectedRouteIndex = 0,
  }) =>
      copyWith(
        destination: destination,
        selectedLat: NullableVal(selectedLat),
        selectedLng: NullableVal(selectedLng),
        routePlan: NullableVal(plan),
        selectedRouteIndex: selectedRouteIndex,
        lastError: null,
      );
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
