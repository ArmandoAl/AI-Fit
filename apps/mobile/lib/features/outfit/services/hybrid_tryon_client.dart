import '../../../core/services/supabase_client.dart';

/// Only user-selected cloud requests reach this client; local rendering never does.
class HybridTryOnClient {
  HybridTryOnClient({
    Future<Map<String, dynamic>> Function(Map<String, dynamic>)? invoke,
  }) : _invoke = invoke ?? _invokeSupabase;
  final Future<Map<String, dynamic>> Function(Map<String, dynamic>) _invoke;

  static Future<Map<String, dynamic>> _invokeSupabase(
    Map<String, dynamic> body,
  ) async {
    final client = AppSupabaseClient.client;
    if (client == null || client.auth.currentSession == null) {
      throw const HybridTryOnException(
        'La nube no está configurada o la sesión no está activa.',
      );
    }
    try {
      final response = await client.functions.invoke(
        'tryon-hybrid',
        body: body,
      );
      if (response.data is! Map || response.status >= 400) {
        throw const HybridTryOnException(
          'El probador en la nube no está disponible.',
        );
      }
      return Map<String, dynamic>.from(response.data as Map);
    } on HybridTryOnException {
      rethrow;
    } catch (_) {
      throw const HybridTryOnException(
        'No se pudo consultar la nube. Comprueba tu conexión o vuelve a consultar el trabajo.',
      );
    }
  }

  Future<HybridTryOnJob> create(String outfitId, String garmentItemId) async {
    return HybridTryOnJob.fromJson(
      await _invoke({
        'action': 'create',
        'outfitId': outfitId,
        'garmentItemId': garmentItemId,
      }),
    );
  }

  Future<HybridTryOnJob> status(String jobId) async {
    return HybridTryOnJob.fromJson(
      await _invoke({'action': 'status', 'jobId': jobId}),
    );
  }
}

class HybridTryOnException implements Exception {
  const HybridTryOnException(this.message);
  final String message;
  @override
  String toString() => message;
}

class HybridTryOnJob {
  const HybridTryOnJob({
    required this.id,
    required this.status,
    this.imageUrl,
    this.error,
    this.isCacheHit = false,
  });
  final String id;
  final String status;
  final String? imageUrl;
  final String? error;
  final bool isCacheHit;
  bool get isPending => status == 'pending' || status == 'running';

  factory HybridTryOnJob.fromJson(Map<String, dynamic> data) {
    final id = data['jobId'];
    final status = data['status'];
    if (id is! String ||
        id.isEmpty ||
        !const {'pending', 'running', 'succeeded', 'failed'}.contains(status)) {
      throw const HybridTryOnException(
        'La nube no está disponible o respondió con un formato no válido.',
      );
    }
    final url = data['imageUrl'];
    if (status == 'succeeded' &&
        (url is! String ||
            Uri.tryParse(url)?.scheme != 'https' ||
            Uri.tryParse(url)?.host.isEmpty != false)) {
      throw const HybridTryOnException(
        'El resultado no tiene una imagen segura disponible.',
      );
    }
    return HybridTryOnJob(
      id: id,
      status: status as String,
      imageUrl: url is String ? url : null,
      error: data['error'] is String ? data['error'] as String : null,
      isCacheHit: data['isCacheHit'] == true,
    );
  }
}
