import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';

import 'package:navigate/app/navigation_controller.dart';
import 'package:navigate/screens/home_screen.dart';
import 'package:navigate/screens/map_screen.dart';
import 'package:navigate/screens/route_preview_screen.dart';
import 'package:navigate/screens/saved_locations_screen.dart';
import 'package:navigate/screens/splash_screen.dart';
import 'package:navigate/screens/voice_assistant_screen.dart';
import 'package:navigate/screens/navigation_mode_screen.dart';

GoRouter buildRouter(NavigationController controller) {
  Widget rebuildable(Widget Function() builder) {
    return AnimatedBuilder(
      animation: controller,
      builder: (context, child) => builder(),
    );
  }

  return GoRouter(
    initialLocation: '/splash',
    refreshListenable: controller,
    routes: [
      GoRoute(
        path: '/splash',
        builder: (context, state) =>
            rebuildable(() => SplashScreen(controller: controller)),
      ),
      GoRoute(
        path: '/',
        builder: (context, state) =>
            rebuildable(() => HomeScreen(controller: controller)),
      ),
      GoRoute(
        path: '/map',
        builder: (context, state) =>
            rebuildable(() => MapScreen(controller: controller)),
      ),
      GoRoute(
        path: '/voice',
        builder: (context, state) =>
            rebuildable(() => VoiceAssistantScreen(controller: controller)),
      ),
      GoRoute(
        path: '/preview',
        builder: (context, state) =>
            rebuildable(() => RoutePreviewScreen(controller: controller)),
      ),
      GoRoute(
        path: '/saved',
        builder: (context, state) =>
            rebuildable(() => SavedLocationsScreen(controller: controller)),
      ),
      GoRoute(
        path: '/navigation',
        builder: (context, state) =>
            rebuildable(() => NavigationModeScreen(controller: controller)),
      ),
    ],
    redirect: (context, state) {
      if (state.uri.path == '/splash') {
        return null;
      }
      if (controller.session == null && state.uri.path != '/') {
        return '/';
      }
      return null;
    },
  );
}
