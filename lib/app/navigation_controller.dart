import 'dart:async';

import 'package:flutter/foundation.dart';
import 'package:geolocator/geolocator.dart';
import 'package:speech_to_text/speech_to_text.dart';

import 'package:navigate/app/navigation_state.dart';
import 'package:navigate/model/navigation_models.dart';
import 'package:navigate/services/backend_api_service.dart';
import 'package:navigate/services/assistant_service.dart';
import 'package:navigate/services/map_service.dart';
import 'package:navigate/services/routing_service.dart';
import 'package:navigate/services/saved_locations_service.dart';

// Re-export so controller code can use NullableVal without a separate import.
// ignore: unused_import
export 'package:navigate/app/navigation_state.dart' show NavigationFlowState;

class NavigationController extends ChangeNotifier {
  NavigationController({
    RoutingService? routingService,
    MapService? mapService,
    AssistantService? assistantService,
    SavedLocationsService? savedLocationsService,
    SpeechToText? speechToText,
  }) : _routingService = routingService ?? RoutingService(),
       _mapService = mapService ?? MapService(),
       _assistantService = assistantService ?? AssistantService(),
       _savedLocationsService =
           savedLocationsService ?? SavedLocationsService(),
       _speechToText = speechToText ?? SpeechToText();

  final RoutingService _routingService;
  final MapService _mapService;
  final AssistantService _assistantService;
  final SavedLocationsService _savedLocationsService;
  final SpeechToText _speechToText;
  final BackendApiService _backendApiService = BackendApiService.instance;

  NavigationFlowState _state = NavigationFlowState.idle;
  NavigationSession? _session;
  String _sourceLabel = '';
  bool _speechReady = false;
  String _transcription = '';
  String _searchDraft = '';
  bool _isProcessing = false;
  bool _isSearching = false;
  bool _isFetchingSaved = false;
  bool _backendConnected = false;
  bool _isCheckingBackend = false;
  double? _currentLat;
  double? _currentLng;
  Timer? _navigationTimer;
  Timer? _backendHealthTimer;
  List<SavedLocationModel> _savedLocations = const [];
  final List<String> _recentSearches = [];

  NavigationFlowState get state => _state;
  NavigationSession? get session => _session;
  String get sourceLabel => _sourceLabel;
  bool get speechReady => _speechReady;
  String get transcription => _transcription;
  String get searchDraft => _searchDraft;
  bool get isProcessing => _isProcessing;
  bool get isSearching => _isSearching;
  bool get isFetchingSaved => _isFetchingSaved;
  bool get backendConnected => _backendConnected;
  List<SavedLocationModel> get savedLocations => _savedLocations;
  List<String> get recentSearches => List.unmodifiable(_recentSearches);

  bool get hasRoute => _session?.routePlan?.options.isNotEmpty ?? false;

  RoutePreviewData? get previewData {
    final session = _session;
    final routePlan = session?.routePlan;
    if (session == null || routePlan == null) {
      return null;
    }

    return RoutePreviewData(
      destination: session.destination,
      stops: routePlan.orderedStops,
      options: routePlan.options,
      selectedIndex: session.selectedRouteIndex,
    );
  }

  Future<void> initialize() async {
    _sourceLabel = await _resolveCurrentLocationLabel();
    await _prepareSpeech();
    await _refreshBackendConnectivity(silent: true);
    await loadSavedLocations(silent: true);
    _session = NavigationSession(
      id: DateTime.now().millisecondsSinceEpoch.toString(),
      source: _sourceLabel.isEmpty ? 'Current location' : _sourceLabel,
    );
    _startBackendHealthTicker();
    if (_backendConnected &&
        _currentLat != null &&
        _currentLng != null) {
      Future<void>.microtask(() async {
        await _backendApiService.warmRoadGraphForDeviceLocation(
          lat: _currentLat!,
          lng: _currentLng!,
        );
      });
    }
    _emit(NavigationFlowState.idle);
  }

