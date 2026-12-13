import Darwin
import Foundation

var beforeRemoval: ((String) -> Void)?

final class ObservedFileManager {
  static let shared = ObservedFileManager()
  func contentsOfDirectory(atPath path: String) throws -> [String] {
    try FileManager.default.contentsOfDirectory(atPath: path)
  }
  func fileExists(atPath path: String, isDirectory: UnsafeMutablePointer<ObjCBool>?) -> Bool {
    FileManager.default.fileExists(atPath: path, isDirectory: isDirectory)
  }
  func removeItem(at url: URL) throws {
    beforeRemoval?(url.path)
    try FileManager.default.removeItem(at: url)
  }
}

@discardableResult
func rmdir(_ path: String) -> Int32 {
  beforeRemoval?(path)
  return Darwin.rmdir(path)
}

// FUNCTION

let fm = FileManager.default
let root = fm.temporaryDirectory.appendingPathComponent(UUID().uuidString)
try fm.createDirectory(at: root, withIntermediateDirectories: true)
defer { try? fm.removeItem(at: root) }
var failures = 0
var count = 0

for depth in 0..<3 {
  for kind in 0..<4 {
    for spelling in ["cache", "cache with spaces"] {
      let base = root.appendingPathComponent("case-\(count)")
      var target = base.appendingPathComponent(spelling)
      for i in 0..<depth { target.appendPathComponent("nested-\(i)") }
      try fm.createDirectory(at: target, withIntermediateDirectories: true)
      let data = Data("model bytes \(count)".utf8)
      let filename = kind == 0 ? "model.gguf" : kind == 1 ? ".partial" : kind == 2 ? "blobs/hash" : "snapshot.gguf"
      let published = target.appendingPathComponent(filename)
      var injected = false
      beforeRemoval = { path in
        guard path == target.path, !injected else { return }
        injected = true
        if kind == 2 {
          try! fm.createDirectory(at: published.deletingLastPathComponent(), withIntermediateDirectories: true)
        }
        if kind == 3 {
          let blob = root.appendingPathComponent("blob-\(count)")
          try! data.write(to: blob)
          try! fm.createSymbolicLink(at: published, withDestinationURL: blob)
        } else {
          try! data.write(to: published)
        }
      }
      CacheUnderTest.cleanEmptyDirs(at: base)
      beforeRemoval = nil
      let retained = (try? Data(contentsOf: published)) == data
      if !injected || !retained { failures += 1 }
      print("race depth=\(depth) kind=\(kind) spaces=\(spelling.contains(" ")) injected=\(injected) retained=\(retained)")
      count += 1
    }
  }
}

for nonempty in [false, true] {
  for nested in [false, true] {
    let base = root.appendingPathComponent("control-\(count)")
    let target = nested ? base.appendingPathComponent("nested") : base
    try fm.createDirectory(at: target, withIntermediateDirectories: true)
    let file = target.appendingPathComponent("model.gguf")
    if nonempty { try Data("kept".utf8).write(to: file) }
    CacheUnderTest.cleanEmptyDirs(at: base)
    let exists = fm.fileExists(atPath: base.path)
    let passed = exists == nonempty && (!nonempty || (try? Data(contentsOf: file)) == Data("kept".utf8))
    if !passed { failures += 1 }
    print("control nonempty=\(nonempty) nested=\(nested) passed=\(passed)")
    count += 1
  }
}
print("cases=\(count) failures=\(failures)")
exit(failures == 0 ? 0 : 17)
