# Resultados iniciales del laboratorio

Medidos el 2026-11-24 en `hpmeserver`, Ryzen 5 5500U y 14.45 GiB de RAM. La MacBook Air M4 y el iPhone 17 todavía no se han utilizado para medir este laboratorio.

## Composición local

El compositor pasó siete pruebas: transparencia, máscara de oclusión, alineación con rotación y escala, rechazo de puntos degenerados, invalidación por cambio de recurso, reconstrucción de una salida corrupta y límites de rutas/tamaño.

Con tres capas sintéticas a 768 × 1024 y veinte repeticiones, Pillow 12.0.0 tardó una mediana de **66.53 ms** y un máximo de **75.44 ms** en renderizar. El proceso completo —lectura, veinte renders y guardado— tardó **1,385.54 ms**. Una lectura posterior con caché válida tardó **37.91 ms**. La caché todavía lee los recursos para calcular su huella.

Son tiempos de composición de figuras preparadas. No incluyen segmentación de ropa, captura, creación de máscaras, inferencia ni transmisión. No acreditan fidelidad sobre fotos reales ni rendimiento en iPhone.

Artefactos locales ignorados por Git: `output/layers.png`, su reporte `output/layers.json` y `private/synthetic/manifest.json`.

## Prueba 3D

Blender **4.5.9 LTS**, portable verificado con el manifiesto SHA-256 oficial, exportó una escena con **15 mallas separadas**, **1,924 triángulos** y un GLB de **73,812 bytes**. El script completó exportación, guardado y render en **2.39 segundos**, usando CPU, dos hilos y ocho muestras a 384 × 512. El tiempo no incluye descarga ni arranque del proceso Blender.

Se inspeccionó el render. Es un maniquí geométrico de prueba con prendas sintéticas; conserva intersecciones y formas simplificadas. No es una reconstrucción, un avatar personalizado, una simulación de tela ni una malla con rig. Prueba que el servidor puede preparar y exportar recursos 3D pequeños sin CUDA.

Artefactos locales ignorados: `output/3d/synthetic_outfit.blend`, `.glb`, `.png` y `report.json`. La exportación GLB todavía debe probarse en el visor o motor que se elija para iOS.

## Auditoría de modelos

Se consultaron metadatos y código públicos sin descargar pesos ni ejecutar inferencia.

| Modelo | Revisión de pesos | Revisión de código | Tamaño identificado |
| --- | --- | --- | --- |
| Mobile-VTON | `0063147c171518b391fff5e44d04555c12370c35` | `57410f20ac0e1703af795702e10473565feaa711` | 3,752,217,232 bytes en siete archivos |
| FASHN VTON 1.5 | `7720683168567eb5a2a4c67f15116c6e29c83ded` | `7c0f10af3f91ad4048fe9729c470a13ef905d25a` | 1,943,668,048 bytes en el modelo principal |

El código consultado no contiene archivos Apple identificados por la auditoría. En Mobile-VTON falta el `environment.yaml` referenciado por su README. Eso justifica una evaluación de portabilidad antes de instalar el stack completo; no demuestra imposibilidad de conversión.

## Próximo experimento

Seleccionar fotos y conocer la RAM de la Mac. Preparar un montaje real con dos prendas y un avatar estático ajustado mediante referencias. Después evaluar qué aporta un modelo preentrenado frente a esos recursos, y medir cualquier candidato móvil en el iPhone real. El servidor queda preparado para las tareas ligeras; entrenamiento y reconstrucciones CUDA intensivas no forman parte de esta primera prueba.

## MacBook Air M4 (2026-11-24)

Apple M4, **24 GiB** de RAM, macOS 27.2, 44 GiB libres en el disco interno al iniciar. Modelos, pesos, cachés y salidas en el SSD externo (`ssd_env.sh`). iPhone 17 no conectado: sin mediciones en dispositivo.

### Reproducción

| Prueba | Resultado |
| --- | --- |
| Tests del compositor | 7/7, Python 3.12, Pillow 12.0.0 |
| Composición 768 × 1024, 3 capas, 20 repeticiones | mediana **24.19 ms**, máximo 25.57 ms, total 497 ms; caché válida 19.54 ms; pico 50 MiB |
| Escena Blender 5.1.0 (SSD), CPU, 2 hilos | 15 mallas, 1,924 triángulos, GLB 70,860 B, **USDZ 51,437 B**; script 0.92 s, proceso 1.89 s, pico RSS 638 MiB |
| USDZ | `usdchecker --arkit` correcto tras excluir mundo, luces y cámaras (Blender empaquetaba un `.hdr` no admitido) |

Blender 4.5.9 dio la misma geometría (1,924 triángulos). El tamaño del GLB varía unos bytes entre ejecuciones.

### Modelos: auditoría y licencias

