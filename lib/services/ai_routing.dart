import 'package:flutter/foundation.dart';
import 'package:dio/dio.dart';
import 'package:geolocator/geolocator.dart';
import 'package:maplibre_gl/maplibre_gl.dart';

class AIRoutingService {
  final Dio _dio = Dio(
    BaseOptions(
      headers: {
        'User-Agent': 'NaviNav_Project_v1',
        'Accept': 'application/json',
      },
    ),
  );

  // Fix 1: Re-add the search suggestion logic
  Future<List<Map<String, dynamic>>> getSearchSuggestions(String query) async {
    try {
      // Nominatim API for OpenStreetMap search
      final url =
          "https://nominatim.openstreetmap.org/search?q=$query&format=json&limit=5";

      final response = await _dio.get(url);

      if (response.data is List) {
        // We convert the dynamic list into a List of Maps
        return List<Map<String, dynamic>>.from(response.data);
      }
    } catch (e) {
      debugPrint("Search Error: $e");
    }
    return [];
  }

  Future<Map<String, dynamic>> getFullRouteData(
    double destLat,
    double destLon,
  ) async {
    try {
      Position userPos = await Geolocator.getCurrentPosition();
      final routeUrl =
          "https://router.project-osrm.org/route/v1/driving/"
          "${userPos.longitude},${userPos.latitude};$destLon,$destLat"
          "?overview=full&geometries=polyline";

      final response = await _dio.get(routeUrl);
      if (response.data['routes'] != null &&
          (response.data['routes'] as List).isNotEmpty) {
        var route = response.data['routes'][0];
        return {
          'points': _decodePolyline(route['geometry']),
          'distance': (route['distance'] as num).toDouble(),
          'duration': (route['duration'] as num).toDouble(),
        };
      }
    } catch (e) {
      debugPrint("Routing Error: $e");
    }
    return {};
  }

  List<LatLng> _decodePolyline(String encoded) {
    List<LatLng> points = [];
    int index = 0, len = encoded.length;
    int lat = 0, lng = 0;
    while (index < len) {
      int b, shift = 0, result = 0;
      do {
        b = encoded.codeUnitAt(index++) - 63;
        result |= (b & 0x1f) << shift;
        shift += 5;
      } while (b >= 0x20);
      int dlat = ((result & 1) != 0 ? ~(result >> 1) : (result >> 1));
      lat += dlat;
      shift = 0;
      result = 0;
      do {
        b = encoded.codeUnitAt(index++) - 63;
        result |= (b & 0x1f) << shift;
        shift += 5;
      } while (b >= 0x20);
      int dlng = ((result & 1) != 0 ? ~(result >> 1) : (result >> 1));
      lng += dlng;
      points.add(LatLng(lat / 1E5, lng / 1E5));
    }
    return points;
  }
}
