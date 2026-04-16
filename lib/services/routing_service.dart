import 'package:navigate/model/navigation_models.dart';
import 'package:navigate/services/backend_api_service.dart';

class RoutingService {
  RoutingService({BackendApiService? apiService})
    : _api = apiService ?? BackendApiService.instance;

  final BackendApiService _api;

  Future<RoutePlanModel> planRoute({
    required String source,
    required String destination,
    required List<String> stops,
    bool optimize = true,
    bool alternatives = true,
  }) async {
    final response = await _api.post('/route/plan', {
      'source': source,
      'destination': destination,
      'stops': stops,
      'optimize': optimize,
      'alternatives': alternatives,
    });

    return RoutePlanModel.fromJson(response.data as Map<String, dynamic>);
  }
}
