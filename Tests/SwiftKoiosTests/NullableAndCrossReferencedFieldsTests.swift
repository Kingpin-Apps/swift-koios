import Foundation
import HTTPTypes
import OpenAPIRuntime
import Testing
@testable import SwiftKoios

/// Fields the upstream spec declares as `anyOf: [X, null]` (which the
/// generator used to drop) or as deep `$ref`s into another schema's properties
/// (which it used to leave as `OpenAPIValueContainer`) must decode to their
/// real Swift types.
@Suite("Nullable and cross-referenced fields")
struct NullableAndCrossReferencedFieldsTests {

    // MARK: - Helpers

    private func decode<T: Decodable>(_ type: T.Type, _ json: String) throws -> T {
        try JSONDecoder().decode(T.self, from: Data(json.utf8))
    }

    private func client(answering json: String) -> Client {
        Client(
            serverURL: URL(string: "https://api.koios.rest/api/v1")!,
            transport: FixedJSONTransport(json: json)
        )
    }

    /// A JSON literal for an optional string: the quoted text, or `null`.
    private static func literal(_ value: String?) -> String {
        value.map { "\"\($0)\"" } ?? "null"
    }

    static let stakeAddress = "stake1u8yxtugdv63wxafy9d00nuz6hjyyp4qnggvc9a3vxh8yl0ckml2uz"
    static let paymentAddress =
        "addr1qxkfe8s6m8qt5436lec3f0320hrmpppwqgs2gah4360krvyssntpwjcz303mx3h4avg7p29l3zd8u3jyglmewds9ezrqdc3cxp"
    static let poolID = "pool155efqn9xpcf73pphkk88cmlkdwx4ulkg606tne970qswczg3asc"

    /// An optional string value as a Koios response carries it.
    struct OptionalStringCase: Sendable, CustomTestStringConvertible {
        let value: String?
        var testDescription: String { value ?? "null" }
    }

    static let stakeAddressCases: [OptionalStringCase] = [
        OptionalStringCase(value: stakeAddress),
        OptionalStringCase(value: nil),
    ]

    static let poolIDCases: [OptionalStringCase] = [
        OptionalStringCase(value: poolID),
        OptionalStringCase(value: nil),
    ]

    // MARK: - Accounts

