import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';

import 'package:navigate/app/navigation_controller.dart';
import 'package:navigate/model/navigation_models.dart';

class SavedLocationsScreen extends StatefulWidget {
  const SavedLocationsScreen({super.key, required this.controller});

  final NavigationController controller;

  @override
  State<SavedLocationsScreen> createState() => _SavedLocationsScreenState();
}

class _SavedLocationsScreenState extends State<SavedLocationsScreen> {
  @override
  void initState() {
    super.initState();
    widget.controller.loadSavedLocations();
  }

  Future<void> _showRenameDialog(SavedLocationModel location) async {
    final controller = TextEditingController(text: location.category);
    final value = await showDialog<String>(
      context: context,
      builder: (context) {
        return AlertDialog(
          title: const Text('Rename category'),
          content: TextField(
            controller: controller,
            decoration: const InputDecoration(labelText: 'Category'),
          ),
          actions: [
            TextButton(
              onPressed: () => Navigator.pop(context),
              child: const Text('Cancel'),
            ),
            ElevatedButton(
              onPressed: () => Navigator.pop(context, controller.text.trim()),
              child: const Text('Save'),
            ),
          ],
        );
      },
    );

    if (value == null || value.isEmpty) {
      return;
    }
    await widget.controller.renameSavedLocationCategory(
      id: location.id,
      category: value,
    );
  }

  @override
  Widget build(BuildContext context) {
    final saved = widget.controller.savedLocations;

    return Scaffold(
      appBar: AppBar(
        title: const Text('Saved Locations'),
        leading: IconButton(
          icon: const Icon(Icons.arrow_back),
          onPressed: () => context.go('/'),
        ),
      ),
      body: widget.controller.isFetchingSaved
          ? const Center(child: CircularProgressIndicator())
          : saved.isEmpty
          ? const Center(child: Text('No saved locations yet.'))
          : ListView.separated(
              itemCount: saved.length,
              separatorBuilder: (_, __) => const Divider(height: 1),
              itemBuilder: (context, index) {
                final item = saved[index];
                return ListTile(
                  leading: const CircleAvatar(
                    child: Icon(Icons.bookmark_outline),
                  ),
                  title: Text(
                    item.name,
                    maxLines: 1,
                    overflow: TextOverflow.ellipsis,
                  ),
                  subtitle: Text(
                    '${item.category} • ${item.lat.toStringAsFixed(4)}, ${item.lng.toStringAsFixed(4)}',
                  ),
                  onTap: () async {
                    await widget.controller.navigateToSavedLocation(item);
                    if (!mounted) {
                      return;
                    }
                    GoRouter.of(this.context).go('/map');
                  },
                  trailing: PopupMenuButton<String>(
                    onSelected: (action) async {
                      if (action == 'rename') {
                        await _showRenameDialog(item);
                      } else if (action == 'delete') {
                        await widget.controller.deleteSavedLocation(item.id);
                      }
                    },
                    itemBuilder: (context) => const [
                      PopupMenuItem(
                        value: 'rename',
                        child: Text('Rename category'),
                      ),
                      PopupMenuItem(value: 'delete', child: Text('Delete')),
                    ],
                  ),
                );
              },
            ),
    );
  }
}
