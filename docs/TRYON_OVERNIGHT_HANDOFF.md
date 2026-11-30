# Encargo nocturno: probador local con rig + nube opcional

Preparado el 2026-11-30 a partir del chat recuperado y del checkout local en `12ebc97cbbf6d0505493794471f81f46b6482ed9`.

Antes de ejecutar, leer `TRYON_CHAT_CONTEXT.md`: contiene el contexto recuperado, acuerdos y resultados del chat. Copiar ambos Markdown al servidor; no necesita el JSONL original ni acceso al historial de la Mac.

## 1. Dónde quedó el chat

Era una conversación de **Claude Code**, iniciada desde `/Users/armandoalvarado/Documents`, no una sesión de Codex dentro de AI-Fit. Después cambió su directorio de trabajo a `Documents/AI-Fit-tryon-lab`. Por eso buscar solamente en el historial del proyecto no la encuentra.

- Sesión: `1646a15d-9f91-4faf-a289-8c3c272f4e97`.
- Archivo original en la Mac: `/Users/armandoalvarado/.claude/projects/-Users-armandoalvarado-Documents/1646a15d-9f91-4faf-a289-8c3c272f4e97.jsonl`.
- Primer mensaje reconocible: «Haz un git clone de la app AI-Fit y sigue estas instrucciones».
- Inicio: 24 de noviembre de 2026, 22:56, hora de Tijuana; las decisiones finales son del 25 de noviembre.
- Para retomarlo desde la raíz Documents, si Claude Code conserva la sesión: `claude --resume 1646a15d-9f91-4faf-a289-8c3c272f4e97`.

Evidencia de los acuerdos, con líneas del JSONL original:

1. Línea 995, `2026-11-25T08:29:06Z`: el usuario aclara que acepta nube económica y que **su Mac no debe quedar disponible 24/7**.
2. Línea 1034, `2026-11-25T08:36:27Z`: «prefiero la opcion de alojamiento por nosotros»; pide probar la ruta local con varias poses.
3. Línea 1048, `2026-11-25T22:11:59Z`: «podemos probar los dos flujos» y «Tienes permiso de hacer los ejerciciosy cambios necesario» para móvil con paper doll/rig y preparar nube, explicando cómo habilitarla.
4. Línea 1193, `2026-11-25T22:16:18Z`: entrega del rig genérico y del servicio Modal **sin desplegar**, guardados en el commit local `12ebc97`.

Las afirmaciones optimistas del chat sobre calidad, velocidad en iPhone y precios eran expectativas. No convertirlas en resultados comprobados ni en tarifas vigentes.

## 2. Decisión que vamos a implementar

Dos opciones para un mismo outfit:

- **En el teléfono:** avatar estilizado 3D con esqueleto, prendas separadas y poses. Render local con recursos ya descargados, sin difusión ni llamadas de generación. Preparar recursos en el servidor es compatible con que su visualización sea offline.
- **Ver realista en la nube:** acción explícita del usuario; FASHN alojado por nosotros en GPU bajo demanda, con resultado guardado y reutilizable. Modal es el candidato ya preparado. La Mac no participa como servidor.

Primera entrega: cuerpo genérico, superior e inferior de plantilla y las cuatro poses existentes. El mismo rig mueve cuerpo y prendas. No sustituir las poses por cuatro fotografías estáticas ni presentar las plantillas como simulación física de tela.

La personalización de su rostro, proporciones y prendas reales viene después de recibir las capturas adecuadas y su altura. Las fotos casuales evaluadas no bastaron. No generar una identidad o medidas inventadas para cubrir ese faltante.

La selección de outfits, DeepSeek, Supabase y el recorte Apple Vision se conservan. El nuevo flujo no usa Gemini/Seedream para generar imágenes ni los activa como respaldo automático; no borrar sus adaptadores ni alterar otras acciones de análisis de imagen durante este trabajo.

## 3. Qué existe y qué falta

