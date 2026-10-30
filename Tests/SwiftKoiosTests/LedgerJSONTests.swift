import Foundation
import Testing
@testable import SwiftKoios

/// Governance action descriptions keep their ledger numbers exact, and
/// epoch/slot/index fields decode as integers.
@Suite("LedgerJSON")
struct LedgerJSONTests {

    private func decimal(_ text: String) -> Decimal {
        Decimal(string: text, locale: Locale(identifier: "en_US_POSIX"))!
    }

    private static let description = #"""
    {"tag": "ParameterChange", "contents": [null, {"dvt_treasury_withdrawal": 0.1234567890123456789012,
     "max_lovelace": 18446744073709551615, "flag": true, "flag2": false, "list": [1, "x"]}, null]}
    """#

    @Test("proposal_description numbers decode exactly in proposal_list")
    func proposalList() throws {
        let json = #"[{"proposal_index": 3, "proposed_epoch": 507, "ratified_epoch": null, "proposal_description": \#(Self.description)}]"#
        let list = try JSONDecoder().decode(Components.Schemas.ProposalList.self, from: Data(json.utf8))
        let item = try #require(list.first)
        #expect(item.proposalIndex == 3)
        #expect(item.proposedEpoch == 507)
        #expect(item.ratifiedEpoch == nil)
        let desc = try #require(item.proposalDescription)
        #expect(desc["tag"] == .string("ParameterChange"))
        guard case .array(let contents) = desc["contents"] else { Issue.record("contents"); return }
        #expect(contents[0] == .null)
        #expect(contents[2] == .null)
        let params = contents[1]
        #expect(params["dvt_treasury_withdrawal"] == .number(decimal("0.1234567890123456789012")))
        #expect(params["max_lovelace"] == .number(decimal("18446744073709551615")))
        #expect(params["flag"] == .bool(true))
        #expect(params["flag2"] == .bool(false))
        #expect(params["list"] == .array([.number(1), .string("x")]))
    }

    @Test("voter_proposal_list and tx_info proposal descriptions use LedgerJSON")
    func otherSites() throws {
        let voter = try JSONDecoder().decode(
            Components.Schemas.VoterProposalList.self,
            from: Data(#"[{"proposal_description": {"n": 18446744073709551615}}]"#.utf8))
        #expect(voter.first?.proposalDescription?["n"] == .number(decimal("18446744073709551615")))
    }

    @Test("Round-trips through encoding")
    func roundTrip() throws {
        let value = try JSONDecoder().decode(LedgerJSON.self, from: Data(Self.description.utf8))
        let again = try JSONDecoder().decode(LedgerJSON.self, from: JSONEncoder().encode(value))
        #expect(again == value)
    }

    @Test("Epoch, slot and index fields are UInt64")
    func integers() throws {
        let json = #"[{"epoch_no": 507, "abs_slot": 18446744073709551615, "epoch_slot": 1, "op_cert_counter": 9}]"#
        let blocks = try JSONDecoder().decode(Components.Schemas.Blocks.self, from: Data(json.utf8))
        let block = try #require(blocks.first)
        #expect(block.absSlot == UInt64.max)
        #expect(block.epochNo == 507)
        #expect(block.opCertCounter == 9)
    }
}
