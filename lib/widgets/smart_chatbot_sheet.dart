import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';

import 'package:navigate/app/navigation_controller.dart';
import 'package:navigate/model/navigation_models.dart';
import 'package:navigate/services/smart_chatbot_service.dart';

class SmartChatbotSheet extends StatefulWidget {
  const SmartChatbotSheet({
    super.key,
    required this.controller,
    required this.chatbotService,
    required this.onUiConfigChanged,
  });

  final NavigationController controller;
  final SmartChatbotService chatbotService;
  final ValueChanged<SmartChatbotUiConfigModel> onUiConfigChanged;

  @override
  State<SmartChatbotSheet> createState() => _SmartChatbotSheetState();
}

class _ChatMessage {
  const _ChatMessage({required this.isUser, required this.text, this.response});

  final bool isUser;
  final String text;
  final SmartChatbotResponseModel? response;
}

class _SmartChatbotSheetState extends State<SmartChatbotSheet> {
  final TextEditingController _inputController = TextEditingController();
  final List<_ChatMessage> _messages = [];
  bool _loading = false;

  @override
  void initState() {
    super.initState();
    _messages.add(
      const _ChatMessage(
        isUser: false,
        text: 'Ask me for hotels, restaurants, traffic, routes, or map modes.',
      ),
    );
  }

  @override
  void dispose() {
    _inputController.dispose();
    super.dispose();
  }

  Future<void> _submit(String rawQuery) async {
    final query = rawQuery.trim();
    if (query.isEmpty || _loading) {
      return;
    }

    setState(() {
      _messages.add(_ChatMessage(isUser: true, text: query));
      _loading = true;
      _inputController.clear();
    });

    try {
      final response = await widget.chatbotService.sendQuery(query: query);
      widget.onUiConfigChanged(response.uiConfig);
      if (!mounted) {
        return;
      }
      setState(() {
        _messages.add(
          _ChatMessage(
            isUser: false,
            text: response.responseText,
            response: response,
          ),
        );
      });
    } catch (error) {
      if (!mounted) {
        return;
      }
      setState(() {
        _messages.add(
          _ChatMessage(
            isUser: false,
            text: 'I could not reach the chatbot service: $error',
          ),
        );
      });
    } finally {
      if (mounted) {
        setState(() => _loading = false);
      }
    }
  }

  Future<void> _navigateToPlace(SmartChatbotPlaceModel place) async {
    final query = place.address.isNotEmpty ? place.address : place.name;
    await widget.controller.searchLocation(query, planRoute: true);
    if (!mounted) {
      return;
    }
    context.pop();
  }

  Future<void> _viewOnMap(SmartChatbotPlaceModel place) async {
    final query = place.address.isNotEmpty ? place.address : place.name;
    await widget.controller.searchLocation(query, planRoute: false);
    if (!mounted) {
      return;
    }
    context.go('/map');
  }

  Future<void> _savePlace(SmartChatbotPlaceModel place) async {
    final query = place.address.isNotEmpty ? place.address : place.name;
    await widget.controller.searchLocation(query, planRoute: false);
    await widget.controller.saveCurrentSelection();
    if (!mounted) {
      return;
    }
    ScaffoldMessenger.of(
      context,
    ).showSnackBar(SnackBar(content: Text('Saved ${place.name}')));
  }