  Future<void> _refreshBackendConnectivity({bool silent = false}) async {
    if (_isCheckingBackend) {
      return;
    }

    _isCheckingBackend = true;
    try {
      final connected = await _backendApiService.pingHealth();
      if (connected != _backendConnected) {
        _backendConnected = connected;
        debugPrint(
          'Backend connectivity changed: ${_backendConnected ? 'connected' : 'offline'}',
        );
        if (connected &&
            _currentLat != null &&
            _currentLng != null) {
          Future<void>.microtask(() async {
            await _backendApiService.warmRoadGraphForDeviceLocation(
              lat: _currentLat!,
              lng: _currentLng!,
            );
          });
        }
        if (!silent) {
          notifyListeners();
        }
      }
    } finally {
      _isCheckingBackend = false;
    }
  }

  void _startBackendHealthTicker() {
    _backendHealthTimer?.cancel();
    _backendHealthTimer = Timer.periodic(const Duration(seconds: 6), (_) {
      _refreshBackendConnectivity();
    });
  }

  Future<String> _resolveCurrentLocationLabel() async {
    try {
      final serviceEnabled = await Geolocator.isLocationServiceEnabled();
      if (!serviceEnabled) {
        return 'Current location';
      }

      var permission = await Geolocator.checkPermission();
      if (permission == LocationPermission.denied) {
        permission = await Geolocator.requestPermission();
      }

      if (permission == LocationPermission.denied ||
          permission == LocationPermission.deniedForever) {
        return 'Current location';
      }

      final position = await Geolocator.getCurrentPosition();
      _currentLat = position.latitude;
      _currentLng = position.longitude;
      return await _mapService.reverseGeocode(
        position.latitude,
        position.longitude,
      );
    } catch (_) {
      _currentLat = null;
      _currentLng = null;
      return 'Current location';
    }
  }

  Future<void> _prepareSpeech() async {
    try {
      _speechReady = await _speechToText.initialize();
    } catch (_) {
      _speechReady = false;
    }
  }

  Future<void> beginListening() async {
    if (!_speechReady) {
      await _prepareSpeech();
    }
    _transcription = '';
    _emit(NavigationFlowState.listening);
  }

  void setSearchDraft(String value) {
    _searchDraft = value;
    notifyListeners();
  }

  Future<List<PlaceSuggestion>> autocomplete(String query) async {
    return _mapService.autocomplete(query);
  }

  Future<bool> searchLocation(String query, {bool planRoute = true}) async {
    final normalized = query.trim();
    if (normalized.isEmpty) {
      _setError('Please enter a location to search.');
      return false;
    }

    _searchDraft = normalized;
    _isSearching = true;
    notifyListeners();

    try {
      final place = await _mapService.geocode(normalized);
      if (place == null) {
        _setError('No location found for "$normalized".');
        return false;
      }

      final currentSession =
          _session ??
          NavigationSession(
            id: DateTime.now().millisecondsSinceEpoch.toString(),
            source: _sourceLabel.isEmpty ? 'Current location' : _sourceLabel,
          );

      // Clear any stale route/assistant plan before we start computing a new one.
      _session = currentSession.copyWith(
        destination: place.formattedAddress,
        selectedLat: NullableVal(place.lat),
        selectedLng: NullableVal(place.lng),
        routePlan: const NullableVal(null),
        assistantPlan: const NullableVal(null),
        lastError: null,
      );

      _pushRecentSearch(place.formattedAddress);

      if (!planRoute) {
        _emit(NavigationFlowState.idle);
        return true;
      }

      final routePlan = await _routingService.planRoute(
        source: _resolveSourceForRouting(_session!.source),
        destination: place.formattedAddress,
        stops: const [],
        optimize: true,
        alternatives: true,
      );

      _session = _session!.copyWith(
        destination: place.formattedAddress,
        selectedLat: NullableVal(place.lat),
        selectedLng: NullableVal(place.lng),
        routePlan: NullableVal(routePlan),
        selectedRouteIndex: 0,
        lastError: null,
      );
      _emit(NavigationFlowState.routeReady);
      return true;
    } catch (error) {
      _setError('Search failed: $error');
      return false;
    } finally {
      _isSearching = false;
      notifyListeners();
    }
  }

