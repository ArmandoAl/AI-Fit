# Contexto recuperado del chat: rig local y probador en nube

Resumen para el agente del servidor, preparado el 2026-11-30. **Este archivo contiene el contexto necesario de la conversación; no necesitas acceder al historial de la Mac.** Leer primero este documento y después `TRYON_OVERNIGHT_HANDOFF.md`, que contiene las instrucciones de ejecución.

Esto es una síntesis del chat original, contrastada con las notas del laboratorio; no una transcripción completa ni una nueva medición. Los acuerdos del usuario, resultados registrados y propuestas se distinguen a continuación.

## 1. Qué quería resolver Armando

AI-Fit es, de momento, una app para su novia. El objetivo es probar combinaciones de su ropa sin pagar una generación costosa cada vez. La preocupación era el costo del probador basado en APIs generativas, no eliminar todo uso de IA ni toda la nube.

La intención inicial era que el probador corriera en el **iPhone 17 de ella**. La MacBook Air M4 servía para investigar, preparar recursos y convertir modelos; no era el destino final del producto.

Después de las primeras pruebas, Armando aclaró:

- Acepta una nube económica si mejora la calidad y evita cargar la Mac.
- Prefiere alojar el modelo por nuestra cuenta, pagando cómputo bajo demanda.
- Su Mac ya tiene bastante carga y **no puede quedar disponible 24/7 como servidor**.
- Puede aceptar una estética estilizada, incluso inspirada en los años 2000. No eligió una dirección artística definitiva.
- Lo que le llamó la atención en otras apps fue ver **varias poses y ropa que acompaña el cuerpo**. Un montaje en una única pose no cubre toda esa intención.
- Quiere comparar ambos caminos y permitir elegir el local o la nube para un outfit especial con mejor calidad.

No se identificó la app o video de referencia. Las explicaciones del asistente sobre cómo lo hacían otros creadores fueron hipótesis, no una ingeniería inversa verificada.

## 2. Decisiones efectivamente aceptadas

### Ruta local: avatar con rig y prendas separadas

Se pasó de explorar composición 2D/paper doll a probar una **base 3D con esqueleto** para cubrir varias poses:

1. Cuerpo base genérico mientras faltan fotos adecuadas.
2. Prendas como mallas separadas, vinculadas al mismo esqueleto.
3. Plantillas de prendas con texturas derivadas, más adelante, de sus fotografías reales.
4. Biblioteca pequeña de poses; las prendas se deforman con el cuerpo.
5. Exportación GLB/USDZ y visualización prevista en iOS con RealityKit.

El término «paper doll» se usó para describir la experiencia de vestir un avatar. No obliga a abandonar el rig 3D ya construido ni a implementar además otro renderer 2D completo.

La forma de las prendas la determina una plantilla. Texturizarla no reconstruye automáticamente el volumen real de cada prenda. No se acordó desarrollar simulación física de tela, escaneo perfecto ni entrenamiento de un modelo por prenda.

### Ruta nube: FASHN alojado por nosotros

Armando eligió alojamiento propio frente a pagar la API comercial de FASHN. Se preparó **FASHN VTON 1.5 sobre Modal**, con GPU bajo demanda y apagado cuando no se usa. RunPod se mencionó como alternativa, pero el código entregado es para Modal.

El flujo previsto es:

1. Seleccionar un outfit y usar la visualización local.
2. Solicitar explícitamente «Ver realista» si se desea una imagen generada.
3. El backend autenticado llama al proveedor; el token no se incorpora a la app.
4. Guardar y reutilizar el resultado para no pagar otra generación al abrirlo.

La propuesta era sacar Gemini/Seedream del nuevo camino de generación visual del probador. Eso no equivale a borrar los adaptadores existentes ni todas las funciones de análisis de imagen de la app.

### Autorización en el chat

El 25 de noviembre, a las `22:11:59 UTC`, Armando escribió:

