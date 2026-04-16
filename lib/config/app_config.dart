import 'package:flutter_dotenv/flutter_dotenv.dart';

class AppConfig {
  static String get backendBaseUrl =>
      dotenv.env['BACKEND_BASE_URL'] ?? 'http://10.0.2.2:8000';

  static String get maptilerKey => dotenv.env['MAPTILER_KEY'] ?? '';

  static int get trafficRefreshSeconds =>
      int.tryParse(dotenv.env['TRAFFIC_REFRESH_SECONDS'] ?? '45') ?? 45;
}