| Parte | Estado documentado / código revisado | Trabajo pendiente |
| --- | --- | --- |
| `labs/tryon/compose.py` | Composición 2D con máscaras, alineación y caché; siete pruebas registradas | Reproducir como base. Es Python de laboratorio, no un renderer instalado en iPhone |
| `labs/tryon/rig_avatar.py` | Cuerpo genérico, 19 huesos, superior/inferior separados, cuatro poses, GLB/USDZ | Regenerar, comprobar deformación, preparar selección de pose y cambio de prendas/texturas en la app |
| `labs/tryon/RESULTS.md` | Rig registrado con 9,348 triángulos, USDZ de 430,145 bytes validado en Mac | No demuestra reproducción, memoria o fps en iPhone |
| `labs/tryon/cloud/modal_fashn.py` | Imagen de contenedor, revisiones fijadas, L4, máximo un contenedor, apagado tras 120 s, proxy auth | Validar entradas y dependencias, pruebas, integración del backend y medición real; no consta despliegue |
| FASHN en M4 | Inferencias documentadas de varios minutos; conversión de un paso a Core ML | No es un pipeline iPhone completo. No continuar esa conversión esta noche |
| Cliente actual | `VirtualTryOnService` envía al `ai-router`; clave con timestamp por generación explícita | Añadir la selección local/nube y evitar generación remota implícita o duplicada |
| Fotos/recursos personales | Fuera de Git, históricamente en SSD externo | No asumir que el servidor tiene copias ni subirlas para probar |

Referencias a leer: `AGENTS.md`, `docs/SERVER_DEVELOPMENT.md`, `docs/web_parity.md`, `docs/TRYON_LOCAL_FIRST_RESEARCH.md`, `labs/tryon/README.md`, `labs/tryon/RESULTS.md`, `labs/tryon/MAC_HANDOFF.md`.

## 4. Antes de iniciar en el servidor: llevar el estado correcto

Servidor previsto: `~/projects/AI-Fit` en `hpmeserver`. Verificar ruta, RAM, disco y herramientas; el equipo documentado era un Ryzen 5 5500U con 14.45 GiB de RAM, sin CUDA. No intentar inferencia pesada en él.

**No partir únicamente de `feature/tryon-local-lab`: los cambios de la Mac son posteriores.** El servidor confirmó que sólo tiene `dc4410f`; en GitHub esa rama también termina en ese commit. Armando autorizó después usar el repositorio para trasladar el trabajo.

### Traslado principal: GitHub

La rama de entrega es **`feature/tryon-mac-evaluation`** del repositorio `ArmandoAl/AI-Fit`. Contiene los tres commits de evaluación de la Mac, incluido `12ebc97`, y los dos Markdown. No requiere copiar el chat ni usar el bundle.

Desde el servidor:

```bash
cd ~/projects/AI-Fit
git status --short
git fetch origin feature/tryon-mac-evaluation
git cat-file -e '12ebc97^{commit}'
git show origin/feature/tryon-mac-evaluation:docs/TRYON_CHAT_CONTEXT.md
git show origin/feature/tryon-mac-evaluation:docs/TRYON_OVERNIGHT_HANDOFF.md
```

Conservar el informe y cualquier cambio previo. Si ya existe una rama/worktree de la noche, inspeccionar su estado y commits antes de actualizarla; no sobrescribirla. Para empezar en una carpeta nueva, con rama y ruta todavía libres:

```bash
git worktree add -b feature/tryon-hybrid-night-continue ../AI-Fit-tryon-night-continue origin/feature/tryon-mac-evaluation
cd ../AI-Fit-tryon-night-continue
```

Continuar con las fases del apartado 5. El informe de la primera noche documenta una base sin los cambios de la Mac; conservarlo como antecedente y registrar las nuevas comprobaciones después de obtenerlos.

### Alternativa sin GitHub: bundle

Si no tiene el commit, transferir un bundle desde la Mac. Estos comandos son instrucciones; no se han ejecutado en este encargo:

```bash
# Mac, desde Documents/AI-Fit-tryon-lab:
git status --short
git bundle create labs/tryon/output/tryon-mac-evaluation.bundle feature/tryon-mac-evaluation
git bundle verify labs/tryon/output/tryon-mac-evaluation.bundle
scp labs/tryon/output/tryon-mac-evaluation.bundle armando@hpmeserver:~/tryon-mac-evaluation.bundle
scp docs/TRYON_OVERNIGHT_HANDOFF.md docs/TRYON_CHAT_CONTEXT.md armando@hpmeserver:~/
```

Usar el host SSH habitual si `hpmeserver` no es un alias válido. El bundle contiene commits de Git, no fotos, pesos ni salidas ignoradas. Los dos Markdown se copian aparte porque son nuevos y no están incluidos en esos commits.

