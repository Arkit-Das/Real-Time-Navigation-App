import 'package:navigate/services/backend_api_service.dart';

class PlaceSuggestion {
  const PlaceSuggestion({required this.description, required this.placeId});

  final String description;
  final String placeId;
}

class GeocodedPlace {
  const GeocodedPlace({
    required this.formattedAddress,
    required this.lat,
    required this.lng,
  });

  final String formattedAddress;
  final double lat;
  final double lng;
}

class MapService {
  MapService({BackendApiService? apiService})
    : _api = apiService ?? BackendApiService.instance;

  final BackendApiService _api;

  Future<List<PlaceSuggestion>> autocomplete(String query) async {
    if (query.trim().length < 2) {
      return [];
    }

    final response = await _api.get(
      '/map/autocomplete',
      query: {'query': query},
    );
    final List<dynamic> items =
        response.data['results'] as List<dynamic>? ?? [];
    return items
        .map(
          (item) => PlaceSuggestion(
            description: item['description'] as String? ?? '',
            placeId: item['place_id'] as String? ?? '',
          ),
        )
        .toList();
  }

  Future<GeocodedPlace?> geocode(String query) async {
    final response = await _api.post('/map/geocode', {'query': query});
    final List<dynamic> items =
        response.data['results'] as List<dynamic>? ?? [];
    if (items.isEmpty) {
      return null;
    }

    final first = items.first as Map<String, dynamic>;
    return GeocodedPlace(
      formattedAddress: first['formatted_address'] as String? ?? query,
      lat: (first['lat'] as num).toDouble(),
      lng: (first['lng'] as num).toDouble(),
    );
  }

  Future<String> reverseGeocode(double lat, double lng) async {
    final response = await _api.post('/map/reverse-geocode', {
      'lat': lat,
      'lng': lng,
    });
    return response.data['formatted_address'] as String? ?? 'Current Location';
  }
}
