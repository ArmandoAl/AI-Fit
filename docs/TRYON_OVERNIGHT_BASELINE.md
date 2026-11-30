# Ejecución nocturna: base ausente

Fecha: 2026-11-30. Entrega parcial; implementación híbrida pendiente.

## Checkout y bloqueo comprobado

- Checkout: `/home/armando/projects/AI-Fit`.
- Rama encontrada: `feature/tryon-local-lab`.
- SHA encontrado: `dc4410f398a9b540334284c1c92b5774a4c438f3`.
- Base requerida: `12ebc97cbbf6d0505493794471f81f46b6482ed9`.
- `git cat-file -e '12ebc97^{commit}'` falla: el objeto no existe localmente.
- `git ls-remote --heads origin feature/tryon-mac-evaluation` no devuelve una referencia.
- `git fetch origin 12ebc97cbbf6d0505493794471f81f46b6482ed9` falla con `upload-pack: not our ref`.
- La búsqueda de bundles y scripts en el home y ubicaciones temporales/montajes no encontró el bundle de evaluación, `rig_avatar.py` ni `modal_fashn.py`. No se abrió material fotográfico personal.
- El único bundle encontrado, `labs/tryon/output/aifit-tryon-lab.bundle`, anuncia `59dd4ac26382af5a720d6ffbe70df6718fdcbf53`, no la entrega de la Mac.
- Los documentos de contexto y encargo se recibieron en el mensaje del usuario; no se encontraron como archivos locales. Deben copiarse también desde la Mac.

Se leyeron las instrucciones de `/home/armando/AGENTS.md`, `AGENTS.md`, `docs/SERVER_DEVELOPMENT.md`, `docs/web_parity.md`, `docs/TRYON_LOCAL_FIRST_RESEARCH.md` y README/RESULTS/MAC_HANDOFF del laboratorio disponible. No se creó el worktree solicitado desde una base anterior: el encargo exige el commit de evaluación. No se reconstruyeron los scripts ausentes a partir del resumen histórico.

## Ejecución local comprobada

Inventario: Ryzen 5 5500U, Linux x86_64, Python 3.14.4, RAM total 14.45 GiB, disponible 8.97 GiB, disco libre 44.79 GiB, sin NVIDIA detectada. Blender portable 4.5.9 y el entorno aislado del laboratorio ya existen. No se instalaron herramientas ni pesos.

Desde el checkout indicado se ejecutaron:

```bash
python3 labs/tryon/preflight.py
labs/tryon/.venv/bin/python -m unittest discover -s labs/tryon -p 'test_*.py' -v
labs/tryon/.venv/bin/python labs/tryon/make_demo.py
labs/tryon/.venv/bin/python labs/tryon/compose.py labs/tryon/private/synthetic/manifest.json labs/tryon/output/overnight-baseline/layers.png --repeat 20
```

Las siete pruebas del compositor pasan. Composición ejecutada sin acierto de caché, tres capas sintéticas a 768 × 1024, veinte repeticiones: mediana 66.58 ms, máximo 71.05 ms, total 1383.70 ms. Motor `aifit-layers-v1-pillow-12.0.0`. No es una medición de preparación 3D, inferencia, red ni iPhone.

Artefactos sintéticos locales ignorados por Git:

- `labs/tryon/private/synthetic/manifest.json` y sus capas, regenerados por `make_demo.py`.
- `labs/tryon/output/overnight-baseline/layers.png`.
- `labs/tryon/output/overnight-baseline/layers.json`.

La ruta de salida separada evita sobrescribir la medición histórica en `output/layers.json`. Al repetir el comando con la misma salida puede encontrarse caché: comprobar `cache_hit` antes de comparar tiempos.

## Estado individual

| Parte | Estado de esta ejecución |
| --- | --- |
| Compositor 2D | Ejecutado: 7/7 pruebas y demo sintética |
| Rig, variantes, poses y exportación | Bloqueado por ausencia de código base; no se ejecutó Blender |
| Flutter y puente RealityKit | Sin cambios; no se ejecutaron pruebas Dart/Flutter |
| Compilación iOS | No ejecutada; requiere Mac/Xcode y recursos de la entrega |
| Teléfono real | No probado |
| Backend simulado | No implementado/probado; falta servicio base |
| Modal: sintaxis/dependencias/build/despliegue | No comprobados/no ejecutados; falta script base |
| Inferencia remota/costo | No ejecutados ni medidos |

Archivo añadido: este informe. Ningún cambio al código de aplicación ni a las notas históricas del laboratorio. Se preservó el cambio ajeno ya presente en `apps/mobile/android/gradle.properties`. No se crearon commits, se publicaron ramas ni se desplegaron servicios. No se preparó configuración de secretos: sus nombres deben determinarse leyendo la implementación recuperada, sin inventarlos.

## Paso necesario para continuar

En la Mac, desde el checkout que contiene la entrega:

```bash
cd ~/Documents/AI-Fit-tryon-lab
git status --short
git cat-file -e '12ebc97^{commit}'
git bundle create labs/tryon/output/tryon-mac-evaluation.bundle feature/tryon-mac-evaluation
git bundle verify labs/tryon/output/tryon-mac-evaluation.bundle
scp labs/tryon/output/tryon-mac-evaluation.bundle armando@hpmeserver:~/tryon-mac-evaluation.bundle
scp docs/TRYON_OVERNIGHT_HANDOFF.md docs/TRYON_CHAT_CONTEXT.md armando@hpmeserver:~/
```

Usar el alias SSH habitual si `hpmeserver` no resuelve. El bundle no incluye fotos, pesos ni salidas ignoradas. No hace falta publicar la rama ni copiar el JSONL.

Después, en el servidor, comprobar otra vez estado y worktrees antes de crear la rama:

```bash
cd ~/projects/AI-Fit
git status --short
git worktree list
git bundle verify ~/tryon-mac-evaluation.bundle
git fetch ~/tryon-mac-evaluation.bundle feature/tryon-mac-evaluation
git cat-file -e '12ebc97^{commit}'
git worktree add -b feature/tryon-hybrid-night-20261130 ../AI-Fit-tryon-night 12ebc97
```

Si rama o worktree ya existen, inspeccionarlos y continuar sin reset. Tras incorporar los Markdown y este informe al worktree correcto, retomar las fases A–D del encargo. La preparación local no necesita cuenta Modal; su activación, build remoto e inferencia siguen pendientes de cuenta y autorización concreta. No ejecutar esos pasos como solución al bloqueo de traslado. La validación Mac posterior debe cubrir compilación, poses/materiales, modo avión y pruebas en iPhone físico; no hay todavía un visor nuevo que compilar en este checkout.
