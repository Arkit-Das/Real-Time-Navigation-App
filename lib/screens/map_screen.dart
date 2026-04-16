import 'dart:async';

import 'package:flutter/material.dart';
import 'package:geolocator/geolocator.dart';
import 'package:go_router/go_router.dart';
import 'package:maplibre_gl/maplibre_gl.dart';

import 'package:navigate/app/navigation_controller.dart';
import 'package:navigate/model/navigation_models.dart';
import 'package:navigate/services/map_service.dart';
import 'package:navigate/services/smart_chatbot_service.dart';
import 'package:navigate/widgets/map_component.dart';
import 'package:navigate/widgets/smart_chatbot_sheet.dart';

class MapScreen extends StatefulWidget {
  const MapScreen({super.key, required this.controller});

  final NavigationController controller;

  @override
  State<MapScreen> createState() => _MapScreenState();
}

class _MapScreenState extends State<MapScreen> {
  MapLibreMapController? _mapController;
  String _renderedRouteKey = '';
  final TextEditingController _searchController = TextEditingController();
  final FocusNode _searchFocus = FocusNode();
  Timer? _debounce;
  List<PlaceSuggestion> _suggestions = [];
  MapPresentationMode _mapMode = MapPresentationMode.standard;
  bool _trafficEnabled = false;
  final SmartChatbotService _chatbotService = SmartChatbotService();

  @override
  void initState() {
    super.initState();
    _searchController.text = widget.controller.searchDraft;
  }

  @override
  void dispose() {
    _debounce?.cancel();
    _searchController.dispose();
    _searchFocus.dispose();
    super.dispose();
  }

  Future<void> _focusCurrentLocation() async {
    try {
      final position = await Geolocator.getCurrentPosition();
      await _mapController?.animateCamera(
        CameraUpdate.newCameraPosition(
          CameraPosition(
            target: LatLng(position.latitude, position.longitude),
            zoom: 15,
          ),
        ),
      );
    } catch (_) {}
  }

  Future<void> _onSearchSubmit([String? query]) async {
    final value = (query ?? _searchController.text).trim();
    if (value.isEmpty) {
      ScaffoldMessenger.of(
        context,
      ).showSnackBar(const SnackBar(content: Text('Please enter a location.')));
      return;
    }

    widget.controller.setSearchDraft(value);
    final ok = await widget.controller.searchLocation(value, planRoute: true);
    if (!mounted) {
      return;
    }

    if (ok) {
      _searchFocus.unfocus();
      setState(() => _suggestions = []);
      await _syncRouteOverlay();
    }
  }

  void _onSearchChanged(String value) {
    widget.controller.setSearchDraft(value);
    _debounce?.cancel();
    _debounce = Timer(const Duration(milliseconds: 300), () async {
      final query = value.trim();
      if (query.length < 2) {
        if (!mounted) {
          return;
        }
        setState(() => _suggestions = []);
        return;
      }

      final items = await widget.controller.autocomplete(query);
      if (!mounted) {
        return;
      }
      setState(() => _suggestions = items.take(6).toList());
    });
  }

  Future<void> _syncRouteOverlay() async {
    final preview = widget.controller.previewData;
    final session = widget.controller.session;
    if (_mapController == null) {
      return;
    }

    final routeKey = [
      session?.id ?? '',
      preview?.selectedIndex.toString() ?? 'na',
      preview?.options.length.toString() ?? '0',
      preview?.stops.join('|') ?? '',
      session?.selectedLat?.toString() ?? '',
      session?.selectedLng?.toString() ?? '',
    ].join(':');

    if (_renderedRouteKey == routeKey) {
      return;
    }
    _renderedRouteKey = routeKey;

    await _mapController!.clearLines();
    await _mapController!.clearSymbols();

    if (preview != null && preview.options.isNotEmpty) {
      final selected = preview.options[preview.selectedIndex];
      final geometry = selected.points
          .map((p) => LatLng(p.lat, p.lng))
          .toList();
      if (geometry.isNotEmpty) {
        await _mapController!.addLine(
          LineOptions(
            geometry: geometry,
            lineColor: selected.trafficColor,
            lineWidth: 6,
            lineOpacity: 0.9,
          ),
        );
      }
    }

    if (session?.selectedLat != null && session?.selectedLng != null) {
      await _mapController!.addSymbol(
        SymbolOptions(
          geometry: LatLng(session!.selectedLat!, session.selectedLng!),
          iconImage: 'marker-15',
          iconSize: 1.6,
          textField: session.destination.isEmpty
              ? 'Selected location'
              : session.destination,
          textSize: 12,
          textOffset: const Offset(0, 1.5),
        ),
      );
      await _mapController!.animateCamera(
        CameraUpdate.newCameraPosition(
          CameraPosition(
            target: LatLng(session.selectedLat!, session.selectedLng!),
            zoom: 13,
          ),
        ),
      );
    }
  }

