import Foundation

struct LlamaServer { static var port = 0 }
struct Fixture: Decodable {
  let arguments: [String]
  let environment: [String: String]
  let workingDirectory: String
  let rewritePath: String?
  let rewriteValue: String?
}
@main struct Properties {
  static func main() async throws {
    LlamaServer.port = Int(CommandLine.arguments[1])!
    let data = try Data(contentsOf: URL(fileURLWithPath: CommandLine.arguments[2]))
    let fixtures = try JSONDecoder().decode([Fixture].self, from: data)
    var completed = 0
    for fixture in fixtures {
      #if BASELINE
      let api = LlamaServerAPI()
      #else
      let api = LlamaServerAPI(
        arguments: fixture.arguments, environment: fixture.environment,
        workingDirectory: fixture.workingDirectory)
      #endif
      if let path = fixture.rewritePath, let value = fixture.rewriteValue {
        try value.write(toFile: path, atomically: true, encoding: .utf8)
      }
      guard await api.fetchModelStatuses() != nil,
        await api.reloadModels(),
        await api.loadModel(id: "fixture/model"),
        await api.unloadModel(id: "fixture/model")
      else { throw NSError(domain: "API fixture failed", code: completed) }
      completed += 1
    }
    print("REQUEST_CASES=\(completed)")
  }
}
