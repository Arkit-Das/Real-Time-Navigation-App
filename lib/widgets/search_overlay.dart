import 'dart:async';
import 'package:flutter/material.dart';
import '../services/ai_routing.dart';

class SearchOverlay extends StatefulWidget {
  final Function(double lat, double lon) onLocationSelected;

  const SearchOverlay({super.key, required this.onLocationSelected});

  @override
  State<SearchOverlay> createState() => _SearchOverlayState();
}

class _SearchOverlayState extends State<SearchOverlay> {
  final AIRoutingService _routingService = AIRoutingService();
  List<Map<String, dynamic>> _suggestions = [];
  final TextEditingController _controller = TextEditingController();
  Timer? _debounce;

  // THEME COLORS (Matching MapScreen)
  static const Color primaryBrown = Color(0xFF5D4037);
  static const Color accentTan = Color(0xFFD7CCC8);
  static const Color softBackground = Color(0xFFFAF8F6);

  void _onSearchChanged(String query) {
    if (_debounce?.isActive ?? false) _debounce!.cancel();

    _debounce = Timer(const Duration(milliseconds: 500), () async {
      if (query.length > 2) {
        try {
          final results = await _routingService.getSearchSuggestions(query);
          setState(() {
            _suggestions = List<Map<String, dynamic>>.from(results);
          });
        } catch (e) {
          debugPrint("Search failed: $e");
        }
      } else {
        setState(() => _suggestions = []);
      }
    });
  }

  @override
  void dispose() {
    _debounce?.cancel();
    _controller.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return Column(
      mainAxisSize: MainAxisSize.min,
      children: [
        // 1. THE SEARCH BAR (Premium Brown Design)
        Container(
          padding: const EdgeInsets.symmetric(horizontal: 20),
          decoration: BoxDecoration(
            color: softBackground,
            borderRadius: BorderRadius.circular(20),
            border: Border.all(color: accentTan, width: 1.5),
            boxShadow: [
              BoxShadow(
                color: primaryBrown.withValues(alpha: 0.1),
                blurRadius: 15,
                offset: const Offset(0, 8),
              ),
            ],
          ),
          child: TextField(
            controller: _controller,
            onChanged: _onSearchChanged,
            style: const TextStyle(
              color: primaryBrown,
              fontWeight: FontWeight.w600,
            ),
            decoration: const InputDecoration(
              hintText: "Discover your destination...",
              hintStyle: TextStyle(
                color: Colors.grey,
                fontWeight: FontWeight.w400,
              ),
              icon: Icon(Icons.search_rounded, color: primaryBrown),
              border: InputBorder.none,
            ),
          ),
        ),

        // 2. THE SUGGESTIONS LIST (Earthy Aesthetic)
        if (_suggestions.isNotEmpty)
          Container(
            margin: const Offset(0, 10).distance > 0
                ? const EdgeInsets.only(top: 12)
                : EdgeInsets.zero,
            constraints: const BoxConstraints(maxHeight: 300),
            decoration: BoxDecoration(
              color: softBackground,
              borderRadius: BorderRadius.circular(22),
              border: Border.all(color: accentTan, width: 1),
              boxShadow: [
                BoxShadow(
                  color: primaryBrown.withValues(alpha: 0.12),
                  blurRadius: 20,
                  offset: const Offset(0, 10),
                ),
              ],
            ),
            child: ClipRRect(
              borderRadius: BorderRadius.circular(22),
              child: ListView.separated(
                shrinkWrap: true,
                padding: EdgeInsets.zero,
                itemCount: _suggestions.length,
                separatorBuilder: (context, index) =>
                    Divider(color: accentTan.withValues(alpha: 0.5), height: 1),
                itemBuilder: (context, index) {
                  final place = _suggestions[index];
                  String displayName = place['display_name'] ?? "Unknown Place";
                  List<String> parts = displayName.split(',');
                  String mainTitle = parts[0];
                  String subTitle = parts.length > 1
                      ? parts.skip(1).join(',').trim()
                      : "";

                  return ListTile(
                    contentPadding: const EdgeInsets.symmetric(
                      horizontal: 20,
                      vertical: 8,
                    ),
                    leading: const CircleAvatar(
                      backgroundColor: accentTan,
                      child: Icon(
                        Icons.place_outlined,
                        color: primaryBrown,
                        size: 20,
                      ),
                    ),
                    title: Text(
                      mainTitle,
                      style: const TextStyle(
                        color: primaryBrown,
                        fontWeight: FontWeight.bold,
                      ),
                      maxLines: 1,
                      overflow: TextOverflow.ellipsis,
                    ),
                    subtitle: subTitle.isNotEmpty
                        ? Text(
                            subTitle,
                            maxLines: 1,
                            overflow: TextOverflow.ellipsis,
                            style: TextStyle(
                              color: primaryBrown.withValues(alpha: 0.6),
                              fontSize: 12,
                            ),
                          )
                        : null,
                    onTap: () {
                      double lat = double.parse(place['lat'].toString());
                      double lon = double.parse(place['lon'].toString());
                      widget.onLocationSelected(lat, lon);

                      setState(() {
                        _suggestions = [];
                        _controller.text = mainTitle;
                      });
                      FocusScope.of(context).unfocus();
                    },
                  );
                },
              ),
            ),
          ),
      ],
    );
  }
}
