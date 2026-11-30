import 'dart:async';

import 'package:flutter/foundation.dart';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:go_router/go_router.dart';
import 'package:aifit_core/features/outfit/domain/outfit_models.dart';
import 'package:aifit_core/features/outfit/domain/saved_outfit_model.dart';
import 'package:aifit_core/features/wardrobe/domain/wardrobe_item_model.dart';
import '../../../../core/services/supabase_client.dart';
import '../../../../core/widgets/app_network_image.dart';
import '../../data/saved_outfits_repository.dart';
import '../../services/hybrid_tryon_client.dart';

class HybridTryOnArguments {
  const HybridTryOnArguments({
    required this.outfitId,
    required this.itemIds,
    this.draft,
  });
  final String outfitId;
  final List<String> itemIds;
  final GeneratedOutfit? draft;
}

class HybridTryOnPage extends StatefulWidget {
  static void open(
    BuildContext context, {
    required String outfitId,
    required List<String> itemIds,
    GeneratedOutfit? draft,
  }) {
    context.push(
      '/hybrid-tryon',
      extra: HybridTryOnArguments(
        outfitId: outfitId,
        itemIds: itemIds,
        draft: draft,
      ),
    );
  }

  const HybridTryOnPage({
    super.key,
    this.outfitId,
    this.garments = const [],
    this.draft,
    this.client,
    this.pollInterval = const Duration(seconds: 3),
  });

  final String? outfitId;
  final List<WardrobeItem> garments;
  final GeneratedOutfit? draft;
  final HybridTryOnClient? client;
  final Duration pollInterval;

  @override
  State<HybridTryOnPage> createState() => _HybridTryOnPageState();
}

class _HybridTryOnPageState extends State<HybridTryOnPage> {
  late final _client = widget.client ?? HybridTryOnClient();
  final _jobs = <String, HybridTryOnJob>{};
  bool _cloud = false;
  bool _busy = false;
  int _pose = 0;
  int _top = 0;
  int _bottom = 0;
  String? _selectedGarment;
  String? _error;
  String? _persistedDraftId;

  List<WardrobeItem> get _compatible => widget.garments.where((item) {
    return const {
      'top',
      'bottom',
      'one_piece',
    }.contains(WardrobeItem.normalizeCategory(item.category));
  }).toList();

  HybridTryOnJob? get _job => _jobs[_selectedGarment];

