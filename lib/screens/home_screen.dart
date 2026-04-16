import 'dart:async';

import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';

import 'package:navigate/app/navigation_controller.dart';
import 'package:navigate/services/map_service.dart';

class HomeScreen extends StatefulWidget {
  const HomeScreen({super.key, required this.controller});

  final NavigationController controller;

  @override
  State<HomeScreen> createState() => _HomeScreenState();
}

class _HomeScreenState extends State<HomeScreen> {
  final TextEditingController _searchController = TextEditingController();
  final FocusNode _searchFocus = FocusNode();
  Timer? _debounce;
  List<PlaceSuggestion> _suggestions = [];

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

  Future<void> _onSearchSubmit([String? value]) async {
    final query = (value ?? _searchController.text).trim();
    if (query.isEmpty) {
      return;
    }

    widget.controller.setSearchDraft(query);
    final ok = await widget.controller.searchLocation(query, planRoute: true);
    if (!mounted || !ok) {
      return;
    }

    _searchFocus.unfocus();
    setState(() => _suggestions = []);
    if (!mounted) {
      return;
    }
    context.push('/map');
  }

  void _onSearchChanged(String value) {
    widget.controller.setSearchDraft(value);
    _debounce?.cancel();

    _debounce = Timer(const Duration(milliseconds: 280), () async {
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

  @override
  Widget build(BuildContext context) {
    final controller = widget.controller;
    final recent = controller.recentSearches;
    final error = controller.session?.lastError;

    if (_searchController.text != controller.searchDraft &&
        !_searchFocus.hasFocus) {
      _searchController.text = controller.searchDraft;
    }

    return Scaffold(
      appBar: AppBar(
        title: const Text('Navigate AI'),
        actions: [
          Padding(
            padding: const EdgeInsets.symmetric(vertical: 10),
            child: Container(
              padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
              decoration: BoxDecoration(
                color: controller.backendConnected
                    ? const Color(0xFFEAF7EF)
                    : const Color(0xFFFFF0F0),
                borderRadius: BorderRadius.circular(999),
                border: Border.all(
                  color: controller.backendConnected
                      ? const Color(0xFF8ED3A6)
                      : const Color(0xFFF1A4A4),
                ),
              ),
              child: Row(
                mainAxisSize: MainAxisSize.min,
                children: [
                  Icon(
                    Icons.circle,
                    size: 8,
                    color: controller.backendConnected
                        ? const Color(0xFF2E7D32)
                        : const Color(0xFFC62828),
                  ),
                  const SizedBox(width: 6),
                  Text(
                    controller.backendConnected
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
          const SizedBox(width: 8),
          IconButton(
            onPressed: () => context.push('/saved'),
            icon: const Icon(Icons.bookmark_outline),
            tooltip: 'Saved locations',
          ),
        ],
      ),
      body: SafeArea(
        child: ListView(
          padding: const EdgeInsets.all(16),
          children: [
            Container(
              padding: const EdgeInsets.symmetric(horizontal: 12),
              decoration: BoxDecoration(
                color: Colors.white,
                borderRadius: BorderRadius.circular(16),
                border: Border.all(color: const Color(0xFFDDE3EA)),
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
                    onPressed: () => context.push('/voice'),
                    icon: const Icon(Icons.mic),
                  ),
                  IconButton(
                    onPressed: () => _onSearchSubmit(),
                    icon: const Icon(Icons.arrow_forward),
                  ),
                ],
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
            const SizedBox(height: 16),
            if (controller.isSearching || controller.isProcessing)
              const Card(
                child: Padding(
                  padding: EdgeInsets.all(12),
                  child: Row(
                    children: [
                      SizedBox(
                        width: 16,
                        height: 16,
                        child: CircularProgressIndicator(strokeWidth: 2),
                      ),
                      SizedBox(width: 10),
                      Text('Working on your route...'),
                    ],
                  ),
                ),
              ),
            if (error != null && error.isNotEmpty)
              Card(
                color: const Color(0xFFFFF3F2),
                child: Padding(
                  padding: const EdgeInsets.all(12),
                  child: Text(
                    error,
                    style: const TextStyle(color: Color(0xFF8C1D18)),
                  ),
                ),
              ),
            const SizedBox(height: 12),
            const Text(
              'Quick Actions',
              style: TextStyle(fontSize: 18, fontWeight: FontWeight.w700),
            ),
            const SizedBox(height: 10),
            Wrap(
              spacing: 10,
              runSpacing: 10,
              children: [
                FilledButton.icon(
                  onPressed: () => context.push('/map'),
                  icon: const Icon(Icons.map_outlined),
                  label: const Text('Open Map'),
                ),
                FilledButton.icon(
                  onPressed: () => context.push('/voice'),
                  icon: const Icon(Icons.mic_none),
                  label: const Text('Voice Input'),
                ),
                FilledButton.icon(
                  onPressed: () => context.push('/saved'),
                  icon: const Icon(Icons.bookmark_outline),
                  label: const Text('Saved Places'),
                ),
                FilledButton.icon(
                  onPressed: () => context.push('/preview'),
                  icon: const Icon(Icons.route_outlined),
                  label: const Text('Route Preview'),
                ),
              ],
            ),
            const SizedBox(height: 20),
            const Text(
              'Recent Searches',
              style: TextStyle(fontSize: 18, fontWeight: FontWeight.w700),
            ),
            const SizedBox(height: 8),
            if (recent.isEmpty)
              const ListTile(
                contentPadding: EdgeInsets.zero,
                leading: Icon(Icons.history),
                title: Text('No recent searches yet'),
              )
            else
              ...recent
                  .take(6)
                  .map(
                    (item) => ListTile(
                      contentPadding: EdgeInsets.zero,
                      leading: const Icon(Icons.history),
                      title: Text(
                        item,
                        maxLines: 1,
                        overflow: TextOverflow.ellipsis,
                      ),
                      onTap: () {
                        _searchController.text = item;
                        _onSearchSubmit(item);
                      },
                    ),
                  ),
          ],
        ),
      ),
    );
  }
}
