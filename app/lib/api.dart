import 'dart:convert';

import 'package:http/http.dart' as http;

/// Where the agent backend runs. 10.0.2.2 is your computer as seen from the Android emulator.
/// Override with: flutter run --dart-define=API_URL=http://192.168.1.20:8000
const apiUrl = String.fromEnvironment('API_URL', defaultValue: 'http://10.0.2.2:8000');

class ChatMessage {
  ChatMessage(this.role, this.text, {this.steps = const []});
  final String role; // 'user' or 'assistant'
  final String text;
  final List<String> steps; // tools the agent called for this reply

  Map<String, String> toJson() => {'role': role, 'content': text};
}

class AgentApi {
  AgentApi({http.Client? client}) : _client = client ?? http.Client();
  final http.Client _client;

  /// Sends the whole conversation and returns the agent's reply.
  Future<ChatMessage> send(List<ChatMessage> history) async {
    final res = await _client
        .post(
          Uri.parse('$apiUrl/chat'),
          headers: {'Content-Type': 'application/json'},
          body: jsonEncode({'messages': history.map((m) => m.toJson()).toList()}),
        )
        .timeout(const Duration(minutes: 2));
    if (res.statusCode != 200) {
      throw Exception('Server error ${res.statusCode}: ${res.body}');
    }
    final data = jsonDecode(utf8.decode(res.bodyBytes)) as Map<String, dynamic>;
    final steps = (data['steps'] as List)
        .map((s) => (s as Map<String, dynamic>)['tool'] as String)
        .toList();
    return ChatMessage('assistant', data['reply'] as String, steps: steps);
  }
}