  Future<void> updateTranscript(String text) async {
    _transcription = text;
    _session = _session?.copyWith(transcript: text);
    _emit(NavigationFlowState.transcribing);
  }

  Future<void> submitTextQuery(String text) async {
    _transcription = text;
    _searchDraft = text;
    _session = _session?.copyWith(transcript: text);
    await _processQuery(text);
  }

  Future<void> submitVoiceRecognition(String text, double confidence) async {
    _transcription = text;
    _searchDraft = text;
    _session = _session?.copyWith(transcript: text);

    if (confidence >= 0.45) {
      final ok = await searchLocation(text, planRoute: true);
      if (!ok) {
        await _processQuery(text);
      }
      return;
    }

    await _processQuery(text);
  }

  Future<void> stopListeningAndProcess() async {
    if (_transcription.trim().isEmpty) {
      _emit(NavigationFlowState.idle);
      return;
    }
    await _processQuery(_transcription);
  }

  Future<void> _processQuery(String input) async {
    if (_session == null) {
      return;
    }

    _isProcessing = true;
    _emit(NavigationFlowState.processing);

    try {
      final assistantPlan = await _assistantService.generatePlan(
        input: input,
        source: _session!.source,
        deviceLat: _currentLat,
        deviceLng: _currentLng,
      );

      final destination = assistantPlan.destination;
      final source = assistantPlan.origin == 'current_location'
          ? _resolveSourceForRouting(_session!.source)
          : assistantPlan.origin;
      final stops = assistantPlan.waypoints.map((w) => w.name).toList();

      final routePlan = await _routingService.planRoute(
        source: source,
        destination: destination,
        stops: stops,
        optimize: true,
        alternatives: true,
      );

      _session = _session!.copyWith(
        transcript: input,
        destination: destination,
        stops: stops,
        routePlan: NullableVal(routePlan),
        assistantPlan: NullableVal(assistantPlan),
        selectedRouteIndex: 0,
        lastError: null,
      );

      if (destination.isNotEmpty) {
        _pushRecentSearch(destination);
      }

      _emit(NavigationFlowState.routeReady);
    } catch (error) {
      _setError('Assistant planning failed: $error');
    } finally {
      _isProcessing = false;
      notifyListeners();
    }
  }

  Future<void> planFromRouteForm({
    required String source,
    required String destination,
    required List<String> stops,
    required bool optimize,
  }) async {
    _isProcessing = true;
    _emit(NavigationFlowState.processing);

    try {
      final routePlan = await _routingService.planRoute(
        source: _resolveSourceForRouting(source),
        destination: destination,
        stops: stops,
        optimize: optimize,
        alternatives: true,
      );
      _session = NavigationSession(
        id: _session?.id ?? DateTime.now().millisecondsSinceEpoch.toString(),
        source: source,
        transcript: '',
        destination: destination,
        selectedLat: _session?.selectedLat,
        selectedLng: _session?.selectedLng,
        stops: routePlan.orderedStops,
        routePlan: routePlan,
        assistantPlan: null,
        selectedRouteIndex: 0,
      );
      _pushRecentSearch(destination);
      _emit(NavigationFlowState.routeReady);
    } catch (error) {
      _setError('Route planning failed: $error');
    } finally {
      _isProcessing = false;
      notifyListeners();
    }
  }

  Future<void> loadSavedLocations({bool silent = false}) async {
    if (!silent) {
      _isFetchingSaved = true;
      notifyListeners();
    }
    try {
      _savedLocations = await _savedLocationsService.fetchAll();
    } catch (error) {
      if (!silent) {
        _setError('Failed to load saved locations: $error');
      }
    } finally {
      if (!silent) {
        _isFetchingSaved = false;
        notifyListeners();
      }
    }
  }

  Future<void> saveCurrentSelection({String category = 'Favorite'}) async {
    final selectedLat = _session?.selectedLat;
    final selectedLng = _session?.selectedLng;
    final destination = _session?.destination ?? '';

    if (selectedLat == null || selectedLng == null || destination.isEmpty) {
      _setError('Search a location before saving it.');
      return;
    }

    try {
      await _savedLocationsService.create(
        name: destination,
        lat: selectedLat,
        lng: selectedLng,
        category: category,
      );
      await loadSavedLocations(silent: true);
      notifyListeners();
    } catch (error) {
      _setError('Failed to save location: $error');
    }
  }