`model_audit.py` reprodujo las revisiones anteriores. Dependencias de FASHN descargadas en revisiones fijas: DWPose `548b5df25b84d9f4aac0611dfa1c2a7a12f15571` (Apache 2.0, 351 MB) y fashn-human-parser `1f80c34dbab321c5730dda5c3fea279fd3e97498` (256 MB). **El parser hereda la licencia NVIDIA de SegFormer, que limita el uso a fines no comerciales**: el pipeline completo de FASHN no es Apache 2.0 de extremo a extremo. Mobile-VTON es CC BY-NC-SA. Para un producto, ambos necesitan revisión legal o sustituir el parser. Mobile-VTON no se descargó.

### FASHN VTON 1.5 en MPS

Bloqueos concretos y soluciones locales:

1. `onnxruntime-gpu` no existe para macOS → `onnxruntime` normal; DWPose usa `CPUExecutionProvider`.
2. `rope()` usa `float64` en el dispositivo: `TypeError ... MPS framework doesn't support float64`. `mps_probe.rope_cpu64` calcula la tabla en CPU y la mueve a MPS.
3. El pipeline sólo elige CUDA o CPU; con `device='mps'` funciona, pero parser y pose se quedan en CPU.

Paso condicional + incondicional (CFG), 864 × 576, mismos pesos aleatorios con semilla: MPS fp32 15.4–16.4 s, fp16 12.2–12.8 s, bf16 13.2–13.9 s por paso; CPU fp32 33.3 s. Diferencia frente a CPU fp32: fp16 máx. 0.0053, bf16 máx. 0.036. Memoria MPS: 8.0 GiB fp32, 4.0 GiB fp16.

Pipeline completo con pesos reales, fp16, 30 pasos, imágenes de ejemplo públicas del repositorio (no fotos personales):

| Etapa | Frío | Caliente |
| --- | --- | --- |
| Carga de modelos | 11.6 s | — |
| DWPose (persona + prenda) | 2.9 + 1.4 s | 0.3 + 0.3 s |
| Parser (persona + prenda) | 3.0 + 1.6 s | 1.5 + 1.0 s |
| Muestreo 30 pasos | 529.6 s | 429.1 s |
| **Total** | **539.3 s** | **432.2 s** |

Pico MPS 6.07 GiB; RSS del proceso 2.64 GiB. Inspección visual: la camiseta se transfiere con su logotipo y la persona se conserva. Es una sola pareja de ejemplo, no una evaluación de fidelidad sobre la usuaria.

### Core ML (sólo el denoiser)

`coreml_export.py` convierte **un paso condicional del MMDiT** a `mlprogram` fp16, entrada fija 864 × 576, iOS 18. Requirió:

- `numpy<2.4`: coremltools 9.0 convierte arrays de longitud 1 con `int()`, operación que numpy 2.5 rechaza.
- Parches limitados a la exportación y verificados contra el código original: ids sin `index_put`, RoPE sin `einsum` y con rango ≤ 5 (Core ML no admite rango 6).

Resultados (pesos reales, entradas aleatorias fijas, referencia PyTorch CPU fp32 12.79 s, |salida| media 0.719):

| Unidades | Latencia (1.ª, 2.ª) | Error máx. | Error medio |
| --- | --- | --- | --- |
| CPU_AND_GPU | 6.27 s, 4.51 s | 0.0061 | 0.00086 |
| CPU_AND_NE | 24.3 s, 33.6 s | 0.0396 | 0.0042 |
| ALL | 21.1 s, 43.9 s | 0.0396 | 0.0042 |

Paquete de 1.95 GB. La conversión tardó 116 s, con un pico de memoria de 25.7 GB (provoca swap en la Mac de 24 GiB). En la Mac, la ruta GPU de Core ML es unas 2.5 veces más rápida por paso que PyTorch MPS. Aun así, 30 pasos con CFG suponen 60 evaluaciones: **unos 4.5 min en la Mac con Core ML, antes de contar pose y parser**.

### Qué falta para hablar de iPhone

No está convertido: DWPose (ONNX), el parser SegFormer, el bucle Euler/CFG, el preprocesamiento (máscaras, agnóstico, resize/pad) ni el postprocesamiento. Un modelo de 1.95 GB en fp16 más activaciones, con 60 evaluaciones por imagen, apunta a minutos por imagen y a riesgo de superar el límite de memoria de la app en iOS. Antes de medir en un iPhone 17 conviene considerar cuantización a 8/6 bits (comparando la salida contra fp16), menos pasos, resolución menor o una ruta de capas sin difusión para el uso diario. No se entrenó ni destiló nada.

### Fotos reales de la usuaria (2026-11-25, sin publicar imágenes)

26 fotos casuales recibidas, copiadas sin modificar al SSD (`private/subject/references`, con su lista SHA-256). `pose_report.py` (DWPose local) y revisión manual:

