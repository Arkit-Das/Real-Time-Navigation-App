import 'package:geolocator/geolocator.dart';

import 'package:navigate/model/navigation_models.dart';
import 'package:navigate/services/backend_api_service.dart';

class SmartChatbotService {
  SmartChatbotService({BackendApiService? apiService})
    : _api = apiService ?? BackendApiService.instance;

  final BackendApiService _api;

  Future<SmartChatbotResponseModel> sendQuery({
    required String query,
    String? currentCity,
  }) async {
    LatLngPayload? currentLocation;
    try {
      final position = await Geolocator.getCurrentPosition();
      currentLocation = LatLngPayload(
        lat: position.latitude,
        lng: position.longitude,
      );
    } catch (_) {
      currentLocation = null;
    }

    final response = await _api.post('/assistant/chat', {
      'query': query,
      'current_location': currentLocation?.toJson(),
      'current_city': currentCity,
    });

    return SmartChatbotResponseModel.fromJson(
      response.data as Map<String, dynamic>,
    );
  }
}

class LatLngPayload {
  const LatLngPayload({required this.lat, required this.lng});

  final double lat;
  final double lng;

  Map<String, dynamic> toJson() => {'lat': lat, 'lng': lng};
}
