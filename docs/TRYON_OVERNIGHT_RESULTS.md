# Continuación del probador híbrido: implementación preparada

Fecha: 2026-11-30. Base `c8ab7ab`; rama `feature/tryon-hybrid-night-continue`; worktree `/home/armando/projects/AI-Fit-tryon-night-continue`.

El bloqueo de traslado quedó resuelto. Se implementaron el rig reproducible, la pantalla móvil/puente nativo y el backend preparado, con pruebas locales. **No se ha demostrado todavía ejecución completa en iPhone ni inferencia real en Modal.**

## Conservación del estado anterior

- El checkout original `/home/armando/projects/AI-Fit` sigue en `dc4410f`, con su cambio preexistente de `apps/mobile/android/gradle.properties` y su `docs/TRYON_OVERNIGHT_RESULTS.md` intactos.
- Se copió ese informe sin modificar a `docs/TRYON_OVERNIGHT_BASELINE.md` en este worktree.
- No se fusionaron ramas base ni se cambiaron proyectos reales Supabase/Modal. No se buscaron ni copiaron fotos personales.

## Commits de implementación

| Commit | Cambio |
| --- | --- |
| `3d149a0` | Rig reproducible, validación/roundtrip y preparación de assets |
| `4555da5` | Visor RealityKit y pantalla local/nube, accesos y pruebas móviles |
| `7c9c540` | Endpoint, reserva SQL/cuotas, validación Modal y pruebas de backend |

La actualización de documentación posterior se identifica con `git log -1`.

## A. Rig y recursos

`rig_avatar.py` ahora valida parámetros numéricos/rangos antes de exportar y genera un atlas F/B sintético neutro. La animación empieza en frame cero para que la selección nativa corresponda exactamente a segundos 0, 1, 2 y 3.

`verify_rig.py` comprueba la geometría real, tres mallas independientes, skin compartido, 19 articulaciones animadas, pesos normalizados, atlas embebido y empaquetado USDZ. Las pruebas incluyen rechazo de datos/corrupción y reimportación real del USDZ en Blender. Se inspeccionaron los cuatro PNG de poses; no se observaron penetraciones mayores evidentes en el maniquí genérico.

Medidas de la última regeneración Linux, Blender 4.5.9, CPU/dos hilos:

| Medida | Resultado |
| --- | --- |
| Tiempo de script | 19.57 s |
| Triángulos | 9,348 |
| Mallas / skin / articulaciones animadas | 3 / 1 / 19 |
| Vértices con pesos válidos | 4,944 |
| GLB / USDZ | 328,060 / 447,447 bytes |

Las variantes de superior (vino/azul) e inferior (índigo/gris) son tintes independientes que conservan la textura, no archivos por combinación completa. No hay simulación de tela ni avatar personalizado.

Artefactos ignorados: `labs/tryon/output/avatar/` (GLB, USDZ, blend, atlas, cuatro renders y report.json); copia instalada en `apps/mobile/assets/tryon/avatar_rigged.usdz`. Para regenerar con un Blender existente:

```bash
export BLENDER=/home/armando/projects/AI-Fit/labs/tryon/.cache/blender-4.5.9-linux-x64/blender
scripts/prepare_tryon_assets.sh
python3 labs/tryon/verify_rig.py labs/tryon/output/avatar
BLENDER="$BLENDER" /home/armando/projects/AI-Fit/labs/tryon/.venv/bin/python -m unittest discover -s labs/tryon -p 'test_*.py' -v
```

El comando de instalación no busca fotos. En Mac se debe configurar `BLENDER` con el binario Apple Silicon ya instalado en el SSD. Si no está disponible, falla sin descargar/instalar otro.

## B. App móvil

Se añadió `/hybrid-tryon`, accesible desde las propuestas generadas, Atelier, Smart Wardrobe, detalle de outfit guardado y resultado. El modo local es el inicial, muestra cuatro poses y variantes sintéticas y explica que todavía no representa las prendas/cuerpo reales.

`RigPlatformView.swift` registra un Flutter PlatformView RealityKit. Carga el asset del bundle, busca prendas separadas, pausa la animación en el segundo seleccionado y aplica tintes PBR/SimpleMaterial preservando atlas. Recursos/materiales no compatibles producen error recuperable. Xcode incluye el nuevo archivo en Sources y `pubspec.yaml` incluye la carpeta de assets.

Abrir la pantalla, cambiar pose/prenda de plantilla o elegir la pestaña nube no inicia generación remota. El botón explícito solicita una sola prenda real compatible. En Smart Wardrobe el borrador se guarda sólo al pulsar nube. La ficha de prenda genera propuestas sin iniciar la imagen antigua automáticamente. El flujo nuevo no llama a Gemini/Seedream como respaldo ni elimina sus adaptadores.