> Okey, bueno, como dices, podemos probar los dos flujos para ver cual funciona mejor y tal ves dejarle la opcion al usuario para usar el movil o el de la nube si para un outfit especial quiera tener la mejor calidad, asi que, dime que debmos hacer. Tienes permiso de hacer los ejerciciosy cambios necesario para detner lso dos, la parte movil con el paper doll o rl rig que mencionas, y tambien preparas para usar el servicio en la nube y me dices que debo hacer yo para habilitar el servicio

El siguiente encargo puede avanzar en implementación y pruebas locales con esa intención. **Crear/habilitar la cuenta, activar el servicio y medir consumo remoto quedaron pendientes de Armando.** No consta una prueba pagada ejecutada ni permiso para subir las fotos personales a Modal.

## 3. Trabajo realizado antes de cerrar la conversación

Base de código de la entrega: rama `feature/tryon-mac-evaluation`, commit `12ebc97cbbf6d0505493794471f81f46b6482ed9`. En el chat se dejó indicado que eran commits locales, sin push.

| Commit | Entrega registrada |
| --- | --- |
| `b38db37` | Investigación de alternativas de menor costo y flujo Git |
| `59dd4ac` | Laboratorio aislado de composición y recursos 3D |
| `52026e7` | Evaluación de FASHN en M4, MPS/Core ML y exportación USDZ |
| `6806ac6` | Evaluación de fotos, guía de captura y pruebas con fotos personales |
| `12ebc97` | Avatar con rig/prendas que siguen poses y servicio Modal preparado |

### Composición 2D

`labs/tryon/compose.py` compone capas con transparencia, máscaras de oclusión y alineación mediante puntos. Incluye caché y siete pruebas registradas.

Mediciones históricas con **tres capas sintéticas a 768 × 1024**, veinte repeticiones:

- Servidor: mediana de 66.53 ms por render.
- Mac M4: mediana de 24.19 ms por render.

Estos tiempos excluyen preparación de prendas, segmentación, inferencia y red. No son tiempos del iPhone ni demuestran calidad sobre un armario real. El compositor es Python de laboratorio; no estaba integrado como renderer móvil.

### FASHN en la Mac

Se ejecutó el pipeline con pesos preentrenados, sin entrenar desde cero. Se resolvieron incompatibilidades de entorno: ONNX Runtime CPU para pose, selección explícita de MPS y cálculo en CPU de una operación float64 no admitida por MPS.

Resultados históricos de ejemplo, fp16 y 30 pasos:

- Pipeline completo: 539.3 s en frío y 432.2 s en caliente.
- Pico MPS: aproximadamente 6.07 GiB.
- Conversión Core ML: **un paso del modelo principal**, paquete de aproximadamente 1.95 GB; unos 4.51 s por evaluación caliente en GPU de la Mac.
- Faltaban pose/parser, bucle de inferencia y pre/postprocesamiento para una app iPhone completa.

La conclusión operativa fue explorar el rig para el uso local diario y la nube para la generación realista. No se demostró que el pipeline generativo completo fuera usable dentro del iPhone. Tampoco se demostró que cualquier alternativa local futura sea imposible.

### Rig genérico

`labs/tryon/rig_avatar.py` produjo:

- Cuerpo genérico con proporciones parametrizables.
- Esqueleto de 19 huesos.
- Superior e inferior como piezas separadas, con pesos que siguen el rig.
- Cuatro poses: A/de pie, mano en cadera, caminar y saludar.
- Atlas de textura frente/espalda y textura sintética «AI FIT» para la prueba.
- GLB y USDZ con animación; 9,348 triángulos.
- USDZ de 430,145 bytes, validado con `usdchecker --arkit` en la Mac.

Se generaron renders y se propuso abrir el USDZ por AirDrop en el iPhone. **No se había probado en un iPhone ni integrado en la app.** La frase del chat «el del iPhone ya funciona» describía el recurso preparado, no una ejecución observada en dispositivo.

