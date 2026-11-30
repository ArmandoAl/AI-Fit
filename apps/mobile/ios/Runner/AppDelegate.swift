import Flutter
import UIKit

@main
@objc class AppDelegate: FlutterAppDelegate, FlutterImplicitEngineDelegate {
  private let backgroundRemovalChannel = BackgroundRemovalChannel()

  override func application(
    _ application: UIApplication,
    didFinishLaunchingWithOptions launchOptions: [UIApplication.LaunchOptionsKey: Any]?
  ) -> Bool {
    return super.application(application, didFinishLaunchingWithOptions: launchOptions)
  }

  func didInitializeImplicitFlutterEngine(_ engineBridge: FlutterImplicitEngineBridge) {
    GeneratedPluginRegistrant.register(with: engineBridge.pluginRegistry)
    if let registrar = engineBridge.pluginRegistry.registrar(forPlugin: "RigViewFactory") {
      registrar.register(RigViewFactory(registrar: registrar), withId: "aifit/rig")
    }
    if let registrar = engineBridge.pluginRegistry.registrar(forPlugin: "BackgroundRemovalChannel") {
      backgroundRemovalChannel.register(with: registrar)
    }
  }
}