El cliente conserva el jobId durante interrupciones de polling; consultar no crea otro trabajo. La reutilización del backend también cubre una respuesta inicial perdida o una nueva apertura. Un resultado incierto se muestra como fallido sin reintento automático. Sin configuración, la nube falla de forma controlada y el modo local permanece disponible.

## C. Backend y Modal

- Nueva función `tryon-hybrid`: create/status, autenticación por Supabase Auth y filtros de usuario, outfit, prenda y pertenencia.
- Fotos desde rutas privadas `user-media` del usuario. No se aceptan URLs ni userId del cliente. Primera foto corporal y una prenda compatible; `garment_photo_type=model` explícito. Para fotos flat-lay debe adaptarse ese contrato/versionado antes de inferencia.
- Caché por usuario, rutas, hashes/versiones de fotos, categoría y versión/ajustes del pipeline; URLs firmadas excluidas. Resultado privado en `generated`, ruta persistida y URL renovada al consultar.
- Reserva atómica SQL con bloqueo transaccional global y cuotas mensuales de llamadas global/usuario, antes de llamar a Modal. Sólo service_role ejecuta la reserva; RLS permite únicamente lectura propia a usuarios.
- El registro de reservas sobrevive al borrado de outfits/prendas/perfiles: borrar recursos no reinicia la cuota. La política futura de retención debe conservar los contadores agregados.
- Trabajo asíncrono con estado persistido y `waitUntil`; timeout de inferencia 95 s. Un worker perdido marca resultado incierto y no se relanza. **No es una cola externa duradera**; se debe medir el arranque real antes de habilitarlo y pasar a trabajo asíncrono del proveedor si no cabe en el tiempo de Edge Functions.
- Validación Python independiente de GPU: límite de cuerpo por streaming antes del JSON, base64 estricto, bytes/píxeles/dimensiones, categorías, pasos/semilla y rechazo de imágenes animadas/corruptas.

Configuración y próximos comandos: `supabase/functions/tryon-hybrid/README.md` y `labs/tryon/cloud/README.md`. Nombres nuevos de secretos/configuración: `TRYON_CLOUD_ENABLED`, `TRYON_MODAL_URL`, `TRYON_MODAL_KEY`, `TRYON_MODAL_SECRET`, `TRYON_MONTHLY_USER_LIMIT`, `TRYON_MONTHLY_GLOBAL_LIMIT`. La ausencia de configuración mantiene la creación deshabilitada. Las cuotas limitan llamadas, no garantizan un importe monetario.

## D. Verificaciones ejecutadas

| Comprobación | Resultado |
| --- | --- |
| Laboratorio/compositor/rig | 12/12, con Blender y sin skips |
| Compositor sintético, veinte renders | mediana 66.2 ms, máximo 68.0 ms; no benchmark iPhone |
| Core Dart puro | 15/15 |
| Supabase data con simulado | 9/9 |
| Pantalla/cliente híbrido | 7/7 |
| Suite móvil completa | 49 pasan, 2 fallan; base previa: 42 pasan, los mismos 2 fallan |
| Flutter analyze --no-fatal-infos | sin errores; aviso anterior de estilo en wardrobe_search_algorithm.dart:246 |
| Deno controlador/adaptador real con fetch simulado | 9/9 |
| Deno check / lint / formato | pasan; deno.json antiguo emite aviso por allowJs ignorado |
| Validación Python de imágenes | 6/6 |
| SQL real en PGlite 0.6.1 aislado | reserva, repetición, propiedad, cuotas, RLS, permisos y cuota persistente tras borrado pasan |
| Swift nativo, comprobación de tipos en Mac | pasa target iOS 15, Xcode 27.2, iPhoneOS SDK y framework Flutter 3.50.0 cacheado |
| Definición Modal | importada con importador real Modal 1.6.4 desde raíz; sin build ni GPU |
| Metadatos de dependencias Modal | 13 paquetes fijados con wheels Linux/universales compatibles según metadatos; no prueba del solver/build completo |

Cierre de comprobaciones de la entrega local: 10/10 controles del registro de aceptación satisfechos, sin abandonos; los tres bloques fueron reejecutados/revisados por el agente principal. Los pendientes de dispositivo y nube están expresamente fuera de esas comprobaciones locales.

Los dos fallos móviles anteriores están en smoke_test.dart: expectativas de `IdentityConsistencyPrompt` para prompt normal y pieza única/accesorios. Se reprodujeron en el checkout original antes del cambio. No se modificaron esos prompts para hacer pasar pruebas ajenas al alcance.

