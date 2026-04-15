import 'dart:async';
import 'package:flutter/material.dart';
import 'package:maplibre_gl/maplibre_gl.dart';
import 'package:geolocator/geolocator.dart';
import 'package:flutter_dotenv/flutter_dotenv.dart';

import 'package:navigate/services/ai_routing.dart';
import 'package:navigate/widgets/search_overlay.dart';
import 'package:navigate/model/hotspot.dart';

class MapScreen extends StatefulWidget {
  const MapScreen({super.key}); // Added key for best practice

  @override
  _MapScreenState createState() => _MapScreenState();
}

class _MapScreenState extends State<MapScreen> {
  MapLibreMapController? mapController;
  final AIRoutingService _aiService = AIRoutingService();

  // Navigation State
  String _etaText = "---";
  String _distanceText = "---";
  bool _isNavigating = false;
  double? _destLat, _destLon;
  StreamSubscription<Position>? _positionStream;

  // PREMIUM THEME COLORS
  static const Color primaryBrown = Color(0xFF5D4037);
  static const Color accentTan = Color(0xFFD7CCC8);
  static const Color softBackground = Color(0xFFFAF8F6);

  @override
  void initState() {
    super.initState();
    _checkPermissions();
    _setupLiveTracking();
  }

  @override
  void dispose() {
    _positionStream?.cancel();
    super.dispose();
  }

  void _checkPermissions() async {
    LocationPermission permission = await Geolocator.checkPermission();
    if (permission == LocationPermission.denied) {
      await Geolocator.requestPermission();
    }
  }

  void _setupLiveTracking() {
    _positionStream = Geolocator.getPositionStream(
      locationSettings: const LocationSettings(
        accuracy: LocationAccuracy.high,
        distanceFilter: 10,
      ),
    ).listen((Position position) {
      if (_isNavigating && _destLat != null) {
        _onPlaceSelected(_destLat!, _destLon!);
      }
    });
  }

  void _onMapCreated(MapLibreMapController controller) {
    mapController = controller;
  }

  void _onPlaceSelected(double lat, double lon) async {
    _destLat = lat;
    _destLon = lon;

    var routeData = await _aiService.getFullRouteData(lat, lon);

    if (routeData.isNotEmpty && mapController != null) {
      List<LatLng> points = routeData['points'];
      double distMeters = routeData['distance'];
      double durSeconds = routeData['duration'];

      DateTime arrival = DateTime.now().add(Duration(seconds: durSeconds.toInt()));
      String timeStr = "${arrival.hour}:${arrival.minute.toString().padLeft(2, '0')}";

      setState(() {
        _distanceText = "${(distMeters / 1000).toStringAsFixed(1)} km";
        _etaText = "$timeStr (${(durSeconds / 60).toStringAsFixed(0)} min)";
      });

      await mapController!.clearLines();
      await mapController!.addLine(
        LineOptions(
            geometry: points,
            lineColor: "#5D4037",
            lineWidth: 6.0,
            lineOpacity: 0.8
        ),
      );

      // Only move camera if we aren't already mid-navigation
      if (!_isNavigating) {
        mapController!.animateCamera(
            CameraUpdate.newLatLngZoom(LatLng(lat, lon), 14.0)
        );
      }
    }
  }

  // --- FIXED CAMERA POSITION LOGIC ---
  void _toggleNavigation() async {
    if (mapController == null || _destLat == null) return;

    setState(() => _isNavigating = !_isNavigating);

    Position pos = await Geolocator.getCurrentPosition();

    if (_isNavigating) {
      // 1. FIRST: Set the 3D Perspective (Leaning the map back)
      await mapController!.animateCamera(CameraUpdate.newCameraPosition(
        CameraPosition(
            target: LatLng(pos.latitude, pos.longitude),
            zoom: 19.0,     // Tight zoom for road detail
            tilt: 70.0,     // HIGH TILT for that 'on the road' look
            bearing: pos.heading
        ),
      ));

      // 2. SECOND: LOCK the camera to follow the user and rotate automatically
      // trackingCompass makes the map rotate when you turn the car/phone
      await mapController!.updateMyLocationTrackingMode(MyLocationTrackingMode.trackingCompass);

    } else {
      // RESET TO STANDARD VIEW
      await mapController!.updateMyLocationTrackingMode(MyLocationTrackingMode.tracking);
      mapController!.animateCamera(CameraUpdate.newCameraPosition(
        CameraPosition(
            target: LatLng(pos.latitude, pos.longitude),
            zoom: 14.0,
            tilt: 0.0,
            bearing: 0.0
        ),
      ));
    }
  }

