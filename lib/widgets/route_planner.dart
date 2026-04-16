import 'package:flutter/material.dart';
import 'package:navigate/services/map_service.dart';

class RoutePlanInput {
  const RoutePlanInput({
    required this.source,
    required this.destination,
    required this.stops,
    required this.optimize,
  });

  final String source;
  final String destination;
  final List<String> stops;
  final bool optimize;
}

class RoutePlanner extends StatefulWidget {
  const RoutePlanner({
    super.key,
    required this.mapService,
    required this.onPlanRoute,
    this.initialSource,
  });

  final MapService mapService;
  final Future<void> Function(RoutePlanInput input) onPlanRoute;
  final String? initialSource;

  @override
  State<RoutePlanner> createState() => _RoutePlannerState();
}

class _RoutePlannerState extends State<RoutePlanner> {
  final TextEditingController _sourceController = TextEditingController();
  final TextEditingController _destinationController = TextEditingController();
  final List<TextEditingController> _stopControllers = [];
  final Map<String, List<PlaceSuggestion>> _suggestions = {};

  bool _optimize = true;
  bool _isLoading = false;

  @override
  void initState() {
    super.initState();
    _sourceController.text = widget.initialSource ?? '';
  }

  @override
  void didUpdateWidget(covariant RoutePlanner oldWidget) {
    super.didUpdateWidget(oldWidget);
    if ((widget.initialSource ?? '').isNotEmpty &&
        _sourceController.text.trim().isEmpty) {
      _sourceController.text = widget.initialSource!;
    }
  }

  @override
  void dispose() {
    _sourceController.dispose();
    _destinationController.dispose();
    for (final controller in _stopControllers) {
      controller.dispose();
    }
    super.dispose();
  }

  Future<void> _loadSuggestions(TextEditingController controller) async {
    final query = controller.text.trim();
    if (query.length < 2) {
      setState(() => _suggestions[controller.hashCode.toString()] = []);
      return;
    }

    try {
      final results = await widget.mapService.autocomplete(query);
      if (!mounted) {
        return;
      }
      setState(
        () => _suggestions[controller.hashCode.toString()] = results
            .take(5)
            .toList(),
      );
    } catch (_) {
      if (!mounted) {
        return;
      }
      setState(() => _suggestions[controller.hashCode.toString()] = []);
    }
  }

  Widget _buildLocationField({
    required String label,
    required TextEditingController controller,
    bool allowDelete = false,
    VoidCallback? onDelete,
  }) {
    final suggestionKey = controller.hashCode.toString();
    final suggestions = _suggestions[suggestionKey] ?? [];

    return Container(
      margin: const EdgeInsets.only(bottom: 12),
      decoration: BoxDecoration(
        color: Colors.white,
        borderRadius: BorderRadius.circular(12),
        border: Border.all(color: const Color(0xFFD8E2EB)),
      ),
      child: Column(
        children: [
          TextField(
            controller: controller,
            onChanged: (_) => _loadSuggestions(controller),
            decoration: InputDecoration(
              labelText: label,
              prefixIcon: const Icon(Icons.place_outlined),
              suffixIcon: allowDelete
                  ? IconButton(
                      onPressed: onDelete,
                      icon: const Icon(Icons.remove_circle_outline),
                    )
                  : null,
              border: InputBorder.none,
              contentPadding: const EdgeInsets.symmetric(
                horizontal: 14,
                vertical: 12,
              ),
            ),
          ),
          if (suggestions.isNotEmpty) const Divider(height: 1),
          for (final suggestion in suggestions)
            ListTile(
              dense: true,
              title: Text(
                suggestion.description,
                maxLines: 1,
                overflow: TextOverflow.ellipsis,
              ),
              onTap: () {
                setState(() {
                  controller.text = suggestion.description;
                  _suggestions[suggestionKey] = [];
                });
                FocusScope.of(context).unfocus();
              },
            ),
        ],
      ),
    );
  }

  Future<void> _submitRoutePlan() async {
    final source = _sourceController.text.trim();
    final destination = _destinationController.text.trim();
    final stops = _stopControllers
        .map((controller) => controller.text.trim())
        .where((item) => item.isNotEmpty)
        .toList();

    if (source.isEmpty || destination.isEmpty) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('Please enter source and destination.')),
      );
      return;
    }

    setState(() => _isLoading = true);
    try {
      await widget.onPlanRoute(
        RoutePlanInput(
          source: source,
          destination: destination,
          stops: stops,
          optimize: _optimize,
        ),
      );
    } finally {
      if (mounted) {
        setState(() => _isLoading = false);
      }
    }
  }

  void _addStop() {
    setState(() {
      _stopControllers.add(TextEditingController());
    });
  }

  void _moveStop(int index, int targetIndex) {
    if (targetIndex < 0 || targetIndex >= _stopControllers.length) {
      return;
    }
    setState(() {
      final item = _stopControllers.removeAt(index);
      _stopControllers.insert(targetIndex, item);
    });
  }

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.all(14),
      decoration: BoxDecoration(
        color: const Color(0xFFF7FAFC),
        borderRadius: BorderRadius.circular(16),
        boxShadow: const [
          BoxShadow(
            color: Color(0x22000000),
            blurRadius: 14,
            offset: Offset(0, 8),
          ),
        ],
      ),
      child: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          _buildLocationField(label: 'Source', controller: _sourceController),
          _buildLocationField(
            label: 'Destination',
            controller: _destinationController,
          ),
          for (int i = 0; i < _stopControllers.length; i++)
            Row(
              children: [
                Expanded(
                  child: _buildLocationField(
                    label: 'Stop ${i + 1}',
                    controller: _stopControllers[i],
                    allowDelete: true,
                    onDelete: () {
                      setState(() {
                        _stopControllers[i].dispose();
                        _stopControllers.removeAt(i);
                      });
                    },
                  ),
                ),
                Column(
                  children: [
                    IconButton(
                      icon: const Icon(Icons.arrow_upward),
                      onPressed: () => _moveStop(i, i - 1),
                    ),
                    IconButton(
                      icon: const Icon(Icons.arrow_downward),
                      onPressed: () => _moveStop(i, i + 1),
                    ),
                  ],
                ),
              ],
            ),
          Row(
            children: [
              TextButton.icon(
                onPressed: _addStop,
                icon: const Icon(Icons.add),
                label: const Text('Add Stop'),
              ),
              const Spacer(),
              Row(
                children: [
                  const Text('Optimize route'),
                  Switch(
                    value: _optimize,
                    onChanged: (value) => setState(() => _optimize = value),
                  ),
                ],
              ),
            ],
          ),
          const SizedBox(height: 6),
          SizedBox(
            width: double.infinity,
            child: ElevatedButton.icon(
              onPressed: _isLoading ? null : _submitRoutePlan,
              icon: _isLoading
                  ? const SizedBox(
                      width: 16,
                      height: 16,
                      child: CircularProgressIndicator(strokeWidth: 2),
                    )
                  : const Icon(Icons.alt_route),
              label: const Text('Optimize Route'),
            ),
          ),
        ],
      ),
    );
  }
}