```bash
# Servidor, en el checkout existente:
cd ~/projects/AI-Fit
git status --short
git bundle verify ~/tryon-mac-evaluation.bundle
git fetch ~/tryon-mac-evaluation.bundle feature/tryon-mac-evaluation
git cat-file -e '12ebc97^{commit}'
git worktree add -b feature/tryon-hybrid-night-20261130 ../AI-Fit-tryon-night 12ebc97
cd ../AI-Fit-tryon-night
```

Si la rama o el worktree ya existen, inspeccionarlos y continuar el trabajo correspondiente. No eliminar cambios ajenos ni hacer reset. Leer las instrucciones aplicables al checkout del servidor antes de editar. Usar las herramientas del grafo para descubrir código e indexar si hace falta.

## 5. Trabajo autorizado para la noche

Ejecutar las fases en este orden. Si falta cuenta Modal, fotos, Xcode o teléfono, continuar lo que pueda verificarse localmente y dejar indicado el bloqueo concreto. No detener toda la entrega por esas dependencias.

### A. Reproducir y completar el rig genérico

1. Ejecutar `preflight.py` y las pruebas del compositor. Reutilizar el entorno del laboratorio o crearlo aislado según el README.
2. Reutilizar Blender portable Linux; limitarlo a dos hilos y baja prioridad. No instalar herramientas Apple ni usar `ssd_env.sh`, cuyas rutas son propias de la Mac.
3. Regenerar el rig con `rig_avatar.py`. Conservar nombres de cuerpo, prendas y huesos, pesos y atlas frente/espalda. Las poses actuales son A, mano en cadera, caminar y saludar.
4. Validar mallas separadas, grupos de pesos, esqueleto, animación y materiales tras exportar. Si el Blender Linux no permite exportar USDZ con las mismas opciones, conservar GLB y `.blend`, corregir sólo la incompatibilidad necesaria y registrar la validación USDZ pendiente en Mac.
5. Preparar dos variantes sintéticas de superior y dos de inferior, reutilizando plantillas. Deben poder cambiarse independientemente; no generar un archivo por combinación completa. Mostrar estampado de prueba para comprobar orientación.
6. Inspeccionar los renders de las cuatro poses: axilas, hombros, cadera, cintura y rodillas. Corregir penetraciones evidentes del ejemplo sin introducir simulación de tela ni un sistema nuevo de modelado.
7. Mantener el presupuesto exploratorio de 30,000 triángulos y 20 MiB por conjunto. Registrar medidas reales y tiempo de preparación; no equivalen a un benchmark iPhone.

### B. Preparar la integración iOS en la app existente

1. Leer y seguir todas las entradas actuales de generación: `OutfitService`, `VirtualTryOnService`, `OutfitGenerationBloc`, `ChatBloc`, sus pantallas y la inyección/rutas existentes. Revisar también Smart Wardrobe antes de dar por cubiertos todos los accesos.
2. Añadir una sola pantalla de prueba accesible desde el flujo existente, con opciones claras **En el teléfono** y **Ver realista en la nube**. Empezar con el avatar genérico y las variantes sintéticas; etiquetar la demostración como tal.
3. Integrar RealityKit mediante la infraestructura nativa iOS/Flutter del proyecto. `BackgroundRemovalChannel.swift` y `AppDelegate.swift` sirven de patrón de registro; un visor embebido necesita su mecanismo de plataforma apropiado, no sólo un MethodChannel.
4. Permitir seleccionar las cuatro poses y cambiar superior/inferior. Comprobar cómo se importan y controlan animaciones/materiales en RealityKit; la animación secuencial exportada no demuestra que exista ya un selector de pose. Reutilizar el rig antes de cambiar su formato.
5. Definir una ruta reproducible para empaquetar o instalar los recursos sintéticos en el bundle iOS. Incluir configuración de assets/Xcode necesaria. Ninguna referencia debe depender de `/Volumes/AppleSSD` ni de un archivo que sólo exista en la Mac.
6. El modo local debe cargar y funcionar sin red con recursos disponibles, sin consultar perfiles Supabase ni invocar `ai-router`. Los recursos ausentes se explican con un estado recuperable. Una prenda real sin plantilla preparada debe figurar como no compatible; no reemplazarla silenciosamente por otra.
7. Al abrir o seleccionar un outfit no debe arrancar generación remota. La opción nube requiere una pulsación explícita y muestra progreso, resultado reutilizado o error. Si el backend aún no está habilitado, mostrar que no está disponible y mantener utilizable el modo local.
8. Conservar flutter_bloc/GetIt/GoRouter. `packages/core` sigue en Dart puro, con sus dependencias permitidas. No compartir widgets con Jaspr ni portar el probador a web esta noche.