La exportación tenía poses en una animación secuencial. Un selector interactivo de poses y el intercambio de prendas dentro de RealityKit seguían pendientes.

### Servicio Modal

`labs/tryon/cloud/modal_fashn.py` quedó preparado con:

- GPU L4; como máximo un contenedor y apagado tras 120 segundos sin uso.
- Revisiones de código y pesos fijadas.
- DWPose en CPU.
- Endpoint con autenticación de proxy Modal.
- Procesamiento en memoria en el código, sin persistencia explícita de las fotos.

**No se desplegó ni se midió en Modal.** El endpoint procesa una persona y una prenda de categoría `tops`, `bottoms` o `one-pieces`; no hay soporte demostrado de outfits completos, accesorios o cambio de escenario.

La integración a través de Supabase, caché de resultados, reserva de trabajos y pantalla de elección todavía no estaban entregadas.

## 4. Fotos personales y personalización pendiente

Armando proporcionó fotos desde una carpeta elegida en su Mac. Se copiaron al SSD sin modificar los originales. Al final se habían evaluado 26 fotos casuales.

El análisis registrado encontró selfies/frontales, vistas sentadas y fotos con otras personas; no un conjunto de cuerpo entero de pie con frente, espalda y perfiles coherentes. Las fotos con otras personas se excluyeron del modelado. No se creó un avatar personalizado para evitar inventar proporciones.

Se probaron dos prendas sobre una foto de ella:

- Chaqueta: aproximadamente 463.5 s. Material/color reconocibles; forma distinta por referencia incompleta.
- Top tejido: aproximadamente 631.1 s. Prenda reconocible; quedaron restos de la ropa anterior en la cintura.

Son resultados generados y limitados a dos ejemplos, no una validación general de fidelidad.

Se preparó una guía PDF de cuatro páginas con siluetas genéricas, sin sus fotos, mediante `labs/tryon/capture_guide.html`. El archivo generado era `labs/tryon/output/guia_fotos_avatar.pdf`.

La captura solicitada incluía:

- Cuerpo entero de pie: frente, espalda, ambos perfiles y ambos tres cuartos, con brazos algo separados.
- Rostro: frente y vistas laterales/tres cuartos según la guía.
- Prendas solas por frente y espalda, y puestas con cámara, luz y pose constantes para alineación.
- Altura real; otras medidas eran opcionales.
- Cámara aproximadamente a la cintura, lente 1× y distancia de unos 2.5–3 m, con luz uniforme y ropa ajustada cómoda. No se necesitan fotos desnuda.

No consta la entrega de esa nueva sesión ni de la altura en el chat recuperado. El servidor debe seguir con material sintético mientras falten, sin buscar otras fotos personales.

## 5. Equipos, almacenamiento y recursos

| Equipo | Papel acordado | Situación registrada |
| --- | --- | --- |
| Servidor `hpmeserver` | Desarrollo, preparación ligera, Blender y pruebas | Ryzen 5 5500U, 14.45 GiB RAM, sin NVIDIA/CUDA |
| MacBook Air M4 | Preparación Apple, conversión, Xcode/firma y validación iOS | 24 GiB RAM; herramientas/pesos pesados en SSD externo |
| iPhone 17 de ella | Destino de visualización local y cliente de nube | Sin mediciones de rendimiento del laboratorio |
| Modal | Inferencia GPU opcional | Código preparado, cuenta/activación/medición pendientes |

Armando pidió expresamente que Blender, entornos de modelos, pesos y cachés pesadas de la Mac quedaran en el SSD. Se usó `/Volumes/AppleSSD/aifit-tryon` y `ssd_env.sh`. El swap y algunas cachés del sistema pueden ocupar disco interno aunque los archivos del proyecto estén en SSD; no se prometió poder redirigirlos.

Rutas históricas para localizar artefactos **en la Mac**, no dependencias que deba resolver el servidor:

