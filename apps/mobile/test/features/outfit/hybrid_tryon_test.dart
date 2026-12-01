import 'package:aifit/main_tryon_demo.dart' as demo;
import 'package:aifit/features/outfit/presentation/pages/hybrid_tryon_page.dart';
import 'package:aifit/features/outfit/services/hybrid_tryon_client.dart';
import 'package:aifit_core/features/wardrobe/domain/wardrobe_item_model.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  testWidgets('standalone demo opens offline without session or outfit', (
    tester,
  ) async {
    demo.main();
    await tester.pumpAndSettle();
    expect(find.byType(HybridTryOnPage), findsOneWidget);
    expect(find.text('En el teléfono'), findsOneWidget);
    expect(find.byKey(const ValueKey('request-cloud')), findsNothing);
  });

  final top = WardrobeItem(
    id: 'top-1',
    name: 'Camiseta',
    type: 'top',
    subType: 't-shirt',
    imageUrl: '',
    colors: [],
  );
  final dress = WardrobeItem(
    id: 'dress-1',
    name: 'Vestido',
    type: 'one_piece',
    subType: 'dress',
    imageUrl: '',
    colors: [],
  );

  test('validates job states and secure result URLs', () {
    expect(
      HybridTryOnJob.fromJson({'jobId': 'j', 'status': 'running'}).isPending,
      isTrue,
    );
    final cached = HybridTryOnJob.fromJson({
      'jobId': 'j',
      'status': 'succeeded',
      'imageUrl': 'https://storage.example/result.png',
      'isCacheHit': true,
    });
    expect(cached.isCacheHit, isTrue);
    for (final bad in [
      {'error': 'unconfigured'},
      {'jobId': 'j', 'status': 'unknown'},
      {
        'jobId': 'j',
        'status': 'succeeded',
        'imageUrl': 'http://unsafe.example/result.png',
      },
      {'jobId': 'j', 'status': 'succeeded', 'imageUrl': 'https:result.png'},
    ]) {
      expect(
        () => HybridTryOnJob.fromJson(bad),
        throwsA(isA<HybridTryOnException>()),
      );
    }
  });

  test('client sends only IDs and resumes the existing job', () async {
    final requests = <Map<String, dynamic>>[];
    final client = HybridTryOnClient(
      invoke: (body) async {
        requests.add(body);
        return {
          'jobId': 'j',
          'status': body['action'] == 'create' ? 'pending' : 'failed',
        };
      },
    );
    await client.create('outfit-1', 'top-1');
    await client.status('j');
    expect(requests, [
      {'action': 'create', 'outfitId': 'outfit-1', 'garmentItemId': 'top-1'},
      {'action': 'status', 'jobId': 'j'},
    ]);
  });

  testWidgets(
    'local controls and choosing cloud make no request until explicit generation',
    (tester) async {
      final requests = <Map<String, dynamic>>[];
      final client = HybridTryOnClient(
        invoke: (body) async {
          requests.add(body);
          return {'jobId': 'j', 'status': 'failed'};
        },
      );
      await tester.binding.setSurfaceSize(const Size(800, 1400));
      addTearDown(() => tester.binding.setSurfaceSize(null));
      await tester.binding.setSurfaceSize(const Size(800, 1400));
      addTearDown(() => tester.binding.setSurfaceSize(null));
      await tester.pumpWidget(
        MaterialApp(
          home: HybridTryOnPage(
            outfitId: 'outfit-1',
            garments: [top, dress],
            client: client,
          ),
        ),
      );
      expect(requests, isEmpty);
      await tester.ensureVisible(find.text('Mano en cadera'));
      await tester.tap(find.text('Mano en cadera'));
      await tester.pump();
      expect(requests, isEmpty);
      await tester.ensureVisible(find.text('Ver realista en la nube'));
      await tester.tap(find.text('Ver realista en la nube'));
      await tester.pumpAndSettle();
      expect(requests, isEmpty);
      expect(
        find.text(
          'Primera prueba: una sola prenda sobre tu foto de cuerpo. No genera el outfit completo, calzado, accesorios ni una escena nueva.',
        ),
        findsOneWidget,
      );
      await tester.tap(find.byKey(const ValueKey('request-cloud')));
      await tester.pumpAndSettle();
      expect(requests.length, 1);
      expect(
        find.textContaining('No se reintentará automáticamente'),
        findsOneWidget,
      );
      final button = tester.widget<FilledButton>(
        find.byKey(const ValueKey('request-cloud')),
      );
      expect(button.onPressed, isNull);
    },
  );

  testWidgets('pending work polls the same job and stops on terminal failure', (
    tester,
  ) async {
    final requests = <Map<String, dynamic>>[];
    final client = HybridTryOnClient(
      invoke: (body) async {
        requests.add(body);
        return {
          'jobId': 'j',
          'status': body['action'] == 'create' ? 'pending' : 'failed',
        };
      },
    );
    await tester.binding.setSurfaceSize(const Size(800, 1400));
    addTearDown(() => tester.binding.setSurfaceSize(null));
    await tester.pumpWidget(
      MaterialApp(
        home: HybridTryOnPage(
          outfitId: 'outfit-1',
          garments: [top],
          client: client,
          pollInterval: const Duration(milliseconds: 1),
        ),
      ),
    );
    await tester.tap(find.text('Ver realista en la nube'));
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const ValueKey('request-cloud')));
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 2));
    await tester.pumpAndSettle();
    expect(requests.map((r) => r['action']), ['create', 'status']);
    expect(requests.last['jobId'], 'j');
  });

  testWidgets('unavailable cloud stays recoverable and local remains usable', (
    tester,
  ) async {
    final client = HybridTryOnClient(
      invoke: (_) async => {'error': 'not configured'},
    );
    await tester.binding.setSurfaceSize(const Size(800, 1400));
    addTearDown(() => tester.binding.setSurfaceSize(null));
    await tester.pumpWidget(
      MaterialApp(
        home: HybridTryOnPage(
          outfitId: 'outfit-1',
          garments: [dress],
          client: client,
        ),
      ),
    );
    await tester.tap(find.text('Ver realista en la nube'));
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const ValueKey('request-cloud')));
    await tester.pumpAndSettle();
    expect(
      find.text(
        'La nube no está disponible o respondió con un formato no válido.',
      ),
      findsOneWidget,
    );
    await tester.tap(find.text('En el teléfono'));
    await tester.pumpAndSettle();
    expect(find.textContaining('Demostración con avatar'), findsOneWidget);
  });

  testWidgets('a polling interruption resumes the same reserved job', (
    tester,
  ) async {
    await tester.binding.setSurfaceSize(const Size(800, 1400));
    addTearDown(() => tester.binding.setSurfaceSize(null));
    final requests = <Map<String, dynamic>>[];
    var statusCalls = 0;
    final client = HybridTryOnClient(
      invoke: (body) async {
        requests.add(body);
        if (body['action'] == 'create') {
          return {'jobId': 'j', 'status': 'pending'};
        }
        if (statusCalls++ == 0) {
          throw const HybridTryOnException('Conexión interrumpida.');
        }
        return {'jobId': 'j', 'status': 'failed'};
      },
    );
    await tester.pumpWidget(
      MaterialApp(
        home: HybridTryOnPage(
          outfitId: 'o',
          garments: [top],
          client: client,
          pollInterval: const Duration(milliseconds: 1),
        ),
      ),
    );
    await tester.tap(find.text('Ver realista en la nube'));
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const ValueKey('request-cloud')));
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 2));
    await tester.pumpAndSettle();
    expect(find.text('Conexión interrumpida.'), findsOneWidget);
    await tester.tap(find.byKey(const ValueKey('request-cloud')));
    await tester.pumpAndSettle();
    expect(requests.map((r) => r['action']), ['create', 'status', 'status']);
    expect(requests.where((r) => r['action'] == 'create').length, 1);
  });

  testWidgets(
    'missing compatible garments never substitutes real outfit items',
    (tester) async {
      await tester.binding.setSurfaceSize(const Size(800, 1400));
      addTearDown(() => tester.binding.setSurfaceSize(null));
      await tester.binding.setSurfaceSize(const Size(800, 1400));
      addTearDown(() => tester.binding.setSurfaceSize(null));
      await tester.pumpWidget(
        const MaterialApp(home: HybridTryOnPage(outfitId: 'outfit-1')),
      );
      await tester.tap(find.text('Ver realista en la nube'));
      await tester.pumpAndSettle();
      expect(find.byKey(const ValueKey('request-cloud')), findsNothing);
      expect(
        find.textContaining('Este look no tiene prendas compatibles'),
        findsOneWidget,
      );
    },
  );
}
