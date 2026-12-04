import Foundation

struct DefaultDoesNotMigrate: Decodable {
    var name: String
    var nickname: String = ""
}

struct Profile: Codable, Equatable {
    let name: String
    let nickname: String
    private enum CodingKeys: String, CodingKey { case version, name, displayName, nickname }

    init(from decoder: any Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        let version = try c.decodeIfPresent(Int.self, forKey: .version) ?? 1
        guard (1...2).contains(version) else {
            throw DecodingError.dataCorruptedError(forKey: .version, in: c,
                                                   debugDescription: "Unsupported profile version")
        }
        name = try c.decode(String.self, forKey: version == 1 ? .name : .displayName)
        nickname = c.contains(.nickname) ? try c.decode(String.self, forKey: .nickname) : ""
        guard !name.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty else {
            throw DecodingError.dataCorruptedError(forKey: .displayName, in: c,
                                                   debugDescription: "Empty profile name")
        }
    }

    func encode(to encoder: any Encoder) throws {
        var c = encoder.container(keyedBy: CodingKeys.self)
        try c.encode(2, forKey: .version)
        try c.encode(name, forKey: .displayName)
        try c.encode(nickname, forKey: .nickname)
    }
}

func json(_ text: String) -> Data { Data(text.utf8) }
let oldData = json(#"{"name":"yep"}"#)
do {
    _ = try JSONDecoder().decode(DefaultDoesNotMigrate.self, from: oldData)
    preconditionFailure("missing field was accepted")
} catch DecodingError.keyNotFound(let key, _) {
    print("synthesized missing=\(key.stringValue)")
}
let migrated = try JSONDecoder().decode(Profile.self, from: oldData)
precondition(migrated.name == "yep" && migrated.nickname == "")
let encoder = JSONEncoder()
encoder.outputFormatting = [.sortedKeys]
let current = try encoder.encode(migrated)
print("migrated=\(String(decoding: current, as: UTF8.self))")
let roundtripped = try JSONDecoder().decode(Profile.self, from: current)
precondition(roundtripped == migrated)

for (name, text) in [
    ("null", #"{"name":"yep","nickname":null}"#),
    ("wrong type", #"{"name":"yep","nickname":3}"#),
    ("future version", #"{"version":3,"displayName":"yep"}"#),
    ("empty name", #"{"name":" "}"#)
] {
    do {
        _ = try JSONDecoder().decode(Profile.self, from: json(text))
        preconditionFailure("accepted \(name)")
    } catch { print("rejected=\(name)") }
}

final class ArchivedPerson: NSObject, NSSecureCoding {
    static var supportsSecureCoding: Bool { true }
    let name: String
    init(name: String) { self.name = name; super.init() }
    required init?(coder: NSCoder) {
        guard let name = coder.decodeObject(of: NSString.self, forKey: "name") else { return nil }
        self.name = name as String
        super.init()
    }
    func encode(with coder: NSCoder) { coder.encode(name as NSString, forKey: "name") }
}

let person = ArchivedPerson(name: "yep")
let archive = try NSKeyedArchiver.archivedData(withRootObject: [person, person],
                                             requiringSecureCoding: true)
enum ArchiveError: Error { case rootType }
guard let restored = try NSKeyedUnarchiver.unarchivedObject(
    ofClasses: [NSArray.self, ArchivedPerson.self, NSString.self], from: archive
) as? [ArchivedPerson] else { throw ArchiveError.rootType }
precondition(restored.count == 2 && restored[0] === restored[1])
print("archive shared identity=\(restored[0] === restored[1])")

let folder = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
try FileManager.default.createDirectory(at: folder, withIntermediateDirectories: true)
defer { try? FileManager.default.removeItem(at: folder) }
let file = folder.appendingPathComponent("profile.json")
try current.write(to: file, options: .atomic)
let loaded = try JSONDecoder().decode(Profile.self, from: Data(contentsOf: file))
precondition(loaded == migrated)
print("atomic file roundtrip=ok")
