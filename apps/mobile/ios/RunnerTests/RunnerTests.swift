import Flutter
import RealityKit
import UIKit
import XCTest
@testable import Runner

class RunnerTests: XCTestCase {
  func testSharedSkeletonGarmentTintsPreserveAtlasAndOtherMaterials() throws {
    guard #available(iOS 18.0, *) else { throw XCTSkip("Named imported materials require iOS 18") }
    let key = FlutterDartProject.lookupKey(forAsset: "assets/tryon/avatar_rigged.usdz")
    let path = try XCTUnwrap(Bundle.main.path(forResource: key, ofType: nil))
    let avatar = try Entity.load(contentsOf: URL(fileURLWithPath: path))
    func material(_ name: String, in node: Entity) -> PhysicallyBasedMaterial? {
      for candidate in node.components[ModelComponent.self]?.materials ?? [] {
        if candidate.name == name { return candidate as? PhysicallyBasedMaterial }
      }
      for child in node.children { if let found = material(name, in: child) { return found } }
      return nil
    }
    func assertColor(_ actual: UIColor?, _ expected: UIColor, file: StaticString = #filePath, line: UInt = #line) throws {
      let actual = try XCTUnwrap(actual, file: file, line: line)
      var red: CGFloat = 0, green: CGFloat = 0, blue: CGFloat = 0, alpha: CGFloat = 0
      var er: CGFloat = 0, eg: CGFloat = 0, eb: CGFloat = 0, ea: CGFloat = 0
      XCTAssertTrue(actual.getRed(&red, green: &green, blue: &blue, alpha: &alpha), file: file, line: line)
      XCTAssertTrue(expected.getRed(&er, green: &eg, blue: &eb, alpha: &ea), file: file, line: line)
      XCTAssertEqual(red, er, accuracy: 0.001, file: file, line: line)
      XCTAssertEqual(green, eg, accuracy: 0.001, file: file, line: line)
      XCTAssertEqual(blue, eb, accuracy: 0.001, file: file, line: line)
      XCTAssertEqual(alpha, ea, accuracy: 0.001, file: file, line: line)
    }
    let body = try XCTUnwrap(material("body", in: avatar)).baseColor.tint
    let bottom = try XCTUnwrap(material("bottom", in: avatar)).baseColor.tint
    XCTAssertFalse(RigPlatformView.tint(avatar, garmentName: "missing", materialName: "missing", color: .red))
    XCTAssertTrue(RigPlatformView.tint(avatar, garmentName: "garment_top", materialName: "top", color: .cyan))
    let upper = try XCTUnwrap(material("top", in: avatar))
    try assertColor(upper.baseColor.tint, .cyan)
    XCTAssertNotNil(upper.baseColor.texture)
    XCTAssertEqual(material("body", in: avatar)?.baseColor.tint, body)
    XCTAssertEqual(material("bottom", in: avatar)?.baseColor.tint, bottom)
    XCTAssertTrue(RigPlatformView.tint(avatar, garmentName: "garment_bottom", materialName: "bottom", color: .gray))
    try assertColor(material("bottom", in: avatar)?.baseColor.tint, .gray)
    try assertColor(material("top", in: avatar)?.baseColor.tint, .cyan)
  }
}
