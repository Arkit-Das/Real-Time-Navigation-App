import 'package:navigate/model/navigation_models.dart';
import 'package:navigate/services/backend_api_service.dart';

class AssistantService {
  AssistantService({BackendApiService? apiService})
    : _api = apiService ?? BackendApiService.instance;

  final BackendApiService _api;

  Future<AssistantPlanModel> generatePlan({
    required String input,
    required String source,
  }) async {
    final response = await _api.post('/assistant/plan', {
      'input': input,
      'source': source,
    });
    return AssistantPlanModel.fromJson(response.data as Map<String, dynamic>);
  }
}