| Recurso | Ruta histórica |
| --- | --- |
| Comparación privada de FASHN | `/Volumes/AppleSSD/aifit-tryon/private/results/compare.jpg` |
| Resultados personales individuales | `private/results/jacket_7823/` y `private/results/knit_c0dd/` bajo esa raíz |
| Hojas de referencia y análisis de poses | `/Volumes/AppleSSD/aifit-tryon/private/prepared/` |
| Inferencia pública de ejemplo | `/Volumes/AppleSSD/aifit-tryon/output/fashn/` |
| Exportación Core ML | `/Volumes/AppleSSD/aifit-tryon/output/coreml/` |
| Rig final | `/Volumes/AppleSSD/aifit-tryon/output/avatar/avatar_rigged.usdz` |
| Primera escena y composición sintética | `labs/tryon/output/3d/` y `labs/tryon/output/layers.png` en el repositorio de la Mac |

Estas rutas se recuperaron del chat; no se asegura que el SSD esté montado ni que todos los archivos sigan presentes. Fotos, pesos y resultados están ignorados por Git y **no viajarán con los dos Markdown ni con un bundle Git**. El servidor puede regenerar las pruebas sintéticas a partir del código.

## 6. Expectativas que deben corregirse al continuar

- **Precios:** se estimaron US$0.01–0.03 por imagen en GPU, unos US$1–3 por 100 imágenes y posibles créditos gratuitos. Fueron estimaciones del chat, no consumo observado ni tarifas verificadas hoy. No usarlas como presupuesto garantizado.
- **Facturación:** limitar a un contenedor no fija un máximo monetario. Arranque, construcción, inactividad antes de apagar y otros conceptos pueden generar costo. Hace falta medir y aplicar controles reales.
- **Calidad:** el rig no garantiza caída física, identidad exacta, ausencia de intersecciones ni compatibilidad de cualquier prenda. La personalización no se reduce necesariamente a cambiar una cara o una textura.
- **Dispositivo:** validar USDZ en Mac no demuestra fps, memoria, temperatura ni reproducción correcta en iPhone.
- **Licencias:** la auditoría registrada detectó restricciones no comerciales en el parser de FASHN y en Mobile-VTON. La afirmación del chat de que el uso privado «no tiene problema» no sustituye revisar los términos de todos los componentes y del uso concreto antes de distribuir/comercializar.
- **Privacidad:** procesar fotos en memoria en nuestro script no verifica todas las políticas del proveedor. Para la primera prueba remota se acordó emplear ejemplos públicos; el uso de fotos de ella en nube quedó por confirmar.

## 7. Qué debe recordar el agente del servidor

La decisión es **implementar y comparar ambos caminos**, empezando con el rig genérico existente y preparando FASHN en nube sin depender de la Mac. No hay que reabrir la elección entre local y nube ni solicitar de nuevo permiso para preparar código y pruebas ya autorizados.

La tarea nocturna, sus verificaciones y límites están en `TRYON_OVERNIGHT_HANDOFF.md`. Las ampliaciones operativas de ese encargo —pruebas, validación de entradas, control de duplicados y estados de UI— son instrucciones de continuación, no funcionalidades que el chat original ya hubiera completado.

Los dos Markdown sustituyen la necesidad de leer el chat. **El código sí debe estar disponible:** comprobar el commit `12ebc97` o trasladarlo mediante el bundle explicado en el encargo. Sin ese código, los documentos no contienen por sí solos la implementación del laboratorio. Para resolver el bloqueo de traslado reportado después por el servidor, Armando autorizó publicar el trabajo en la rama `feature/tryon-mac-evaluation` de `ArmandoAl/AI-Fit`; el encargo incluye las instrucciones para obtenerla desde GitHub.

Para trazabilidad únicamente: sesión original Claude Code `1646a15d-9f91-4faf-a289-8c3c272f4e97`, iniciada desde Documents el 24 de noviembre de 2026 por la noche; entrega final del 25 de noviembre. No hace falta copiar el JSONL al servidor.
