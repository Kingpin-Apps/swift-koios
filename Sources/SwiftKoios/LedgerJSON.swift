import Foundation

/// Free-form JSON that carries ledger values, such as a governance action's
/// `proposal_description`.
///
/// Unlike `OpenAPIObjectContainer`, numbers are decoded from their JSON text
/// as `Decimal`, so lovelace amounts, 22-digit rationals and `UInt64.max`
/// survive without passing through `Double`.
public indirect enum LedgerJSON: Codable, Sendable, Hashable {
    case object([String: LedgerJSON])
    case array([LedgerJSON])
    case string(String)
    case number(Decimal)
    case bool(Bool)
    case null

    public init(from decoder: any Decoder) throws {
        let container = try decoder.singleValueContainer()
        if container.decodeNil() {
            self = .null
        } else if let value = try? container.decode(Bool.self) {
            self = .bool(value)
        } else if let value = try? container.decode(Decimal.self) {
            self = .number(value)
        } else if let value = try? container.decode(String.self) {
            self = .string(value)
        } else if let value = try? container.decode([LedgerJSON].self) {
            self = .array(value)
        } else if let value = try? container.decode([String: LedgerJSON].self) {
            self = .object(value)
        } else {
            throw DecodingError.dataCorruptedError(
                in: container, debugDescription: "Not a JSON value")
        }
    }

    public func encode(to encoder: any Encoder) throws {
        var container = encoder.singleValueContainer()
        switch self {
        case .object(let value): try container.encode(value)
        case .array(let value): try container.encode(value)
        case .string(let value): try container.encode(value)
        case .number(let value): try container.encode(value)
        case .bool(let value): try container.encode(value)
        case .null: try container.encodeNil()
        }
    }

    /// The member named `key` of an object, else `nil`.
    public subscript(key: String) -> LedgerJSON? {
        if case .object(let members) = self { return members[key] }
        return nil
    }
}
