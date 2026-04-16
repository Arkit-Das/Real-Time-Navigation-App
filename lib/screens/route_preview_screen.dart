import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';

import 'package:navigate/app/navigation_controller.dart';

class RoutePreviewScreen extends StatelessWidget {
  const RoutePreviewScreen({super.key, required this.controller});

  final NavigationController controller;

  @override
  Widget build(BuildContext context) {
    final preview = controller.previewData;
    if (preview == null) {
      return Scaffold(
        appBar: AppBar(title: const Text('Route Preview')),
        body: const Center(child: Text('No route available yet.')),
      );
    }

    return Scaffold(
      appBar: AppBar(
        title: const Text('Route Preview'),
        actions: [
          IconButton(
            onPressed: () => context.go('/navigation'),
            icon: const Icon(Icons.navigation),
          ),
        ],
      ),
      body: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          Text(
            preview.destination.isEmpty
                ? 'Unresolved destination'
                : preview.destination,
            style: const TextStyle(fontSize: 22, fontWeight: FontWeight.w800),
          ),
          const SizedBox(height: 8),
          Text('Route options: ${preview.options.length}'),
          const SizedBox(height: 16),
          ...List.generate(preview.options.length, (index) {
            final option = preview.options[index];
            final selected = preview.selectedIndex == index;
            return Card(
              child: ExpansionTile(
                initiallyExpanded: selected,
                title: Text(
                  'Option ${index + 1} - ${option.trafficLevel.toUpperCase()}',
                ),
                subtitle: Text(
                  '${(option.summary.distanceMeters / 1000).toStringAsFixed(1)} km • ${option.summary.etaText}',
                ),
                trailing: selected ? const Icon(Icons.check_circle) : null,
                children: [
                  Padding(
                    padding: const EdgeInsets.all(16),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(
                          'Traffic ratio: ${option.trafficRatio.toStringAsFixed(2)}',
                        ),
                        const SizedBox(height: 8),
                        Text(
                          'Stops: ${preview.stops.isEmpty ? 'None' : preview.stops.join(' • ')}',
                        ),
                        const SizedBox(height: 12),
                        SizedBox(
                          width: double.infinity,
                          child: ElevatedButton(
                            onPressed: () {
                              controller.selectRouteOption(index);
                              context.go('/navigation');
                            },
                            child: const Text('Use this route'),
                          ),
                        ),
                      ],
                    ),
                  ),
                ],
              ),
            );
          }),
          const SizedBox(height: 12),
          ElevatedButton.icon(
            onPressed: () => context.go('/map'),
            icon: const Icon(Icons.map),
            label: const Text('Back to map'),
          ),
        ],
      ),
    );
  }
}
