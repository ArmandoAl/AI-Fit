# Abrir la demo del probador en la Mac

La implementación está en `ArmandoAl/AI-Fit`, rama `feature/tryon-hybrid-night-continue`. No está fusionada a main/develop.

La demo independiente abre la pantalla real del probador sin login, env.json, perfil ni inicialización remota. Usa un avatar genérico y texturas sintéticas. No es la versión artística de la usuaria: todavía no se crearon rostro, cabello, proporciones personales ni un estilo de muñeca definitivo.

## Inicio

1. Obtener la rama conservando cambios locales; no usar reset ni sobrescribir archivos.
2. Usar Flutter **3.47.1** (`fvm install 3.47.1`, si falta). Flutter 3.50/Dart 3.14 no resuelve el `build_web_compilers` fijado en este workspace.
3. Tener el asset sintético en `apps/mobile/assets/tryon/avatar_rigged.usdz`. No está en Git: se regenera con `scripts/prepare_tryon_assets.sh` usando el Blender existente del SSD, o se copia el ya generado del servidor, desde la raíz del repo:

```bash
mkdir -p apps/mobile/assets/tryon
scp armando@hpmeserver:/home/armando/projects/AI-Fit-tryon-night-continue/apps/mobile/assets/tryon/avatar_rigged.usdz apps/mobile/assets/tryon/avatar_rigged.usdz
```

4. Ejecutar `xcrun simctl list devices` y usar el **iPhone 16e existente**. Bootearlo si está apagado; nunca crear/clonar otro.
5. Desde `apps/mobile`:

```bash
fvm flutter run -d 9FC92F5A-9703-452C-8558-87DD78270FE5 -t lib/main_tryon_demo.dart
```

Este UDID corresponde al simulador actual de esta Mac; si cambia, usar el que muestre el listado. Para la app completa, el entrypoint continúa siendo `lib/main.dart` y necesita la configuración/sesión de la app; no se añaden credenciales para esta demo.

## Qué revisar

- Cuatro poses: de pie, mano en cadera, caminar y saludar.
- Superior vino/azul e inferior índigo/gris, independientes y con el atlas de prueba intacto.
- El panel nube explica el alcance y queda sin acción de generación al abrir la demo sin outfit/cuenta.
- El diseño visual es una base funcional. Las fotos de referencia, resultados generativos y renders del laboratorio no constituyen un avatar artístico personalizado terminado.

## Comprobación en esta Mac

Se compiló y abrió con Flutter 3.47.1, Xcode 27.2 y el iPhone 16e existente (iOS 27.0). La prueba real detectó que RealityKit agrupa las mallas de un mismo esqueleto en un ModelComponent: se corrigió el tinte buscando materiales por su nombre importado, manteniendo cuerpo y prendas independientes. No se acepta como éxito una pieza vacía que no contiene materiales.

Los nombres de materiales importados requieren iOS 18+ para ese caso de malla agrupada. En sistemas anteriores el código sólo puede recolorear componentes separados; si no los encuentra muestra error en vez de un cambio que no se ve. El iPhone objetivo deberá comprobarse físicamente.

Comprobaciones posteriores: 8/8 pruebas Flutter del probador/demo y 1 prueba XCTest real sobre el USDZ importado pasan. XCTest comprueba que superior e inferior cambian por separado, conservan atlas y no alteran el material del cuerpo. RunnerTests ahora usa iOS 17 como mínimo, coherente con el Podfile, para poder importar Runner.

Capturas locales, fuera de Git: `labs/tryon/output/preview/local-hip-blue.png` y `cloud-unavailable.png`. No hubo despliegue ni inferencia pagada.

## Prompt corto para otra sesión de la Mac

> En AI-Fit, obtén origin/feature/tryon-hybrid-night-continue sin pisar cambios. Lee docs/TRYON_MAC_PREVIEW.md, usa Flutter 3.47.1 y prepara el USDZ sintético con el Blender del SSD o cópialo del servidor. Usa sólo el iPhone 16e existente; ejecuta lib/main_tryon_demo.dart, comprueba poses y colores y guarda capturas. No actives Modal ni envíes fotos personales. Distingue esta demo genérica del avatar artístico pendiente.

## Lo que sigue

Elegir y construir el estilo visual del avatar, personalizarlo con capturas adecuadas, preparar plantillas/texturas de prendas reales y mejorar presentación/controles. Después medir en el iPhone físico. La nube necesita cuenta Modal, revisión de componentes, presupuesto y activación del backend, con prueba autorizada de ejemplos públicos antes de fotos personales.