En Linux se puede preparar Swift y probar Dart; **no se puede declarar compilado o funcionando el visor iOS** sin Xcode y dispositivo. Entregar esa parte como pendiente de validación en Mac.

### C. Preparar nube segura y verificable sin gastos

1. Reutilizar `labs/tryon/cloud/modal_fashn.py`; revisar las versiones fijadas y su instalación en Linux. Separar comprobación sintáctica, pruebas locales, build remoto e inferencia real en el informe.
2. Validar esquema/tipos, base64 estricto, tamaño del cuerpo antes de decodificar, límite de bytes, dimensiones/píxeles antes de cargar imágenes y categorías admitidas. Rechazar archivos corruptos y parámetros fuera de rango con errores controlados. Los límites actuales posteriores a recibir el cuerpo no cubren por sí solos toda esta frontera.
3. Conectar mediante backend autenticado de Supabase. El usuario autenticado determina propietario, outfit y acceso a las prendas/fotos; no confiar en un `userId` ni una URL arbitraria del cliente. Credenciales de Modal únicamente como secretos del servidor.
4. El endpoint actual recibe **una persona y una prenda** (`tops`, `bottoms`, `one-pieces`), no un outfit completo. Primera integración verificable: una prenda compatible. Para múltiples prendas, informar el límite y dejar documentado el siguiente paso; no pasar un flatlay de varias piezas como si el modelo las soportara. Accesorios, calzado y escenas nuevas no están cubiertos.
5. Antes de cualquier llamada pagada: reutilización por huella de usuario, fotos/prendas y sus versiones, parámetros/modelo y versión del pipeline; excluir URLs firmadas de la huella. Guardar rutas de Storage y firmarlas al leer con autorización.
6. Reservar el trabajo de forma atómica antes de llamar al proveedor y limitar presupuesto/cuota en servidor. Dos peticiones simultáneas del mismo trabajo no deben provocar dos inferencias. Un contenedor máximo **limita concurrencia, no garantiza un tope monetario**. Mantener separado «abrir resultado» de «crear variante».
7. Verificar límites temporales del gateway antes de esperar una GPU en una petición síncrona. Si no caben arranque e inferencia, devolver un identificador de trabajo y consultar su estado; usar el mecanismo existente más pequeño que sirva. No reintentar una inferencia de resultado incierto como si nunca hubiera ocurrido.
8. Probar contra un sustituto local del proveedor y Supabase local/simulado: éxito, error, timeout, falta de configuración, acceso ajeno, duplicados concurrentes y reutilización. No activar el proyecto real para tests.
9. No registrar fotos/base64, secretos ni URLs privadas completas. Preparar configuración de ejemplo sin valores sensibles y sin habilitar nube por defecto.

No ejecutar `modal run`, `modal deploy`, despliegues Supabase ni pruebas pagadas durante esta noche sin cuenta habilitada y autorización concreta para esa ejecución. El acuerdo previo preparaba el servicio; su activación y medición quedaron pendientes del usuario. Sí completar código, tests y comandos necesarios para que ese sea el último paso.

### D. Comprobaciones y entrega

Base de laboratorio, desde la raíz:

```bash
python3 labs/tryon/preflight.py
labs/tryon/.venv/bin/python -m unittest discover -s labs/tryon -p 'test_*.py' -v
labs/tryon/.venv/bin/python labs/tryon/make_demo.py
labs/tryon/.venv/bin/python labs/tryon/compose.py labs/tryon/private/synthetic/manifest.json labs/tryon/output/layers.png --repeat 20
```

Añadir pruebas pequeñas para la nueva lógica de selección local/nube, estados y validaciones del backend. Usar los comandos del proyecto para Dart/Flutter y comprobar portabilidad del core si se modifica. Para el proveedor nuevo, ejecutar sus tests TypeScript/Python con el runtime real elegido. Comparar con la base antes de atribuir fallos a este cambio; los fallos antiguos documentados no se asumen todavía presentes sin reproducirlos.