  Widget _buildMessageBubble(_ChatMessage message) {
    final response = message.response;
    final isUser = message.isUser;
    final bgColor = isUser ? const Color(0xFF0B57D0) : Colors.white;
    final textColor = isUser ? Colors.white : const Color(0xFF1F1F1F);

    return Align(
      alignment: isUser ? Alignment.centerRight : Alignment.centerLeft,
      child: Container(
        constraints: BoxConstraints(
          maxWidth: MediaQuery.of(context).size.width * 0.78,
        ),
        margin: const EdgeInsets.only(bottom: 10),
        padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 12),
        decoration: BoxDecoration(
          color: bgColor,
          borderRadius: BorderRadius.only(
            topLeft: const Radius.circular(18),
            topRight: const Radius.circular(18),
            bottomLeft: Radius.circular(isUser ? 18 : 6),
            bottomRight: Radius.circular(isUser ? 6 : 18),
          ),
          boxShadow: const [
            BoxShadow(
              color: Color(0x12000000),
              blurRadius: 12,
              offset: Offset(0, 4),
            ),
          ],
        ),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(
              message.text,
              style: TextStyle(color: textColor, fontSize: 14, height: 1.35),
            ),
            if (!isUser &&
                response != null &&
                response.suggestions.isNotEmpty) ...[
              const SizedBox(height: 10),
              Wrap(
                spacing: 8,
                runSpacing: 8,
                children: response.suggestions
                    .take(4)
                    .map(
                      (suggestion) => ActionChip(
                        label: Text(suggestion),
                        onPressed: () => _submit(suggestion),
                      ),
                    )
                    .toList(),
              ),
            ],
            if (!isUser &&
                response != null &&
                response.responseType == 'list') ...[
              const SizedBox(height: 12),
              ...response.data.map(
                (item) => Container(
                  margin: const EdgeInsets.only(bottom: 10),
                  decoration: BoxDecoration(
                    color: const Color(0xFFF8FAFC),
                    borderRadius: BorderRadius.circular(16),
                    border: Border.all(color: const Color(0xFFDDE5EE)),
                  ),
                  child: Padding(
                    padding: const EdgeInsets.all(12),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Row(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Container(
                              width: 44,
                              height: 44,
                              decoration: BoxDecoration(
                                color: const Color(0xFFEAF1FF),
                                borderRadius: BorderRadius.circular(14),
                              ),
                              child: const Icon(Icons.place_outlined),
                            ),
                            const SizedBox(width: 12),
                            Expanded(
                              child: Column(
                                crossAxisAlignment: CrossAxisAlignment.start,
                                children: [
                                  Text(
                                    item.name,
                                    style: const TextStyle(
                                      fontSize: 15,
                                      fontWeight: FontWeight.w800,
                                    ),
                                  ),
                                  const SizedBox(height: 4),
                                  Text(
                                    item.address.isEmpty
                                        ? 'Address unavailable'
                                        : item.address,
                                    maxLines: 2,
                                    overflow: TextOverflow.ellipsis,
                                    style: const TextStyle(fontSize: 12),
                                  ),
                                ],
                              ),
                            ),
                          ],
                        ),
                        const SizedBox(height: 10),
                        Row(
                          children: [
                            Icon(
                              Icons.star,
                              size: 16,
                              color: Colors.amber.shade700,
                            ),
                            const SizedBox(width: 4),
                            Text(item.rating.toStringAsFixed(1)),
                            const SizedBox(width: 12),
                            const Icon(Icons.route, size: 16),
                            const SizedBox(width: 4),
                            Text(item.distance),
                          ],
                        ),
                        const SizedBox(height: 12),
                        Wrap(
                          spacing: 8,
                          runSpacing: 8,
                          children: [
                            FilledButton.tonalIcon(
                              onPressed: () => _navigateToPlace(item),
                              icon: const Icon(Icons.navigation),
                              label: const Text('Navigate'),
                            ),
                            OutlinedButton.icon(
                              onPressed: () => _viewOnMap(item),
                              icon: const Icon(Icons.map_outlined),
                              label: const Text('View on map'),
                            ),
                            TextButton.icon(
                              onPressed: () => _savePlace(item),
                              icon: const Icon(Icons.bookmark_outline),
                              label: const Text('Save'),
                            ),
                          ],
                        ),
                      ],
                    ),
                  ),
                ),
              ),
            ],
          ],
        ),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    return Material(
      color: const Color(0xFFF2F6FB),
      borderRadius: const BorderRadius.vertical(top: Radius.circular(28)),
      child: SafeArea(
        top: false,
        child: DraggableScrollableSheet(
          expand: false,
          initialChildSize: 0.82,
          minChildSize: 0.45,
          maxChildSize: 0.96,
          builder: (context, scrollController) {
            return Column(
              children: [
                const SizedBox(height: 10),
                Container(
                  width: 42,
                  height: 4,
                  decoration: BoxDecoration(
                    color: Colors.black26,
                    borderRadius: BorderRadius.circular(99),
                  ),
                ),
                Padding(
                  padding: const EdgeInsets.fromLTRB(16, 12, 12, 8),
                  child: Row(
                    children: [
                      const Expanded(
                        child: Text(
                          'Smart Chatbot',
                          style: TextStyle(
                            fontSize: 18,
                            fontWeight: FontWeight.w800,
                          ),
                        ),
                      ),
                      IconButton(
                        onPressed: () => context.pop(),
                        icon: const Icon(Icons.close),
                      ),
                    ],
                  ),
                ),
                Expanded(
                  child: ListView.builder(
                    controller: scrollController,
                    padding: const EdgeInsets.fromLTRB(16, 8, 16, 8),
                    itemCount: _messages.length + 1,
                    itemBuilder: (context, index) {
                      if (index == _messages.length) {
                        return _loading
                            ? const Padding(
                                padding: EdgeInsets.symmetric(vertical: 10),
                                child: Center(
                                  child: CircularProgressIndicator(),
                                ),
                              )
                            : const SizedBox(height: 4);
                      }
                      return _buildMessageBubble(_messages[index]);
                    },
                  ),
                ),
                Container(
                  padding: const EdgeInsets.fromLTRB(16, 10, 16, 16),
                  decoration: const BoxDecoration(
                    color: Colors.white,
                    border: Border(top: BorderSide(color: Color(0xFFD9E2EC))),
                  ),
                  child: Row(
                    children: [
                      Expanded(
                        child: TextField(
                          controller: _inputController,
                          textInputAction: TextInputAction.send,
                          onSubmitted: _submit,
                          decoration: InputDecoration(
                            hintText: 'Ask about hotels, traffic, routes...',
                            filled: true,
                            fillColor: const Color(0xFFF5F8FC),
                            border: OutlineInputBorder(
                              borderRadius: BorderRadius.circular(18),
                              borderSide: BorderSide.none,
                            ),
                            contentPadding: const EdgeInsets.symmetric(
                              horizontal: 16,
                              vertical: 14,
                            ),
                          ),
                        ),
                      ),
                      const SizedBox(width: 10),
                      FloatingActionButton(
                        heroTag: 'chat-send',
                        mini: true,
                        onPressed: _loading
                            ? null
                            : () => _submit(_inputController.text),
                        child: const Icon(Icons.send),
                      ),
                    ],
                  ),
                ),
              ],
            );
          },
        ),
      ),
    );
  }
}
