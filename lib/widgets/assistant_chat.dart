import 'package:flutter/material.dart';
import 'package:navigate/model/navigation_models.dart';

class AssistantChat extends StatefulWidget {
  const AssistantChat({
    super.key,
    required this.onSubmit,
    required this.enabled,
    required this.latestPlan,
  });

  final Future<void> Function(String message) onSubmit;
  final bool enabled;
  final AssistantPlanModel? latestPlan;

  @override
  State<AssistantChat> createState() => _AssistantChatState();
}

class _AssistantChatState extends State<AssistantChat> {
  final TextEditingController _chatController = TextEditingController();
  bool _loading = false;

  @override
  void dispose() {
    _chatController.dispose();
    super.dispose();
  }

  Future<void> _send() async {
    final message = _chatController.text.trim();
    if (message.isEmpty || !widget.enabled) {
      return;
    }

    setState(() => _loading = true);
    try {
      await widget.onSubmit(message);
      _chatController.clear();
    } finally {
      if (mounted) {
        setState(() => _loading = false);
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    final plan = widget.latestPlan;
    return Container(
      padding: const EdgeInsets.all(12),
      decoration: BoxDecoration(
        color: Colors.white,
        borderRadius: BorderRadius.circular(16),
        border: Border.all(color: const Color(0xFFD8E2EB)),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          const Text(
            'Smart Assistant',
            style: TextStyle(fontWeight: FontWeight.w700),
          ),
          const SizedBox(height: 8),
          TextField(
            controller: _chatController,
            enabled: widget.enabled,
            decoration: InputDecoration(
              hintText: 'Example: Pick up medicine on way to airport',
              suffixIcon: IconButton(
                onPressed: _loading ? null : _send,
                icon: _loading
                    ? const SizedBox(
                        width: 16,
                        height: 16,
                        child: CircularProgressIndicator(strokeWidth: 2),
                      )
                    : const Icon(Icons.send),
              ),
              border: const OutlineInputBorder(),
            ),
            onSubmitted: (_) => _send(),
          ),
          if (!widget.enabled)
            const Padding(
              padding: EdgeInsets.only(top: 8),
              child: Text(
                'Enable Smart Assistant to use NLP planning.',
                style: TextStyle(fontSize: 12, color: Colors.grey),
              ),
            ),
          if (plan != null) ...[
            const SizedBox(height: 10),
            Text(
              'Parsed: ${plan.parsedIntent}',
              style: const TextStyle(fontSize: 12),
            ),
            Text(
              'Added stops: ${plan.stopsAdded.join(', ')}',
              style: const TextStyle(fontSize: 12),
            ),
            Text(
              'ETA: ${plan.eta} | Distance: ${plan.distance}',
              style: const TextStyle(fontSize: 12, fontWeight: FontWeight.w600),
            ),
          ],
        ],
      ),
    );
  }
}