La comprobación SQL usa una base en memoria aislada, no el proyecto real. PGlite tiene una conexión; verifica la ejecución de la migración pero no simula contención entre varias conexiones. Las ocho solicitudes concurrentes del test Deno comprueban el controlador/adaptador simulado; sigue pendiente una prueba de contención sobre PostgreSQL desplegado.

Herramientas opcionales nuevas se aislaron en HDD verificado `/dev/sda1`: Deno 2.9.8, entorno Modal/FastAPI/Pillow y PGlite. No se añadieron dependencias de producción a Dart ni al backend para las pruebas SQL. No se instalaron pesos/Torch en el servidor. La caché Deno usa `/srv/storage/dev-cache/deno`.

Comandos de comprobación (desde la raíz, adaptando rutas de herramientas en otro equipo):

```bash
(cd packages/core && /home/armando/fvm/versions/3.47.1/bin/dart test)
(cd packages/supabase_data && /home/armando/fvm/versions/3.47.1/bin/dart test)
(cd apps/mobile && /home/armando/fvm/versions/3.47.1/bin/flutter test --no-pub test/features/outfit/hybrid_tryon_test.dart)
(cd apps/mobile && /home/armando/fvm/versions/3.47.1/bin/flutter analyze --no-pub --no-fatal-infos)
DENO_DIR=/srv/storage/dev-cache/deno /srv/storage/dev-tools/deno/deno test --allow-env supabase/functions/tryon-hybrid/
/home/armando/projects/AI-Fit/labs/tryon/.venv/bin/python -m unittest discover -s labs/tryon/cloud -p 'test_*.py' -v
PGLITE_MODULE=/srv/storage/dev-tools/aifit-sql-check/node_modules/@electric-sql/pglite/dist/index.js node scripts/test_tryon_sql.mjs
```

## Pendientes concretos

1. **Mac/iPhone:** obtener esta rama sin pisar trabajo local, preparar el asset con Blender existente y ejecutar Flutter/iOS con el SDK fijado por el proyecto. La comprobación Swift de esta entrega utilizó un framework cacheado distinto (3.50.0), por lo que no sustituye el build completo con Flutter 3.47.1. Conectar el iPhone 17 para probar poses, tintes, modo avión, memoria y fluidez. No se creó/duplicó ningún simulador; si hace falta, sólo usar el iPhone 16e existente.
2. **Modal:** cuenta habilitada, presupuesto autorizado, revisión de licencias/componentes y prueba con ejemplos públicos. Después, `modal run` frío/caliente y `modal deploy` según README. No se han ejecutado esos comandos ni medido costo/latencia de GPU.
3. **Supabase:** aplicar y validar migración/función en entorno de prueba, configurar secretos sólo en backend y comprobar auth/storage/contención reales antes de activar `TRYON_CLOUD_ENABLED=true`. Nada se desplegó ni aplicó al proyecto real.
4. **Fotos reales:** sesión de captura y altura pendientes para personalizar. El modo local sigue siendo una demo de plantillas, y la nube admite una sola prenda; no afirmar cobertura de outfit completo, calzado, accesorios o escenas nuevas.

No se usó la Mac como servidor ni se entrenó un modelo. La entrega prepara las dos rutas y prueba su lógica local; los resultados de calidad/rendimiento/costo reales todavía deben medirse.

## Actualización posterior: preview real en la Mac

Se obtuvo esta rama y se lanzó `lib/main_tryon_demo.dart` con Flutter 3.47.1/Xcode 27.2 en el único iPhone 16e existente (iOS 27.0), sin login ni env.json. El simulador confirmó carga del USDZ y cambios de pose; detectó un fallo de tinte por la agrupación de mallas de RealityKit que no se podía observar con el typecheck. Se corrigió buscando los nombres de materiales importados (iOS 18+) y comprobando que realmente se modifican materiales. Sistemas anteriores sólo pueden usar la ruta de componentes separados y fallan de forma controlada si la importación los agrupa.

Verificación: 8/8 pruebas Flutter y 1 XCTest nativo pasan. El XCTest carga el USDZ real y comprueba cambio independiente de materiales, atlas conservado, cuerpo intacto y rechazo de un nombre inexistente. Se alineó el deployment target de RunnerTests a iOS 17 (Podfile) para importar Runner. La prueba usa exclusivamente el simulador existente, con paralelismo desactivado. No es una medición del iPhone físico.

La demo quedó abierta para revisión. Instrucciones y prompt de reanudación en [TRYON_MAC_PREVIEW.md](TRYON_MAC_PREVIEW.md); capturas sintéticas locales en `labs/tryon/output/preview/`, ignoradas por Git. No se construyó todavía una versión artística de la usuaria ni se activó Modal.