  Future<void> _requestCloud() async {
    final garment = _selectedGarment;
    if (_busy || garment == null || widget.outfitId == null) return;
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      final draft = widget.draft;
      var outfitId = _persistedDraftId ?? widget.outfitId!;
      if (draft != null && _persistedDraftId == null) {
        final userId = AppSupabaseClient.client?.auth.currentUser?.id;
        if (userId == null) {
          throw const HybridTryOnException('Inicia sesión para usar la nube.');
        }
        outfitId = await SavedOutfitsRepository().saveOutfit(
          SavedOutfit.fromGeneratedOutfit(
            outfit: draft,
            intent: OutfitIntent(userPrompt: 'Selección del vestidor'),
            userId: userId,
            tryOnImageUrl: '',
          ),
        );
        _persistedDraftId = outfitId;
      }
      var job = _jobs[garment];
      // A retry consults the same job, so a delayed response never creates a new variant.
      job = job == null
          ? await _client.create(outfitId, garment)
          : await _client.status(job.id);
      if (!mounted) return;
      setState(() => _jobs[garment] = job!);
      for (var i = 0; i < 120 && job!.isPending; i++) {
        await Future<void>.delayed(widget.pollInterval);
        if (!mounted) return;
        job = await _client.status(job.id);
        if (!mounted) return;
        setState(() => _jobs[garment] = job!);
      }
      if (job!.isPending && mounted) {
        setState(
          () => _error =
              'El trabajo sigue en curso. Puedes volver a consultar sin generar otra imagen.',
        );
      }
    } on HybridTryOnException catch (error) {
      if (mounted) setState(() => _error = error.message);
    } catch (_) {
      if (mounted) {
        setState(
          () => _error =
              'No se pudo preparar el probador en la nube. Vuelve a consultar sin crear una variante.',
        );
      }
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final compatible = _compatible;
    _selectedGarment ??= compatible.firstOrNull?.id;
    final job = _job;
    return Scaffold(
      appBar: AppBar(title: const Text('Probador')),
      body: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          Wrap(
            spacing: 8,
            children: [
              ChoiceChip(
                label: const Text('En el teléfono'),
                selected: !_cloud,
                onSelected: (_) => setState(() => _cloud = false),
              ),
              ChoiceChip(
                label: const Text('Ver realista en la nube'),
                selected: _cloud,
                onSelected: (_) => setState(() => _cloud = true),
              ),
            ],
          ),
          const SizedBox(height: 16),
          if (!_cloud) ...[
            const Text(
              'Demostración con avatar y prendas genéricas. No representa tu cuerpo ni las prendas de este outfit.',
            ),
            const SizedBox(height: 8),
            SizedBox(
              height: 380,
              child: LocalRigView(pose: _pose, top: _top, bottom: _bottom),
            ),
            const SizedBox(height: 8),
            const Text('Pose'),
            Wrap(
              spacing: 8,
              children: [
                for (final entry in const [
                  'De pie',
                  'Mano en cadera',
                  'Caminar',
                  'Saludar',
                ].asMap().entries)
                  ChoiceChip(
                    label: Text(entry.value),
                    selected: _pose == entry.key,
                    onSelected: (_) => setState(() => _pose = entry.key),
                  ),
              ],
            ),
            const SizedBox(height: 8),
            const Text('Superior de plantilla'),
            Wrap(
              spacing: 8,
              children: [
                for (final entry in const ['Vino', 'Azul'].asMap().entries)
                  ChoiceChip(
                    label: Text(entry.value),
                    selected: _top == entry.key,
                    onSelected: (_) => setState(() => _top = entry.key),
                  ),
              ],
            ),
            const Text('Inferior de plantilla'),
            Wrap(
              spacing: 8,
              children: [
                for (final entry in const ['Índigo', 'Gris'].asMap().entries)
                  ChoiceChip(
                    label: Text(entry.value),
                    selected: _bottom == entry.key,
                    onSelected: (_) => setState(() => _bottom = entry.key),
                  ),
              ],
            ),
            const SizedBox(height: 12),
            const Text(
              'Tus prendas reales aún no tienen plantillas locales preparadas. El calzado y los accesorios no se muestran en esta demo.',
            ),
          ] else ...[
            const Text(
              'Primera prueba: una sola prenda sobre tu foto de cuerpo. No genera el outfit completo, calzado, accesorios ni una escena nueva.',
            ),
            const SizedBox(height: 12),
            if (compatible.isEmpty || widget.outfitId == null)
              const Text(
                'Este look no tiene prendas compatibles disponibles. Abre un outfit guardado con una prenda superior, inferior o pieza única.',
              )
            else ...[
              DropdownButtonFormField<String>(
                initialValue: _selectedGarment,
                isExpanded: true,
                decoration: const InputDecoration(
                  labelText: 'Prenda para la prueba',
                ),
                items: [
                  for (final item in compatible)
                    DropdownMenuItem(
                      value: item.id,
                      child: Text(
                        item.name.isEmpty ? item.type : item.name,
                        overflow: TextOverflow.ellipsis,
                      ),
                    ),
                ],
                onChanged: _busy
                    ? null
                    : (value) => setState(() {
                        _selectedGarment = value;
                        _error = null;
                      }),
              ),
              const SizedBox(height: 16),
              FilledButton.icon(
                key: const ValueKey('request-cloud'),
                onPressed: _busy || job?.status == 'failed'
                    ? null
                    : _requestCloud,
                icon: const Icon(Icons.cloud_outlined),
                label: Text(
                  _busy
                      ? 'Procesando…'
                      : job == null
                      ? 'Generar esta prenda en la nube'
                      : 'Consultar resultado guardado',
                ),
              ),
            ],
            if (_busy)
              const Padding(
                padding: EdgeInsets.all(12),
                child: LinearProgressIndicator(),
              ),
            if (job != null)
              Text(switch (job.status) {
                'pending' => 'Trabajo en espera.',
                'running' => 'Generando en la nube…',
                'succeeded' =>
                  job.isCacheHit
                      ? 'Resultado recuperado sin generar de nuevo.'
                      : 'Imagen generada. Se reutilizará al consultar este look.',
                _ =>
                  'El trabajo falló o su resultado es incierto. No se reintentará automáticamente.',
              }),
            if (job?.status == 'succeeded')
              AppNetworkImage(
                imageUrl: job!.imageUrl!,
                fit: BoxFit.contain,
                errorWidget: const Text(
                  'No se pudo cargar la imagen. Consulta de nuevo para renovar el acceso.',
                ),
              ),
            if (_error != null)
              Semantics(
                liveRegion: true,
                child: Text(
                  _error!,
                  style: TextStyle(color: Theme.of(context).colorScheme.error),
                ),
              ),
            const SizedBox(height: 16),
            const Text(
              'La nube requiere que el servicio esté habilitado. Tus fotos se enviarán sólo al pulsar Generar. Puedes volver al modo local mientras esperas.',
            ),
          ],
        ],
      ),
    );
  }
}