    @Test("account_info stake_address is a String", arguments: NullableAndCrossReferencedFieldsTests.stakeAddressCases)
    func accountInfoStakeAddress(_ stake: OptionalStringCase) async throws {
        let json = #"""
        [{"stake_address":\#(Self.literal(stake.value)),"status":"registered",
          "delegated_drep":null,"delegated_pool":"\#(Self.poolID)","total_balance":"207116800428",
          "utxo":"162764177131","rewards":"44352623297","withdrawals":"0","rewards_available":"44352623297",
          "deposit":"2000000","reserves":"0","treasury":"0","proposal_refund":"0"}]
        """#
        let response = try await client(answering: json)
            .accountInfo(body: .json(.init(_stakeAddresses: [Self.stakeAddress])))
        let account = try #require(try response.ok.body.json.first)
        let address: String? = account.stakeAddress
        #expect(address == stake.value)
        #expect(account.delegatedPool == Self.poolID)
        #expect(account.totalBalance == "207116800428")
    }

    @Test("account_rewards pool_id is a nullable String", arguments: NullableAndCrossReferencedFieldsTests.poolIDCases)
    func accountRewardsPoolID(_ pool: OptionalStringCase) throws {
        let rewards = try decode(
            Components.Schemas.AccountRewards.self,
            #"""
            [{"stake_address":"\#(Self.stakeAddress)","rewards":[
              {"earned_epoch":409,"spendable_epoch":411,"amount":"545018","type":"member",
               "pool_id":\#(Self.literal(pool.value))}]}]
            """#
        )
        let account = try #require(rewards.first)
        #expect(account.stakeAddress == Self.stakeAddress)
        let reward = try #require(account.rewards?.first)
        let poolID: String? = reward.poolId
        #expect(poolID == pool.value)
        #expect(reward.earnedEpoch == 409)
        #expect(reward.spendableEpoch == 411)
        #expect(reward.amount == "545018")
    }

    @Test("A treasury reward carries pool_id null")
    func accountRewardsTreasury() throws {
        let rewards = try decode(
            Components.Schemas.AccountRewards.self,
            #"""
            [{"stake_address":"\#(Self.stakeAddress)","rewards":[
              {"earned_epoch":500,"spendable_epoch":501,"amount":"1000000","type":"treasury","pool_id":null}]}]
            """#
        )
        let reward = try #require(rewards.first?.rewards?.first)
        #expect(reward._type == .treasury)
        #expect(reward.poolId == nil)
    }

    @Test(
        "account_reward_history pool_id_bech32 is a nullable String",
        arguments: NullableAndCrossReferencedFieldsTests.poolIDCases
    )
    func accountRewardHistoryPoolID(_ pool: OptionalStringCase) throws {
        let history = try decode(
            Components.Schemas.AccountRewardHistory.self,
            #"""
            [{"stake_address":"\#(Self.stakeAddress)","earned_epoch":409,"spendable_epoch":411,
              "amount":"545018","type":"member","pool_id_bech32":\#(Self.literal(pool.value)),
              "pool_id_hex":null}]
            """#
        )
        let entry = try #require(history.first)
        let poolID: String? = entry.poolIdBech32
        #expect(poolID == pool.value)
        #expect(entry.stakeAddress == Self.stakeAddress)
        #expect(entry.earnedEpoch == 409)
    }

    // MARK: - Addresses

    @Test("address_info stake_address is a nullable String", arguments: NullableAndCrossReferencedFieldsTests.stakeAddressCases)
    func addressInfoStakeAddress(_ stake: OptionalStringCase) async throws {
        let json = #"""
        [{"address":"\#(Self.paymentAddress)","balance":"10723473983",
          "stake_address":\#(Self.literal(stake.value)),"script_address":false,
          "utxo_set":[{"tx_hash":"f144a8264acf4bdfe2e1241170969c930d64ab6b0996a4a45237b623f1dd670e",
            "tx_index":0,"block_height":8431216,"block_time":1683292193,"value":"10723473983",
            "datum_hash":null,"inline_datum":null,"reference_script":null,"asset_list":[]}]}]
        """#
        let response = try await client(answering: json)
            .addressInfo(body: .json(.init(_addresses: [Self.paymentAddress])))
        let info = try #require(try response.ok.body.json.first)
        let stakeAddress: String? = info.stakeAddress
        let address: String? = info.address
        #expect(stakeAddress == stake.value)
        #expect(address == Self.paymentAddress)
        #expect(info.scriptAddress == false)
        let utxo = try #require(info.utxoSet?.first)
        #expect(utxo.txIndex == 0)
        #expect(utxo.value == "10723473983")
        #expect(utxo.inlineDatum == nil)
    }

    // MARK: - Transactions

    static let txHash = "0b8ba3bed976fa4913f19adc9f6dd9063138db5b4dd29cecde369456b5155e94"

    static func utxoJSON(hash: String, index: Int, value: String) -> String {
        #"""
        {"payment_addr":{"bech32":"\#(paymentAddress)","cred":"de3c1c527e8826b9cd2030f88f75fc44cd4ce519b9ded9eb794b3794"},
         "stake_addr":"\#(stakeAddress)","tx_hash":"\#(hash)","tx_index":\#(index),"value":"\#(value)",
         "datum_hash":null,"inline_datum":null,"reference_script":null,
         "asset_list":[{"policy_id":"f0ff48bbb7bbe9d59a40f1ce90e9e9d0ff5002ec48f232b49ca0fb9a","asset_name":"6164616d",
                        "fingerprint":"asset1zwp3yrs3ky2uf4w2zsvxpvas6tdsmfj8dw2gqf","decimals":0,"quantity":"1"}]}
        """#
    }

    /// One shape of the three optional input lists on a tx_info entry.
    struct TxInputsCase: Sendable, CustomTestStringConvertible {
        let name: String
        /// Number of collateral and reference inputs, or nil to send `null`.
        let collateral: Int?
        let reference: Int?
        var testDescription: String { name }
    }

    static let txInputsCases: [TxInputsCase] = [
        TxInputsCase(name: "plutus tx with collateral and reference inputs", collateral: 1, reference: 2),
        TxInputsCase(name: "plain tx with null collateral and reference inputs", collateral: nil, reference: nil),
        TxInputsCase(name: "empty collateral and reference inputs", collateral: 0, reference: 0),
    ]

    private static func inputList(_ count: Int?, prefix: String) -> String {
        guard let count else { return "null" }
        let hash = prefix + String(txHash.dropFirst(prefix.count))
        return "[" + (0..<count).map { utxoJSON(hash: hash, index: $0, value: "5000000") }.joined(separator: ",") + "]"
    }

    @Test("tx_info input lists are typed", arguments: NullableAndCrossReferencedFieldsTests.txInputsCases)
    func txInfoInputs(_ shape: TxInputsCase) async throws {
        let json = #"""
        [{"tx_hash":"\#(Self.txHash)","block_hash":"f6192a1aaa6d3d05b4703891a6b66cd757801c61ace86cbe5ab0d66e07f601ab",
          "block_height":8431216,"epoch_no":410,"epoch_slot":363617,"absolute_slot":91822817,
          "tx_timestamp":1683292193,"tx_block_index":4,"tx_size":15624,"total_output":"157832856",
          "fee":"1150000","treasury_donation":"0","deposit":"0","invalid_before":null,"invalid_after":"91830017",
          "collateral_inputs":\#(Self.inputList(shape.collateral, prefix: "c0")),
          "collateral_output":null,
          "reference_inputs":\#(Self.inputList(shape.reference, prefix: "ee")),
          "inputs":[\#(Self.utxoJSON(hash: "a1" + Self.txHash.dropFirst(2), index: 3, value: "158982856"))],
          "outputs":[\#(Self.utxoJSON(hash: Self.txHash, index: 0, value: "157832856"))],
          "withdrawals":null,"assets_minted":null,"metadata":null,"certificates":null,
          "native_scripts":null,"plutus_contracts":null,"voting_procedures":null,"proposal_procedures":null}]
        """#
        let response = try await client(answering: json).txInfo(body: .json(.init(_txHashes: [Self.txHash])))
        let tx = try #require(try response.ok.body.json.first)

        let inputs: [Components.Schemas.TxInfoPayload.InputsPayloadPayload] = try #require(tx.inputs)
        #expect(inputs.count == 1)
        let input = try #require(inputs.first)
        #expect(input.txHash == "a1" + Self.txHash.dropFirst(2))
        #expect(input.txIndex == 3)
        #expect(input.value == "158982856")
        #expect(input.paymentAddr?.bech32 == Self.paymentAddress)
        #expect(input.stakeAddr == Self.stakeAddress)
        #expect(input.assetList?.first?.quantity == "1")
        #expect(input.assetList?.first?.policyId == "f0ff48bbb7bbe9d59a40f1ce90e9e9d0ff5002ec48f232b49ca0fb9a")

        let collateral: [Components.Schemas.TxInfoPayload.CollateralInputsPayloadPayload]? = tx.collateralInputs
        let reference: [Components.Schemas.TxInfoPayload.ReferenceInputsPayloadPayload]? = tx.referenceInputs
        #expect(collateral?.count == shape.collateral)
        #expect(reference?.count == shape.reference)
        if let first = collateral?.first {
            #expect(first.txHash?.hasPrefix("c0") == true)
            #expect(first.txIndex == 0)
            #expect(first.paymentAddr?.cred == "de3c1c527e8826b9cd2030f88f75fc44cd4ce519b9ded9eb794b3794")
        }
        if let last = reference?.last {
            #expect(last.txHash?.hasPrefix("ee") == true)
            #expect(last.txIndex == UInt64((shape.reference ?? 0) - 1))
            #expect(last.value == "5000000")
        }
    }

    static let inputsPresence: [Bool] = [true, false]

    @Test("block_tx_info inputs are typed and nullable", arguments: NullableAndCrossReferencedFieldsTests.inputsPresence)
    func blockTxInfoInputs(_ present: Bool) throws {
        let inputs = present ? "[" + Self.utxoJSON(hash: Self.txHash, index: 1, value: "42") + "]" : "null"
        let txs = try decode(
            Components.Schemas.BlockTxInfo.self,
            #"[{"tx_hash":"\#(Self.txHash)","inputs":\#(inputs),"outputs":[]}]"#
        )
        let tx = try #require(txs.first)
        if present {
            let input = try #require(tx.inputs?.first)
            #expect(input.txIndex == 1)
            #expect(input.value == "42")
        } else {
            #expect(tx.inputs == nil)
        }
    }

    // MARK: - Other formerly untyped fields

    @Test("Pool owners decode as a String array")
    func poolOwners() throws {
        let pools = try decode(
            Components.Schemas.PoolList.self,
            #"[{"pool_id_bech32":"\#(Self.poolID)","owners":["\#(Self.stakeAddress)"]}]"#
        )
        let owners: [String]? = pools.first?.owners
        #expect(owners == [Self.stakeAddress])
    }

    @Test("Reward epochs decode as numbers, not containers")
    func reserveWithdrawalEpochs() throws {
        let withdrawals = try decode(
            Components.Schemas.ReserveWithdrawals.self,
            #"[{"epoch_no":210,"epoch_slot":7845,"tx_hash":"\#(Self.txHash)","block_hash":"f6192a1a","block_height":4500000,"amount":"1000000","stake_address":"\#(Self.stakeAddress)","earned_epoch":210,"spendable_epoch":212}]"#
        )
        let entry = try #require(withdrawals.first)
        let earned: UInt64? = entry.earnedEpoch
        #expect(earned == 210)
        #expect(entry.spendableEpoch == 212)
        #expect(entry.stakeAddress == Self.stakeAddress)
        #expect(entry.amount == "1000000")
    }
}

/// Answers every operation with the same JSON body.
private struct FixedJSONTransport: ClientTransport {
    let json: String

    func send(
        _ request: HTTPRequest, body: HTTPBody?, baseURL: URL, operationID: String
    ) async throws -> (HTTPResponse, HTTPBody?) {
        (HTTPResponse(status: .ok, headerFields: [.contentType: "application/json"]), HTTPBody(json))
    }
}
