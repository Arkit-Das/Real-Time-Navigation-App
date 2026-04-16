import 'package:flutter/material.dart';
import 'package:geolocator/geolocator.dart';
import 'package:go_router/go_router.dart';
import 'package:speech_to_text/speech_to_text.dart';

import 'package:navigate/app/navigation_controller.dart';
import 'package:navigate/app/navigation_state.dart';

class VoiceAssistantScreen extends StatefulWidget {
  const VoiceAssistantScreen({super.key, required this.controller});

  final NavigationController controller;

  @override
  State<VoiceAssistantScreen> createState() => _VoiceAssistantScreenState();
}

class _VoiceAssistantScreenState extends State<VoiceAssistantScreen> {
  final SpeechToText _speech = SpeechToText();
  bool _ready = false;
  bool _listening = false;
  bool _isStopping = false;
  String _partialText = '';
  double _confidence = 0.0;
  String? _speechInitError;
  String? _localeId;

  @override
  void initState() {
    super.initState();
    _initSpeech();
  }

  Future<void> _initSpeech() async {
    try {
      _ready = await _speech.initialize(
        onStatus: (status) {
          if (status == 'done' || status == 'notListening') {
            _stopAndProcess();
          }
        },
        onError: (error) {
          setState(() {
            _listening = false;
            _speechInitError = error.errorMsg;
          });
          if (mounted) {
            ScaffoldMessenger.of(context).showSnackBar(
              SnackBar(content: Text('Voice input error: ${error.errorMsg}')),
            );
          }
        },
      );
      if (_ready) {
        await _resolvePreferredLocale();
      }
      if (!_ready && _speechInitError == null) {
        _speechInitError =
            'Microphone permission is denied or speech service is unavailable.';
      }
    } catch (error) {
      _ready = false;
      _speechInitError = error.toString();
    }

    if (mounted) {
      setState(() {});
    }
  }

  Future<void> _resolvePreferredLocale() async {
    try {
      final locales = await _speech.locales();
      const preferred = ['en_IN', 'en_US'];
      for (final code in preferred) {
        final hasCode = locales.any((locale) => locale.localeId == code);
        if (hasCode) {
          _localeId = code;
          return;
        }
      }
      _localeId = locales.isEmpty ? null : locales.first.localeId;
    } catch (_) {
      _localeId = null;
    }
  }

  void _showPermissionHelp() {
    final message =
        _speechInitError ??
        'Microphone permission denied or speech service unavailable.';
    ScaffoldMessenger.of(context).showSnackBar(
      SnackBar(
        content: Text(message),
        action: SnackBarAction(
          label: 'Open settings',
          onPressed: () {
            Geolocator.openAppSettings();
          },
        ),
      ),
    );
  }

  Future<void> _startListening() async {
    if (!_ready) {
      await _initSpeech();
    }
    if (!_ready) {
      if (mounted) {
        _showPermissionHelp();
      }
      return;
    }

    widget.controller.beginListening();
    setState(() {
      _listening = true;
      _partialText = '';
      _confidence = 0.0;
    });

    try {
      await _speech.listen(
        onResult: (result) {
          setState(() {
            _partialText = result.recognizedWords;
            _confidence = result.confidence;
          });
          widget.controller.setSearchDraft(_partialText);
          widget.controller.updateTranscript(_partialText);
          if (result.finalResult) {
            _stopAndProcess();
          }
        },
        listenFor: const Duration(seconds: 25),
        pauseFor: const Duration(seconds: 2),
        localeId: _localeId,
        listenOptions: SpeechListenOptions(
          partialResults: true,
          listenMode: ListenMode.dictation,
        ),
      );
    } catch (error) {
      setState(() {
        _listening = false;
        _speechInitError = error.toString();
      });
      if (mounted) {
        _showPermissionHelp();
      }
      return;
    }
  }