class LocalRigView extends StatefulWidget {
  const LocalRigView({
    super.key,
    required this.pose,
    required this.top,
    required this.bottom,
  });
  final int pose;
  final int top;
  final int bottom;

  @override
  State<LocalRigView> createState() => _LocalRigViewState();
}

class _LocalRigViewState extends State<LocalRigView> {
  MethodChannel? _channel;
  String? _error;
  bool _ready = false;
  int _revision = 0;

  @override
  void didUpdateWidget(covariant LocalRigView oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (oldWidget.pose != widget.pose ||
        oldWidget.top != widget.top ||
        oldWidget.bottom != widget.bottom) {
      unawaited(_update());
    }
  }

  Future<void> _update() async {
    try {
      await _channel?.invokeMethod<void>('update', {
        'pose': widget.pose,
        'top': widget.top,
        'bottom': widget.bottom,
      });
    } on PlatformException {
      if (mounted) {
        setState(() => _error = 'No se pudo actualizar la vista local.');
      }
    }
  }

  void _status(dynamic result) {
    if (!mounted || result is! String) return;
    setState(() {
      _ready = result == 'ready';
      _error = result == 'error'
          ? 'No se pudo cargar el avatar local. Vuelve a cargar la vista.'
          : null;
    });
  }

  Future<void> _created(int id) async {
    _channel?.setMethodCallHandler(null);
    final channel = MethodChannel('aifit/rig/$id');
    _channel = channel;
    channel.setMethodCallHandler((call) async {
      if (call.method == 'status') _status(call.arguments);
    });
    try {
      _status(await channel.invokeMethod<String>('status'));
      await _update();
    } on PlatformException {
      _status('error');
    }
  }

  @override
  void dispose() {
    _channel?.setMethodCallHandler(null);
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    if (kIsWeb || defaultTargetPlatform != TargetPlatform.iOS) {
      return const Center(
        child: Text(
          'El visor local está preparado para iPhone. No necesita conexión con los recursos instalados.',
        ),
      );
    }
    return Stack(
      children: [
        Positioned.fill(
          child: UiKitView(
            key: ValueKey(_revision),
            viewType: 'aifit/rig',
            creationParamsCodec: const StandardMessageCodec(),
            creationParams: {
              'pose': widget.pose,
              'top': widget.top,
              'bottom': widget.bottom,
            },
            onPlatformViewCreated: _created,
          ),
        ),
        if (!_ready)
          Positioned.fill(
            child: ColoredBox(
              color: Theme.of(context).colorScheme.surface,
              child: Center(
                child: _error == null
                    ? const CircularProgressIndicator()
                    : Column(
                        mainAxisSize: MainAxisSize.min,
                        children: [
                          Text(_error!, textAlign: TextAlign.center),
                          TextButton(
                            onPressed: () => setState(() {
                              _error = null;
                              _revision++;
                            }),
                            child: const Text('Volver a cargar'),
                          ),
                        ],
                      ),
              ),
            ),
          ),
      ],
    );
  }
}