  Future<void> deleteSavedLocation(String id) async {
    try {
      await _savedLocationsService.delete(id);
      await loadSavedLocations(silent: true);
      notifyListeners();
    } catch (error) {
      _setError('Failed to delete location: $error');
    }
  }

  Future<void> renameSavedLocationCategory({
    required String id,
    required String category,
  }) async {
    if (category.trim().isEmpty) {
      _setError('Category cannot be empty.');
      return;
    }
    try {
      await _savedLocationsService.renameCategory(
        id: id,
        category: category.trim(),
      );
      await loadSavedLocations(silent: true);
      notifyListeners();
    } catch (error) {
      _setError('Failed to rename category: $error');
    }
  }

  Future<void> navigateToSavedLocation(SavedLocationModel location) async {
    final currentSession =
        _session ??
        NavigationSession(
          id: DateTime.now().millisecondsSinceEpoch.toString(),
          source: _sourceLabel.isEmpty ? 'Current location' : _sourceLabel,
        );

    _session = currentSession.copyWith(
      destination: location.name,
      selectedLat: NullableVal(location.lat),
      selectedLng: NullableVal(location.lng),
      routePlan: const NullableVal(null),
      assistantPlan: const NullableVal(null),
      lastError: null,
    );

    await planFromRouteForm(
      source: _resolveSourceForRouting(_session!.source),
      destination: location.name,
      stops: const [],
      optimize: true,
    );
  }

  String _resolveSourceForRouting(String source) {
    final normalized = source.trim().toLowerCase();
    final sourceLabel = _sourceLabel.trim().toLowerCase();
    final looksLikeCurrent =
        normalized.isEmpty ||
        normalized == 'current location' ||
        normalized == sourceLabel;

    if (looksLikeCurrent && _currentLat != null && _currentLng != null) {
      return '${_currentLat!.toStringAsFixed(6)},${_currentLng!.toStringAsFixed(6)}';
    }
    return source;
  }

  void selectRouteOption(int index) {
    if (_session == null || _session!.routePlan == null) {
      return;
    }
    _session = _session!.copyWith(selectedRouteIndex: index);
    notifyListeners();
  }

  void startNavigation() {
    if (_session?.routePlan == null) {
      return;
    }
    _emit(NavigationFlowState.navigationActive);
    _navigationTimer?.cancel();
    _navigationTimer = Timer.periodic(const Duration(seconds: 10), (_) {
      notifyListeners();
    });
  }

  void stopNavigation() {
    _navigationTimer?.cancel();
    _emit(NavigationFlowState.routeReady);
  }

  void reset() {
    _navigationTimer?.cancel();
    _session = NavigationSession(
      id: DateTime.now().millisecondsSinceEpoch.toString(),
      source: _sourceLabel.isEmpty ? 'Current location' : _sourceLabel,
    );
    _transcription = '';
    _searchDraft = '';
    _emit(NavigationFlowState.idle);
  }

  void _pushRecentSearch(String value) {
    final normalized = value.trim();
    if (normalized.isEmpty) {
      return;
    }
    _recentSearches.remove(normalized);
    _recentSearches.insert(0, normalized);
    if (_recentSearches.length > 10) {
      _recentSearches.removeLast();
    }
  }

  void _setError(String message) {
    _session =
        _session?.copyWith(lastError: message) ??
        NavigationSession(
          id: DateTime.now().millisecondsSinceEpoch.toString(),
          source: _sourceLabel.isEmpty ? 'Current location' : _sourceLabel,
          lastError: message,
        );
    _emit(NavigationFlowState.error);
  }

  void _emit(NavigationFlowState nextState) {
    _state = nextState;
    notifyListeners();
  }

  @override
  void dispose() {
    _navigationTimer?.cancel();
    _backendHealthTimer?.cancel();
    super.dispose();
  }
}
