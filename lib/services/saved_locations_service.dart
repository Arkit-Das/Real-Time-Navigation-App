import 'package:navigate/model/navigation_models.dart';
import 'package:navigate/services/backend_api_service.dart';

class SavedLocationsService {
  SavedLocationsService({BackendApiService? apiService})
    : _api = apiService ?? BackendApiService.instance;

  final BackendApiService _api;

  Future<List<SavedLocationModel>> fetchAll() async {
    final response = await _api.get('/saved');
    final data = response.data as List<dynamic>? ?? [];
    return data
        .map(
          (item) => SavedLocationModel.fromJson(item as Map<String, dynamic>),
        )
        .toList();
  }

  Future<SavedLocationModel> create({
    required String name,
    required double lat,
    required double lng,
    required String category,
  }) async {
    final response = await _api.post('/saved', {
      'name': name,
      'lat': lat,
      'lng': lng,
      'category': category,
    });
    return SavedLocationModel.fromJson(response.data as Map<String, dynamic>);
  }

  Future<SavedLocationModel> renameCategory({
    required String id,
    required String category,
  }) async {
    final response = await _api.patch('/saved/$id', {'category': category});
    return SavedLocationModel.fromJson(response.data as Map<String, dynamic>);
  }

  Future<void> delete(String id) async {
    await _api.delete('/saved/$id');
  }
}
