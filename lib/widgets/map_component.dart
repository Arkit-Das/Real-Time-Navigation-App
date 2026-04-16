import 'package:flutter/material.dart';
import 'package:maplibre_gl/maplibre_gl.dart';

import 'package:navigate/config/app_config.dart';

enum MapPresentationMode { standard, satellite, terrain, view3d, traffic }

class MapComponent extends StatelessWidget {
  const MapComponent({
    super.key,
    required this.initialTarget,
    required this.onMapCreated,
    this.mode = MapPresentationMode.standard,
  });

  final LatLng initialTarget;
  final ValueChanged<MapLibreMapController> onMapCreated;
  final MapPresentationMode mode;

  String _styleForMode() {
    final key = AppConfig.maptilerKey;
    final styleName = switch (mode) {
      MapPresentationMode.standard => 'streets-v2',
      MapPresentationMode.satellite => 'satellite',
      MapPresentationMode.terrain => 'terrain',
      MapPresentationMode.view3d => 'streets-v2',
      MapPresentationMode.traffic => 'streets-v2',
    };
    return 'https://api.maptiler.com/maps/$styleName/style.json?key=$key';
  }

  @override
  Widget build(BuildContext context) {
    final pitch = mode == MapPresentationMode.view3d ? 62.0 : 0.0;
    return MapLibreMap(
      key: ValueKey(mode),
      initialCameraPosition: CameraPosition(
        target: initialTarget,
        zoom: 12.0,
        tilt: pitch,
      ),
      myLocationEnabled: true,
      myLocationTrackingMode: MyLocationTrackingMode.tracking,
      onMapCreated: onMapCreated,
      styleString: _styleForMode(),
    );
  }
}
