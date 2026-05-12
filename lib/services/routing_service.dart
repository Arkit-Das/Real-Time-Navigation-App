import 'package:dio/dio.dart';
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
    try {
      final response = await _api.post('/route/plan', {
        'source': source,
        'destination': destination,
        'stops': stops,
        'optimize': optimize,
        'alternatives': alternatives,
      });

      final data = response.data;
      if (data is Map<String, dynamic>) {
        // Backend returned an error payload (e.g. {"detail": "..."})
        if (data.containsKey('detail') && !data.containsKey('options')) {
          throw Exception(data['detail']?.toString() ?? 'Route planning failed');
        }
        return RoutePlanModel.fromJson(data);
      }
      throw Exception('Unexpected response format from /route/plan');
    } on DioException catch (e) {
      // Try to surface the backend error message if available.
      final body = e.response?.data;
      if (body is Map && body.containsKey('detail')) {
        throw Exception(body['detail'].toString());
      }
      rethrow;
    }
  }
}
