import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';

import 'package:navigate/app/navigation_controller.dart';
import 'package:navigate/app/navigation_state.dart';

class NavigationModeScreen extends StatelessWidget {
  const NavigationModeScreen({super.key, required this.controller});

  final NavigationController controller;

  @override
  Widget build(BuildContext context) {
    final preview = controller.previewData;
    final route = preview?.options.isNotEmpty == true
        ? preview!.options[preview.selectedIndex]
        : null;
    final destination = preview?.destination ?? '';

    return Scaffold(
      backgroundColor: const Color(0xFF08111F),
      body: SafeArea(
        child: Column(
          children: [
            Padding(
              padding: const EdgeInsets.all(16),
              child: Row(
                children: [
                  IconButton(
                    onPressed: () => context.go('/map'),
                    icon: const Icon(Icons.close, color: Colors.white),
                  ),
                  const Spacer(),
                  const Text(
                    'Navigation Mode',
                    style: TextStyle(
                      color: Colors.white,
                      fontWeight: FontWeight.w700,
                    ),
                  ),
                  const Spacer(),
                  const SizedBox(width: 48),
                ],
              ),
            ),
            Expanded(
              child: Center(
                child: Column(
                  mainAxisAlignment: MainAxisAlignment.center,
                  children: [
                    Text(
                      destination.isEmpty
                          ? 'No destination selected'
                          : destination,
                      style: const TextStyle(
                        color: Colors.white,
                        fontSize: 28,
                        fontWeight: FontWeight.w800,
                      ),
                      textAlign: TextAlign.center,
                    ),
                    const SizedBox(height: 20),
                    Row(
                      mainAxisAlignment: MainAxisAlignment.spaceEvenly,
                      children: [
                        _StatPanel(
                          label: 'ETA',
                          value: route?.summary.etaText ?? '--',
                        ),
                        _StatPanel(
                          label: 'Distance',
                          value: route == null
                              ? '--'
                              : '${(route.summary.distanceMeters / 1000).toStringAsFixed(1)} km',
                        ),
                        _StatPanel(
                          label: 'Traffic',
                          value: route?.trafficLevel.toUpperCase() ?? '--',
                        ),
                      ],
                    ),
                    const SizedBox(height: 28),
                    ElevatedButton.icon(
                      onPressed:
                          controller.state ==
                              NavigationFlowState.navigationActive
                          ? controller.stopNavigation
                          : controller.startNavigation,
                      icon: Icon(
                        controller.state == NavigationFlowState.navigationActive
                            ? Icons.stop
                            : Icons.navigation,
                      ),
                      label: Text(
                        controller.state == NavigationFlowState.navigationActive
                            ? 'Stop Navigation'
                            : 'Start Navigation',
                      ),
                    ),
                    const SizedBox(height: 14),
                    Text(
                      controller.state == NavigationFlowState.navigationActive
                          ? 'Voice guidance enabled. Rerouting can be added next.'
                          : 'Route is ready. Start navigation when you are on the road.',
                      style: TextStyle(
                        color: Colors.white.withValues(alpha: 0.8),
                      ),
                      textAlign: TextAlign.center,
                    ),
                  ],
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }
}

class _StatPanel extends StatelessWidget {
  const _StatPanel({required this.label, required this.value});

  final String label;
  final String value;

  @override
  Widget build(BuildContext context) {
    return Container(
      width: 100,
      padding: const EdgeInsets.all(14),
      decoration: BoxDecoration(
        color: Colors.white.withValues(alpha: 0.08),
        borderRadius: BorderRadius.circular(18),
        border: Border.all(color: Colors.white24),
      ),
      child: Column(
        children: [
          Text(
            label,
            style: const TextStyle(color: Colors.white70, fontSize: 12),
          ),
          const SizedBox(height: 8),
          Text(
            value,
            style: const TextStyle(
              color: Colors.white,
              fontSize: 16,
              fontWeight: FontWeight.w700,
            ),
            textAlign: TextAlign.center,
          ),
        ],
      ),
    );
  }
}