  Widget _buildInfoColumn(IconData icon, String value, String label, Color color) {
    return Column(
      mainAxisSize: MainAxisSize.min,
      children: [
        Icon(icon, color: color.withOpacity(0.6), size: 22),
        const SizedBox(height: 4),
        Text(value, style: TextStyle(fontWeight: FontWeight.w900, fontSize: 18, color: color)),
        Text(label, style: TextStyle(color: color.withOpacity(0.5), fontSize: 11, fontWeight: FontWeight.w600)),
      ],
    );
  }

  @override
  Widget build(BuildContext context) {
    final String maptilerKey = dotenv.env['MAPTILER_KEY'] ?? "";
    final traffic = GlobalTrafficEngine.getTrafficStatus(
        zoom: mapController?.cameraPosition?.zoom ?? 12.0,
        speedInMps: 0.0
    );

    return Scaffold(
      backgroundColor: softBackground,
      resizeToAvoidBottomInset: false,
      body: Stack(
        children: [
          MapLibreMap(
            onMapCreated: _onMapCreated,
            myLocationEnabled: true,
            myLocationRenderMode: MyLocationRenderMode.compass,
            myLocationTrackingMode: MyLocationTrackingMode.tracking,
            initialCameraPosition: const CameraPosition(target: LatLng(19.0760, 72.8777), zoom: 12.0),
            styleString: "https://api.maptiler.com/maps/streets-v2/style.json?key=$maptilerKey",
          ),

          Positioned(
            top: 50, left: 20, right: 20,
            child: SearchOverlay(onLocationSelected: _onPlaceSelected),
          ),

          if (_distanceText != "---")
            Positioned(
              bottom: 110, left: 15, right: 15,
              child: Container(
                padding: const EdgeInsets.all(20),
                decoration: BoxDecoration(
                  color: softBackground,
                  borderRadius: BorderRadius.circular(28),
                  border: Border.all(color: accentTan, width: 1.5),
                  boxShadow: [
                    BoxShadow(color: primaryBrown.withOpacity(0.15), blurRadius: 20, offset: const Offset(0, 10))
                  ],
                ),
                child: Column(
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    Row(
                      mainAxisAlignment: MainAxisAlignment.spaceAround,
                      children: [
                        _buildInfoColumn(Icons.straighten, _distanceText, "Distance", primaryBrown),
                        _buildInfoColumn(Icons.auto_awesome_motion, _etaText, "Arrival", primaryBrown),
                      ],
                    ),
                    const SizedBox(height: 20),
                    SizedBox(
                      width: double.infinity, height: 55,
                      child: ElevatedButton.icon(
                        onPressed: _toggleNavigation,
                        icon: Icon(_isNavigating ? Icons.stop_circle : Icons.explore, color: Colors.white),
                        label: Text(
                          _isNavigating ? "STOP EXPEDITION" : "START NAVI-AI",
                          style: const TextStyle(fontWeight: FontWeight.w800, letterSpacing: 1.1),
                        ),
                        style: ElevatedButton.styleFrom(
                          backgroundColor: _isNavigating ? Colors.redAccent : primaryBrown,
                          foregroundColor: Colors.white,
                          elevation: 0,
                          shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(16)),
                        ),
                      ),
                    ),
                  ],
                ),
              ),
            ),

          Positioned(
            bottom: 35, left: 20,
            child: Container(
              padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 8),
              decoration: BoxDecoration(
                color: Colors.white,
                borderRadius: BorderRadius.circular(12),
                border: Border.all(color: traffic['color'], width: 2),
              ),
              child: Text(
                traffic['label'].toUpperCase(),
                style: TextStyle(color: traffic['color'], fontWeight: FontWeight.bold, fontSize: 10),
              ),
            ),
          ),

          Positioned(
            bottom: 30, right: 20,
            child: GestureDetector(
              onTap: () async {
                Position pos = await Geolocator.getCurrentPosition();
                mapController?.animateCamera(CameraUpdate.newCameraPosition(
                    CameraPosition(target: LatLng(pos.latitude, pos.longitude), zoom: 15)
                ));
              },
              child: Container(
                height: 56, width: 56,
                decoration: BoxDecoration(
                  color: primaryBrown,
                  shape: BoxShape.circle,
                  boxShadow: [BoxShadow(color: primaryBrown.withOpacity(0.4), blurRadius: 10, offset: const Offset(0, 4))],
                ),
                child: const Icon(Icons.gps_fixed, color: Colors.white),
              ),
            ),
          ),
        ],
      ),
    );
  }
}