  Future<void> _stopAndProcess() async {
    if (_isStopping) {
      return;
    }
    _isStopping = true;
    try {
      if (_speech.isListening) {
        await _speech.stop();
      }
      if (_partialText.trim().isEmpty) {
        setState(() => _listening = false);
        if (mounted) {
          ScaffoldMessenger.of(context).showSnackBar(
            const SnackBar(
              content: Text('No speech detected. Please try again.'),
            ),
          );
        }
        return;
      }

      setState(() => _listening = false);
      await widget.controller.submitVoiceRecognition(_partialText, _confidence);
      if (!mounted) return;
      if (widget.controller.state == NavigationFlowState.routeReady) {
        context.pushReplacement('/map');
      }
    } finally {
      _isStopping = false;
    }
  }

  @override
  Widget build(BuildContext context) {
    final state = widget.controller.state;

    return Scaffold(
      backgroundColor: const Color(0xFF0B1020),
      body: SafeArea(
        child: Padding(
          padding: const EdgeInsets.all(20),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              Row(
                children: [
                  IconButton(
                    onPressed: () => context.pop(),
                    icon: const Icon(Icons.close, color: Colors.white),
                  ),
                  const Spacer(),
                  const Text(
                    'Assistant',
                    style: TextStyle(
                      color: Colors.white,
                      fontSize: 18,
                      fontWeight: FontWeight.w700,
                    ),
                  ),
                  const Spacer(),
                  const SizedBox(width: 48),
                ],
              ),
              const SizedBox(height: 24),
              Expanded(
                child: Column(
                  mainAxisAlignment: MainAxisAlignment.center,
                  children: [
                    AnimatedContainer(
                      duration: const Duration(milliseconds: 300),
                      width: _listening ? 180 : 130,
                      height: _listening ? 180 : 130,
                      decoration: BoxDecoration(
                        shape: BoxShape.circle,
                        gradient: RadialGradient(
                          colors: _listening
                              ? [Colors.blueAccent, Colors.indigo]
                              : [Colors.white24, Colors.white10],
                        ),
                      ),
                      child: const Icon(
                        Icons.mic,
                        color: Colors.white,
                        size: 56,
                      ),
                    ),
                    const SizedBox(height: 24),
                    Text(
                      _listening
                          ? 'Listening...'
                          : 'Tap and speak a destination or task',
                      style: const TextStyle(
                        color: Colors.white,
                        fontSize: 20,
                        fontWeight: FontWeight.w700,
                      ),
                      textAlign: TextAlign.center,
                    ),
                    const SizedBox(height: 14),
                    Text(
                      _partialText.isEmpty
                          ? 'Voice input will update live transcription here.'
                          : _partialText,
                      style: TextStyle(
                        color: Colors.white.withValues(alpha: 0.8),
                        fontSize: 15,
                      ),
                      textAlign: TextAlign.center,
                    ),
                    const SizedBox(height: 22),
                    if (_partialText.isNotEmpty)
                      Text(
                        'Confidence: ${(_confidence * 100).toStringAsFixed(0)}%',
                        style: TextStyle(
                          color: Colors.white.withValues(alpha: 0.7),
                          fontSize: 12,
                        ),
                      ),
                    if (widget.controller.isProcessing ||
                        state == NavigationFlowState.processing)
                      const CircularProgressIndicator(),
                    if (widget.controller.session?.lastError != null)
                      Padding(
                        padding: const EdgeInsets.only(top: 16),
                        child: Text(
                          widget.controller.session!.lastError!,
                          style: const TextStyle(color: Colors.redAccent),
                          textAlign: TextAlign.center,
                        ),
                      ),
                  ],
                ),
              ),
              ElevatedButton.icon(
                onPressed: _listening ? _stopAndProcess : _startListening,
                icon: Icon(_listening ? Icons.stop : Icons.mic),
                label: Text(_listening ? 'Stop and process' : 'Push to talk'),
                style: ElevatedButton.styleFrom(
                  padding: const EdgeInsets.symmetric(vertical: 16),
                ),
              ),
              const SizedBox(height: 12),
              TextButton(
                onPressed: () => context.pushReplacement('/map'),
                child: const Text(
                  'Skip to map view',
                  style: TextStyle(color: Colors.white),
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}