Entregar en `docs/TRYON_OVERNIGHT_RESULTS.md`:

- Rama y SHA; archivos modificados y motivo.
- Qué puede ejecutarse ya y comandos exactos para reproducirlo.
- Capturas/renders sintéticos y ubicación de recursos generados, sin fotos personales en Git.
- Pruebas ejecutadas, resultado y fallos pendientes; separar análisis estático de ejecución.
- Estado individual: rig/exportación, integración Flutter, compilación iOS, teléfono real, backend simulado, Modal desplegado, inferencia/costo medidos.
- Próximo paso concreto para la Mac y para habilitar Modal; variables secretas por nombre, nunca sus valores.

Actualizar README/RESULTS sólo con hechos nuevos comprobados. Crear commits pequeños si ése es el flujo del servidor; no fusionar ramas base, publicar producción ni hacer push forzado.

## 6. Qué necesitará hacer Armando después

1. Obtener en el servidor `origin/feature/tryon-mac-evaluation`, que reúne el código base y ambos Markdown; usar el bundle sólo como alternativa.
2. Crear o habilitar su cuenta Modal e iniciar sesión **en el equipo que vaya a desplegar**, con su entorno virtual. No compartir tokens en el chat ni incorporarlos al cliente móvil.
3. Revisar en Modal la tarifa, facturación y controles de gasto realmente disponibles. Definir un presupuesto de prueba antes del primer build/inferencia; no asumir créditos gratis o un tope duro basándose en el chat antiguo.
4. Con la integración revisada y la prueba autorizada, medir con imágenes públicas de ejemplo: build, arranque, dos inferencias frío/caliente, tiempo facturable y costo total. Los comandos `modal run labs/tryon/cloud/modal_fashn.py` y `modal deploy labs/tryon/cloud/modal_fashn.py` son los puntos de partida, no pasos ejecutados. En Linux especificar `--person`, `--garment` y `--out`: el entrypoint actual trae rutas predeterminadas del SSD de la Mac.
5. Configurar URL y credenciales de proxy de Modal en secretos del backend; verificar autenticación con credenciales inválidas y válidas. Sólo después habilitar el botón nube contra ese despliegue.
6. Para usar fotos personales en nube, confirmar previamente ese uso con ella. Mientras tanto, emplear material público/sintético autorizado.
7. Para personalizar el avatar, tomar las fotos y altura de `labs/tryon/output/guia_fotos_avatar.pdf` (se genera con la guía del laboratorio). Preparar fotos de frente/espalda de prendas y capturas puestas con cámara/pose constantes.
8. En la Mac: compilar y probar el visor, poses, cambios de prendas, modo avión, memoria y fluidez en el iPhone 17 físico. Si se usa simulador, ejecutar `xcrun simctl list devices` y usar sólo el **iPhone 16e existente**; nunca crear/clonar otro. El simulador no acredita rendimiento real.

## 7. Condiciones para darlo por terminado

- Rig genérico reproducible con prendas independientes y cuatro poses revisadas.
- Pantalla y puente iOS preparados, sin rutas absolutas de la Mac; selección local/nube y estados cubiertos por pruebas.
- Modo local sin llamadas remotas; ninguna generación pagada automática.
- Backend nube probado con sustituto local, credenciales sólo en servidor, autorización y control de duplicados antes de inferencia.
- Alcance de una prenda del primer flujo FASHN visible; no prometer outfits completos, simulación de tela ni personalización ya terminada.
- Informe que distinga lo implementado de lo validado en dispositivo o nube. Si falta Xcode/Modal/fotos, consignar la dependencia y el comando siguiente sin inventar resultados.

**Límites conocidos:** no se reentrena ni destila FASHN, no se añade difusión al iPhone, no se reconstruye a la usuaria sin fotos adecuadas, no se mantiene la Mac encendida como servicio. La auditoría histórica encontró restricciones no comerciales en el parser de FASHN; revisar las licencias de toda la cadena antes de distribuir o comercializar. Ni la calidad final, ni el costo real de Modal, ni el rendimiento del iPhone están demostrados por este encargo.