- 26/26 son frontales o selfies. **0 de espalda real y 0 de perfil de pie**; una sentada de espalda parcial.
- Cuerpo entero de pie: ninguno utilizable (uno nocturno con otra persona y una captura de pantalla).
- 8 fotos incluyen a otras personas y no se usan para modelar.
- Poses, cámaras y luces distintas: **no sirven para composición por capas alineada ni para ajustar un avatar 3D**. No se generó un avatar personalizado, para no inventar proporciones.

Prueba de FASHN con su foto frontal más completa como persona y dos prendas suyas tomadas de otras fotos (tops, fp16, 30 pasos): **463.5 s** y **631.1 s** por imagen. Las prendas se transfieren de forma reconocible. Con el modo sin segmentación queda un resto de la prenda original en la cintura, y la chaqueta toma una forma distinta de la real porque la foto de origen sólo la mostraba en parte. Son imágenes generadas, no capturas.

`capture_guide.html` genera la guía de sesión fotográfica (`output/guia_fotos_avatar.pdf`) con siluetas propias, sin fotos personales.

## Avatar con esqueleto y prendas separadas (base genérica, 2026-11-25)

`rig_avatar.py` (Blender 5.1, CPU) genera:
- Un cuerpo base con proporciones parametrizables (`--body-json`).
- Un esqueleto de 19 huesos con pesos automáticos.
- Prendas de plantilla (superior e inferior) recortadas de la superficie del cuerpo. Comparten sus pesos, así que siguen cualquier pose.
- Cuatro poses (A, mano en la cadera, caminar, saludar) de 1 s cada una en la animación.

La prenda superior recibe un atlas de textura: mitad izquierda para el frente, mitad derecha para la espalda. Ahí entrarán las fotos reales de cada prenda extendida.

| Métrica | Valor |
| --- | --- |
| Triángulos (cuerpo + 2 prendas) | 9,348 (presupuesto exploratorio 30,000) |
| GLB con animación | ~0.38 MB |
| USDZ con esqueleto y animación | 430,145 B, `usdchecker --arkit` correcto |
| Tiempo total (4 renders incluidos) | 6.2 s; RSS ~0.9 GiB |

No es la usuaria: es la base sobre la que se ajustarán proporciones y texturas con las fotos de la guía y su altura. No hay simulación de tela. La forma de cada prenda la da la plantilla; prendas con mucho volumen necesitarán plantillas propias. Pendiente: probar el USDZ en el iPhone (Quick Look/RealityKit) y medir memoria y fps.

## Servicio en la nube (preparado, sin desplegar)

`cloud/modal_fashn.py` sirve FASHN en una GPU L4 de Modal:
- Con los pesos en las revisiones fijadas.
- Con 1 contenedor como máximo, que se apaga tras 2 min sin uso.
- DWPose en CPU.
- Endpoint con autenticación de proxy de Modal.

Precio de lista consultado: L4 ~US$0.80/h facturada por segundo. Estimación sin medir: US$0.01–0.03 por imagen. `modal run` mide arranque en frío y en caliente con las imágenes de ejemplo públicas.

## Continuación del servidor (2026-11-30)

El estado `c8ab7ab` se recuperó en un worktree separado. Ver [informe completo](../../docs/TRYON_OVERNIGHT_RESULTS.md).

- Compositor: siete pruebas de base pasan; veinte renders sintéticos con mediana 66.2 ms (no iPhone).
- Blender 4.5.9 CPU/dos hilos: rig con atlas sintético F/B, 9,348 triángulos, tres mallas, un skin, 19 articulaciones animadas, 4,944 vértices con pesos válidos. GLB 328,060 B y USDZ 447,447 B; regeneración 19.57 s.
- Poses corregidas para seleccionar exactamente segundos 0/1/2/3. Renders revisados; roundtrip Blender del USDZ conserva mallas con skin y animación. No equivale a validación ARKit.
- Doce pruebas del laboratorio pasan con Blender configurado; siete pruebas móviles nuevas pasan. Suite móvil total: 49 pasan y fallan los dos smoke tests de prompts ya reproducidos en la base (42/2 antes del cambio).
- Nueve pruebas Deno del backend y seis pruebas Python de límites/imágenes pasan. Migración ejecutada en PGlite: permisos, RLS, cuotas, reutilización y persistencia del consumo tras borrado; no es estrés con conexiones PostgreSQL paralelas.
- Swift del visor y canal existente comprobado por tipos con Xcode 27.2/iPhoneOS, target iOS 15 y framework Flutter 3.50.0 cacheado. No fue un build completo de Runner ni ejecución iPhone.

No se usaron fotos personales ni GPU remota. Modal sólo pasó importación local de su definición y comprobación de metadatos de dependencias; build, latencia real, costo y licencias de distribución siguen pendientes. El pipeline generativo completo no se llevó al teléfono.