  Future<void> _saveSelectedLocation() async {
    await widget.controller.saveCurrentSelection();
    if (!mounted) {
      return;
    }
    if (widget.controller.session?.lastError == null) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('Location saved successfully.')),
      );
    }
  }

  Future<void> _openChatbot() async {
    await showModalBottomSheet<void>(
      context: context,
      isScrollControlled: true,
      backgroundColor: Colors.transparent,
      builder: (context) {
        return SmartChatbotSheet(
          controller: widget.controller,
          chatbotService: _chatbotService,
          onUiConfigChanged: _applyChatbotUiConfig,
        );
      },
    );
  }

  void _applyChatbotUiConfig(SmartChatbotUiConfigModel config) {
    setState(() {
      _trafficEnabled = config.enableTrafficLayer;
      _mapMode = _mapModeFromName(config.activeMapMode);
    });
  }

  MapPresentationMode _mapModeFromName(String value) {
    switch (value.toLowerCase()) {
      case 'satellite':
        return MapPresentationMode.satellite;
      case 'terrain':
        return MapPresentationMode.terrain;
      case '3d':
      case 'view3d':
        return MapPresentationMode.view3d;
      case 'traffic':
        return MapPresentationMode.traffic;
      default:
        return MapPresentationMode.standard;
    }
  }

  String _mapModeLabel(MapPresentationMode mode) {
    switch (mode) {
      case MapPresentationMode.standard:
        return 'Standard';
      case MapPresentationMode.satellite:
        return 'Satellite';
      case MapPresentationMode.terrain:
        return 'Terrain';
      case MapPresentationMode.view3d:
        return '3D';
      case MapPresentationMode.traffic:
        return 'Traffic';
    }
  }

  Widget _buildBottomActionItem({
    required IconData icon,
    required String label,
    required VoidCallback onTap,
  }) {
    return Expanded(
      child: InkWell(
        borderRadius: BorderRadius.circular(14),
        onTap: onTap,
        child: Padding(
          padding: const EdgeInsets.symmetric(vertical: 6),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              Icon(icon, size: 22, color: const Color(0xFF324B67)),
              const SizedBox(height: 4),
              Text(
                label,
                maxLines: 1,
                overflow: TextOverflow.ellipsis,
                style: const TextStyle(
                  fontSize: 12,
                  fontWeight: FontWeight.w600,
                  color: Color(0xFF324B67),
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final preview = widget.controller.previewData;
    final hasRoute = widget.controller.hasRoute;
    final session = widget.controller.session;
    final route = preview?.options.isNotEmpty == true
        ? preview!.options[preview.selectedIndex]
        : null;

    WidgetsBinding.instance.addPostFrameCallback((_) {
      _syncRouteOverlay();
      if (_searchController.text != widget.controller.searchDraft) {
        _searchController.text = widget.controller.searchDraft;
      }
    });

    return Scaffold(
      body: Stack(
        children: [
          MapComponent(
            initialTarget: const LatLng(19.0760, 72.8777),
            mode: _mapMode,
            onMapCreated: (controller) {
              _mapController = controller;
            },
          ),
          Positioned(
            top: 48,
            left: 16,
            right: 16,
            child: Column(
              children: [
                Container(
                  padding: const EdgeInsets.symmetric(horizontal: 10),
                  decoration: BoxDecoration(
                    color: Colors.white,
                    borderRadius: BorderRadius.circular(18),
                    boxShadow: const [
                      BoxShadow(
                        color: Color(0x22000000),
                        blurRadius: 18,
                        offset: Offset(0, 8),
                      ),
                    ],
                  ),
                  child: Row(
                    children: [
                      const Icon(Icons.search),
                      const SizedBox(width: 8),
                      Expanded(
                        child: TextField(
                          controller: _searchController,
                          focusNode: _searchFocus,
                          onChanged: _onSearchChanged,
                          onSubmitted: _onSearchSubmit,
                          textInputAction: TextInputAction.search,
                          decoration: const InputDecoration(
                            hintText: 'Search destination',
                            border: InputBorder.none,
                          ),
                        ),
                      ),
                      IconButton(
                        onPressed: () => _onSearchSubmit(),
                        icon: const Icon(Icons.arrow_forward),
                      ),
                      IconButton(
                        onPressed: () => context.push('/voice'),
                        icon: const Icon(Icons.mic),
                      ),
                    ],
                  ),
                ),
                const SizedBox(height: 8),
                Align(
                  alignment: Alignment.centerRight,
                  child: Card(
                    elevation: 0,
                    shape: RoundedRectangleBorder(
                      borderRadius: BorderRadius.circular(999),
                      side: const BorderSide(color: Color(0xFFD8E2EB)),
                    ),
                    child: Padding(
                      padding: const EdgeInsets.symmetric(horizontal: 10),
                      child: PopupMenuButton<MapPresentationMode>(
                        tooltip: 'Map mode',
                        initialValue: _mapMode,
                        onSelected: (mode) {
                          setState(() {
                            _mapMode = mode;
                            _trafficEnabled =
                                mode == MapPresentationMode.traffic;
                          });
                        },
                        itemBuilder: (context) => MapPresentationMode.values
                            .map(
                              (mode) => PopupMenuItem<MapPresentationMode>(
                                value: mode,
                                child: Text(_mapModeLabel(mode)),
                              ),
                            )
                            .toList(),
                        child: Row(
                          mainAxisSize: MainAxisSize.min,
                          children: [
                            const Icon(Icons.layers_outlined, size: 18),
                            const SizedBox(width: 6),
                            Text(_mapModeLabel(_mapMode)),
                            const SizedBox(width: 4),
                            const Icon(Icons.arrow_drop_down),
                          ],
                        ),
                      ),
                    ),
                  ),
                ),
                if (_suggestions.isNotEmpty)
                  Container(
                    margin: const EdgeInsets.only(top: 8),
                    decoration: BoxDecoration(
                      color: Colors.white,
                      borderRadius: BorderRadius.circular(14),
                      border: Border.all(color: const Color(0xFFD8E2EB)),
                    ),
                    child: Column(
                      children: _suggestions
                          .map(
                            (s) => ListTile(
                              dense: true,
                              title: Text(
                                s.description,
                                maxLines: 1,
                                overflow: TextOverflow.ellipsis,
                              ),
                              onTap: () {
                                _searchController.text = s.description;
                                setState(() => _suggestions = []);
                                _onSearchSubmit(s.description);
                              },
                            ),
                          )
                          .toList(),
                    ),
                  ),
                const SizedBox(height: 6),
                Align(
                  alignment: Alignment.centerLeft,
                  child: Container(
                    padding: const EdgeInsets.symmetric(
                      horizontal: 10,
                      vertical: 6,
                    ),
                    decoration: BoxDecoration(
                      color: widget.controller.backendConnected
                          ? Colors.white.withValues(alpha: 0.92)
                          : const Color(0xFFFFF0F0).withValues(alpha: 0.92),
                      borderRadius: BorderRadius.circular(999),
                      border: Border.all(
                        color: widget.controller.backendConnected
                            ? const Color(0xFFA8DAB7)
                            : const Color(0xFFF1A4A4),
                      ),
                    ),
                    child: Row(
                      mainAxisSize: MainAxisSize.min,
                      children: [
                        Icon(
                          Icons.circle,
                          size: 8,
                          color: widget.controller.backendConnected
                              ? const Color(0xFF2E7D32)
                              : const Color(0xFFC62828),
                        ),
                        const SizedBox(width: 6),
                        Text(
                          widget.controller.backendConnected
                              ? 'Backend Connected'
                              : 'Backend Offline',
                          style: const TextStyle(
                            fontSize: 11,
                            fontWeight: FontWeight.w600,
                          ),
                        ),
                      ],
                    ),
                  ),
                ),
              ],
            ),
          ),
          if (preview != null || session?.selectedLat != null)
            DraggableScrollableSheet(
              initialChildSize: 0.24,
              minChildSize: 0.16,
              maxChildSize: 0.68,
              builder: (context, scrollController) {
                return Container(
                  decoration: const BoxDecoration(
                    color: Colors.white,
                    borderRadius: BorderRadius.vertical(
                      top: Radius.circular(24),
                    ),
                  ),
                  child: ListView(
                    controller: scrollController,
                    padding: const EdgeInsets.all(16),
                    children: [
                      Center(
                        child: Container(
                          width: 40,
                          height: 4,
                          decoration: BoxDecoration(
                            color: Colors.grey.shade300,
                            borderRadius: BorderRadius.circular(2),
                          ),
                        ),
                      ),
                      const SizedBox(height: 12),
                      Text(
                        (session?.destination ?? '').isEmpty
                            ? 'No destination selected'
                            : session!.destination,
                        style: const TextStyle(
                          fontSize: 18,
                          fontWeight: FontWeight.w800,
                        ),
                      ),
                      const SizedBox(height: 8),
                      Text('Source: ${session?.source ?? 'Current location'}'),
                      if (preview != null) ...[
                        const SizedBox(height: 8),
                        Text(
                          'Stops: ${preview.stops.isEmpty ? 'None' : preview.stops.join(' • ')}',
                        ),
                        const SizedBox(height: 12),
                        if (route != null)
                          Text(
                            'ETA ${route.summary.etaText} • ${(route.summary.distanceMeters / 1000).toStringAsFixed(1)} km • ${route.trafficLevel}',
                            style: const TextStyle(fontWeight: FontWeight.w700),
                          ),
                      ],
                      const SizedBox(height: 12),
                      ElevatedButton.icon(
                        onPressed: _saveSelectedLocation,
                        icon: const Icon(Icons.bookmark_add_outlined),
                        label: const Text('Save location'),
                      ),
                      const SizedBox(height: 8),
                      ElevatedButton.icon(
                        onPressed: () => context.push('/preview'),
                        icon: const Icon(Icons.directions),
                        label: const Text('Open route preview'),
                      ),
                      const SizedBox(height: 8),
                      ElevatedButton.icon(
                        onPressed: () => context.push('/navigation'),
                        icon: const Icon(Icons.navigation),
                        label: const Text('Start navigation'),
                      ),
                    ],
                  ),
                );
              },
            ),
          Positioned(
            bottom: 18,
            left: 16,
            right: 88,
            child: Container(
              padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 8),
              decoration: BoxDecoration(
                color: Colors.white.withValues(alpha: 0.95),
                borderRadius: BorderRadius.circular(22),
                border: Border.all(color: const Color(0xFFD8E2EB)),
                boxShadow: const [
                  BoxShadow(
                    color: Color(0x22000000),
                    blurRadius: 18,
                    offset: Offset(0, 8),
                  ),
                ],
              ),
              child: Row(
                children: [
                  _buildBottomActionItem(
                    icon: Icons.mic_none_rounded,
                    label: 'Voice',
                    onTap: () => context.push('/voice'),
                  ),
                  _buildBottomActionItem(
                    icon: Icons.alt_route_rounded,
                    label: 'Routes',
                    onTap: () => context.push('/preview'),
                  ),
                  _buildBottomActionItem(
                    icon: Icons.bookmark_border_rounded,
                    label: 'Saved',
                    onTap: () => context.push('/saved'),
                  ),
                ],
              ),
            ),
          ),
          Positioned(
            bottom: 24,
            right: 16,
            child: Column(
              mainAxisSize: MainAxisSize.min,
              children: [
                FloatingActionButton.small(
                  heroTag: 'map-locate',
                  onPressed: _focusCurrentLocation,
                  child: const Icon(Icons.my_location),
                ),
                const SizedBox(height: 10),
                FloatingActionButton(
                  heroTag: 'map-chat',
                  onPressed: _openChatbot,
                  child: const Icon(Icons.chat_bubble_outline),
                ),
              ],
            ),
          ),
          if (widget.controller.isProcessing || widget.controller.isSearching)
            Positioned(
              top: 8,
              right: 8,
              child: Card(
                child: Padding(
                  padding: const EdgeInsets.symmetric(
                    horizontal: 10,
                    vertical: 6,
                  ),
                  child: Row(
                    mainAxisSize: MainAxisSize.min,
                    children: [
                      const SizedBox(
                        width: 14,
                        height: 14,
                        child: CircularProgressIndicator(strokeWidth: 2),
                      ),
                      const SizedBox(width: 8),
                      Text(
                        widget.controller.isSearching
                            ? 'Searching...'
                            : widget.controller.state.name,
                      ),
                    ],
                  ),
                ),
              ),
            ),
          if (_trafficEnabled)
            Positioned(
              top: 196,
              left: 16,
              child: Chip(
                avatar: const Icon(Icons.traffic, size: 16),
                label: const Text('Traffic layer on'),
                backgroundColor: Colors.white.withValues(alpha: 0.92),
              ),
            ),
        ],
      ),
    );
  }
}
