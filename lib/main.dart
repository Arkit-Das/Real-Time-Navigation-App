import 'package:flutter/material.dart';
import 'package:flutter_dotenv/flutter_dotenv.dart';
import 'package:go_router/go_router.dart';

import 'package:navigate/app/app_router.dart';
import 'package:navigate/app/navigation_controller.dart';

void main() async {
  WidgetsFlutterBinding.ensureInitialized();

  try {
    await dotenv.load(fileName: ".env");
    debugPrint('Environment variables loaded!');
  } catch (e) {
    debugPrint('Error loading .env: $e');
  }

  final controller = NavigationController();
  runApp(HyperLocalNavigator(controller: controller));
}

class HyperLocalNavigator extends StatefulWidget {
  const HyperLocalNavigator({super.key, required this.controller});

  final NavigationController controller;

  @override
  State<HyperLocalNavigator> createState() => _HyperLocalNavigatorState();
}

class _HyperLocalNavigatorState extends State<HyperLocalNavigator> {
  late final GoRouter _router = buildRouter(widget.controller);

  @override
  Widget build(BuildContext context) {
    return MaterialApp.router(
      title: 'AI Navigation System',
      routerConfig: _router,
      debugShowCheckedModeBanner: false,
      theme: ThemeData(
        useMaterial3: true,
        colorScheme: ColorScheme.fromSeed(seedColor: Colors.blueAccent),
      ),
    );
  }
}
