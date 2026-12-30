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
    /// A number too long to keep exactly, as the nearest `Double`: an integer of 39
    /// digits or more, up to rounding. It is infinite beyond the range of `Double`.
    /// Read the CBOR form of the value when you need every digit. It cannot be
    /// encoded, so a changed number is never written out as if it were the original.
    case inexactNumber(Double)
    case bool(Bool)
    case null

    /// The deepest nesting of arrays and objects that decodes. Deeper JSON throws,
    /// because reading it could exhaust the thread's stack.
    public static let maximumDepth = 128

    public init(from decoder: any Decoder) throws {
        guard decoder.codingPath.count <= Self.maximumDepth else {
            throw DecodingError.dataCorrupted(.init(
                codingPath: [],
                debugDescription: "JSON is nested more than \(Self.maximumDepth) levels deep."
            ))
        }
        let container = try decoder.singleValueContainer()
        if container.decodeNil() {
            self = .null
        } else if let value = try? container.decode(Bool.self) {
            self = .bool(value)
        } else if let value = try? container.decode(String.self) {
            self = .string(value)
        } else if let value = try? container.decode(Decimal.self), Self.holdsEveryDigit(value) {
            self = .number(value)
        } else if (try? decoder.unkeyedContainer()) != nil {
            self = .array(try container.decode([LedgerJSON].self))
        } else if (try? decoder.container(keyedBy: AnyKey.self)) != nil {
            self = .object(try container.decode([String: LedgerJSON].self))
        } else {
            // Only a number is left, and Decimal cannot hold it.
            self = .inexactNumber((try? container.decode(Double.self)) ?? .infinity)
        }
    }

    /// Whether a decoded integer is the one in the JSON text.
    ///
    /// Decimal has a 128-bit whole part and a power of ten. It drops the last digits
    /// of a longer integer and raises the power instead.
    private static func holdsEveryDigit(_ value: Decimal) -> Bool {
        guard !value.isNaN else { return false }
        return value.exponent <= 0 || value.magnitude < Decimal(sign: .plus, exponent: 38, significand: 1)
    }

    private struct AnyKey: CodingKey {
        let stringValue: String
        let intValue: Int? = nil
        init?(stringValue: String) { self.stringValue = stringValue }
        init?(intValue: Int) { return nil }
    }

    public func encode(to encoder: any Encoder) throws {
        var container = encoder.singleValueContainer()
        switch self {
        case .object(let value): try container.encode(value)
        case .array(let value): try container.encode(value)
        case .string(let value): try container.encode(value)
        case .number(let value): try container.encode(value)
        case .inexactNumber(let value):
            throw EncodingError.invalidValue(value, .init(
                codingPath: encoder.codingPath,
                debugDescription: "The number has lost digits, so it cannot be written back."
            ))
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
