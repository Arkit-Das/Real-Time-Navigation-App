import 'package:dio/dio.dart';

import 'package:navigate/config/app_config.dart';

class BackendApiService {
  BackendApiService._internal()
    : _dio = Dio(
        BaseOptions(
          baseUrl: AppConfig.backendBaseUrl,
          connectTimeout: const Duration(seconds: 15),
          receiveTimeout: const Duration(seconds: 20),
          headers: {'Content-Type': 'application/json'},
        ),
      );

  static final BackendApiService instance = BackendApiService._internal();

  final Dio _dio;

  Future<Response<dynamic>> get(String path, {Map<String, dynamic>? query}) {
    return _dio.get(path, queryParameters: query);
  }

  Future<Response<dynamic>> post(String path, Map<String, dynamic> payload) {
    return _dio.post(path, data: payload);
  }

  Future<Response<dynamic>> patch(String path, Map<String, dynamic> payload) {
    return _dio.patch(path, data: payload);
  }

  Future<Response<dynamic>> delete(String path) {
    return _dio.delete(path);
  }
}
