import Combine
import Flutter
import RealityKit
import UIKit

final class RigViewFactory: NSObject, FlutterPlatformViewFactory {
  private let registrar: FlutterPluginRegistrar
  init(registrar: FlutterPluginRegistrar) { self.registrar = registrar }
  func createArgsCodec() -> FlutterMessageCodec & NSObjectProtocol { FlutterStandardMessageCodec.sharedInstance() }
  func create(withFrame frame: CGRect, viewIdentifier viewId: Int64, arguments args: Any?) -> FlutterPlatformView {
    RigPlatformView(frame: frame, viewId: viewId, registrar: registrar, arguments: args)
  }
}

final class RigPlatformView: NSObject, FlutterPlatformView {
  private let arView: ARView
  private let channel: FlutterMethodChannel
  private var loading: AnyCancellable?
  private var avatar: Entity?
  private var playback: AnimationPlaybackController?
  private var status = "loading"
  private var pose = 0
  private var top = 0
  private var bottom = 0

  init(frame: CGRect, viewId: Int64, registrar: FlutterPluginRegistrar, arguments: Any?) {
    arView = ARView(frame: frame, cameraMode: .nonAR, automaticallyConfigureSession: false)
    channel = FlutterMethodChannel(name: "aifit/rig/\(viewId)", binaryMessenger: registrar.messenger())
    super.init()
    arView.environment.background = .color(UIColor.systemBackground)
    arView.isAccessibilityElement = true
    arView.accessibilityLabel = "Avatar genérico con prendas de demostración"
    update(arguments)
    channel.setMethodCallHandler { [weak self] call, result in
      guard let self = self else { result(nil); return }
      switch call.method {
      case "status": result(self.status)
      case "update": self.update(call.arguments); result(nil)
      default: result(FlutterMethodNotImplemented)
      }
    }
    let key = registrar.lookupKey(forAsset: "assets/tryon/avatar_rigged.usdz")
    guard let path = Bundle.main.path(forResource: key, ofType: nil) else { setStatus("error"); return }
    loading = Entity.loadAsync(contentsOf: URL(fileURLWithPath: path))
      .receive(on: RunLoop.main)
      .sink(receiveCompletion: { [weak self] completion in
        if case .failure = completion { self?.setStatus("error") }
      }, receiveValue: { [weak self] entity in self?.install(entity) })
  }

  func view() -> UIView { arView }

  private func setStatus(_ value: String) {
    status = value
    channel.invokeMethod("status", arguments: value)
  }

  private func animationEntity(_ entity: Entity) -> Entity? {
    if !entity.availableAnimations.isEmpty { return entity }
    for child in entity.children { if let found = animationEntity(child) { return found } }
    return nil
  }

  private func install(_ entity: Entity) {
    guard let animated = animationEntity(entity), let animation = animated.availableAnimations.first,
          entity.findEntity(named: "garment_top") != nil,
          entity.findEntity(named: "garment_bottom") != nil else { setStatus("error"); return }
    avatar = entity
    let bounds = entity.visualBounds(relativeTo: nil)
    entity.position -= bounds.center
    let anchor = AnchorEntity(world: .zero)
    anchor.addChild(entity)
    arView.scene.addAnchor(anchor)
    let camera = PerspectiveCamera()
    camera.camera.fieldOfViewInDegrees = 38
    camera.look(at: .zero, from: [0, 0, 3.5], relativeTo: nil)
    anchor.addChild(camera)
    let light = DirectionalLight()
    light.light.intensity = 2500
    light.look(at: .zero, from: [1, 2, 3], relativeTo: nil)
    anchor.addChild(light)
    playback = animated.playAnimation(animation, transitionDuration: 0, startsPaused: true)
    setStatus(applySelection() ? "ready" : "error")
  }

  private func update(_ arguments: Any?) {
    guard let values = arguments as? [String: Any] else { return }
    pose = min(3, max(0, (values["pose"] as? NSNumber)?.intValue ?? pose))
    top = min(1, max(0, (values["top"] as? NSNumber)?.intValue ?? top))
    bottom = min(1, max(0, (values["bottom"] as? NSNumber)?.intValue ?? bottom))
    if !applySelection() { setStatus("error") }
  }

  private func applySelection() -> Bool {
    playback?.time = TimeInterval(pose)
    guard let avatar = avatar else { return true }
    let topColor = top == 0 ? UIColor(red: 0.55, green: 0.10, blue: 0.23, alpha: 1) : UIColor(red: 0.15, green: 0.45, blue: 0.80, alpha: 1)
    let bottomColor = bottom == 0 ? UIColor(red: 0.15, green: 0.25, blue: 0.45, alpha: 1) : UIColor(white: 0.55, alpha: 1)
    let upperSupported = Self.tint(avatar, garmentName: "garment_top", materialName: "top", color: topColor)
    let lowerSupported = Self.tint(avatar, garmentName: "garment_bottom", materialName: "bottom", color: bottomColor)
    return upperSupported && lowerSupported
  }

  static func tint(_ root: Entity, garmentName: String, materialName: String, color: UIColor) -> Bool {
    var changed = false
    var supported = true
    func visit(_ entity: Entity, insideGarment: Bool) {
      let inside = insideGarment || entity.name == garmentName
      if var model = entity.components[ModelComponent.self] {
        model.materials = model.materials.map { material in
          var matches = inside
          // RealityKit merges meshes sharing a skeleton; their materials keep their USD names.
          if #available(iOS 18.0, *) { matches = matches || material.name == materialName }
          guard matches else { return material }
          changed = true
          if var pbr = material as? PhysicallyBasedMaterial {
            pbr.baseColor = .init(tint: color, texture: pbr.baseColor.texture)
            return pbr
          }
          if var simple = material as? SimpleMaterial {
            simple.color = .init(tint: color, texture: simple.color.texture)
            return simple
          }
          supported = false
          return material
        }
        entity.components.set(model)
      }
      for child in entity.children { visit(child, insideGarment: inside) }
    }
    visit(root, insideGarment: false)
    return changed && supported
  }

  deinit {
    loading?.cancel()
    playback?.stop()
    channel.setMethodCallHandler(nil)
  }
}
