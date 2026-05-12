import 'package:navigate/model/navigation_models.dart';
import 'package:navigate/services/backend_api_service.dart';

class AssistantService {
  AssistantService({BackendApiService? apiService})
    : _api = apiService ?? BackendApiService.instance;

  final BackendApiService _api;

  Future<AssistantPlanModel> generatePlan({
    required String input,
    required String source,
    double? deviceLat,
    double? deviceLng,
  }) async {
    final payload = <String, dynamic>{
      'input': input,
      'source': source,
    };
    if (deviceLat != null && deviceLng != null) {
      payload['current_location'] = {'lat': deviceLat, 'lon': deviceLng};
    }
    final response = await _api.post('/assistant/plan', payload);
    return AssistantPlanModel.fromJson(response.data as Map<String, dynamic>);
  }
}
