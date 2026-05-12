import 'package:dio/dio.dart';

import 'package:navigate/config/app_config.dart';

class BackendApiService {
  BackendApiService._internal()
    : _baseUrlCandidates = _buildBaseUrlCandidates(AppConfig.backendBaseUrl),
      _activeBaseUrl = _buildBaseUrlCandidates(AppConfig.backendBaseUrl).first,
      _dio = Dio(
        BaseOptions(
          baseUrl: _buildBaseUrlCandidates(AppConfig.backendBaseUrl).first,
          connectTimeout: const Duration(seconds: 15),
          receiveTimeout: const Duration(seconds: 20),
          headers: {'Content-Type': 'application/json'},
        ),
      );

  static final BackendApiService instance = BackendApiService._internal();

  final Dio _dio;
  final List<String> _baseUrlCandidates;
  String _activeBaseUrl;

  Future<Response<dynamic>> get(String path, {Map<String, dynamic>? query}) {
    return _requestWithFailover(path: path, method: 'GET', query: query);
  }

  Future<Response<dynamic>> post(String path, Map<String, dynamic> payload) {
    return _requestWithFailover(path: path, method: 'POST', payload: payload);
  }

  Future<Response<dynamic>> patch(String path, Map<String, dynamic> payload) {
    return _requestWithFailover(path: path, method: 'PATCH', payload: payload);
  }

  Future<Response<dynamic>> delete(String path) {
    return _requestWithFailover(path: path, method: 'DELETE');
  }

  /// Pre-cache OSM road graph for [lat]/[lng] on the server (async by default).
  ///
  /// Fire-and-forget after GPS fix so routing stays fast; failures are ignored.
  Future<void> warmRoadGraphForDeviceLocation({
    required double lat,
    required double lng,
    bool async = true,
  }) async {
    try {
      await post('/graph/warm', {
        'lat': lat,
        'lng': lng,
        'async': async,
      });
    } catch (_) {
      // Best-effort; server can still build graphs on first /route/plan.
    }
  }

  Future<bool> pingHealth() async {
    const healthPaths = ['/health', '/api/health'];

    for (final baseUrl in _orderedBaseUrls()) {
      _dio.options.baseUrl = baseUrl;

      for (final path in healthPaths) {
        try {
          final response = await _dio.get<dynamic>(
            path,
            options: Options(
              validateStatus: (status) => status != null && status < 500,
            ),
          );

          if (response.statusCode == 200 && _isHealthyPayload(response.data)) {
            _activeBaseUrl = baseUrl;
            return true;
          }
        } on DioException catch (error) {
          if (!_isNetworkFailure(error)) {
            continue;
          }
        } catch (_) {
          continue;
        }
      }
    }

    return false;
  }

  bool _isHealthyPayload(dynamic data) {
    if (data is Map) {
      final status = data['status']?.toString().toLowerCase();
      final success = data['success'] == true;
      return status == 'ok' || status == 'healthy' || success;
    }

    if (data is String) {
      final normalized = data.toLowerCase();
      return normalized.contains('ok') || normalized.contains('healthy');
    }

    return false;
  }

  Future<Response<dynamic>> _requestWithFailover({
    required String path,
    required String method,
    Map<String, dynamic>? query,
    Map<String, dynamic>? payload,
  }) async {
    DioException? lastError;

    for (final baseUrl in _orderedBaseUrls()) {
      _dio.options.baseUrl = baseUrl;
      try {
        final response = await _dio.request<dynamic>(
          path,
          queryParameters: query,
          data: payload,
          options: Options(method: method),
        );
        _activeBaseUrl = baseUrl;
        return response;
      } on DioException catch (error) {
        lastError = error;
        if (!_isNetworkFailure(error)) {
          rethrow;
        }
      }
    }

    if (lastError != null) {
      throw lastError;
    }

    throw DioException(
      requestOptions: RequestOptions(path: path, method: method),
      type: DioExceptionType.unknown,
      error: 'No backend base URL candidates available',
    );
  }

  Iterable<String> _orderedBaseUrls() {
    final ordered = <String>[_activeBaseUrl];
    for (final candidate in _baseUrlCandidates) {
      if (!ordered.contains(candidate)) {
        ordered.add(candidate);
      }
    }
    return ordered;
  }

  bool _isNetworkFailure(DioException error) {
    return error.type == DioExceptionType.connectionError ||
        error.type == DioExceptionType.connectionTimeout ||
        error.type == DioExceptionType.receiveTimeout ||
        error.type == DioExceptionType.sendTimeout;
  }

  static List<String> _buildBaseUrlCandidates(String configuredUrl) {
    final seed = configuredUrl.trim().isEmpty
        ? 'http://10.0.2.2:5000'
        : configuredUrl.trim();
    final candidates = <String>[seed];

    Uri? uri;
    try {
      uri = Uri.parse(seed);
    } catch (_) {
      uri = null;
    }

    if (uri == null || uri.host.isEmpty) {
      return candidates;
    }

    final scheme = uri.scheme.isEmpty ? 'http' : uri.scheme;
    final port = uri.hasPort ? uri.port : 5000;

    if (uri.host == '127.0.0.1' || uri.host == 'localhost') {
      candidates.add('$scheme://10.0.2.2:$port');
    }

    if (uri.host == '10.0.2.2') {
      candidates.add('$scheme://127.0.0.1:$port');
      candidates.add('$scheme://localhost:$port');
    }

    return candidates.toSet().toList();
  }
}
