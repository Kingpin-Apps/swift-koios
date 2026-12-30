import Foundation
import HTTPTypes
import OpenAPIRuntime
import Testing
@testable import SwiftKoios

/// Ledger numbers (protocol-parameter rationals, integer parameters, pool
/// margins, execution budgets, cost models) must decode from Koios JSON
/// without passing through `Double`.
@Suite("Exact ledger numbers")
struct ExactLedgerNumbersTests {

    // MARK: - Helpers

    /// Decodes a raw JSON text the way a consumer of the schema types would.
    private func decode<T: Decodable>(_ type: T.Type, _ json: String) throws -> T {
        try JSONDecoder().decode(T.self, from: Data(json.utf8))
    }

    /// A Koios client whose transport answers every operation with `json`,
    /// so decoding runs through OpenAPIRuntime exactly as it does live.
    private func client(answering json: String) -> Client {
        Client(
            serverURL: URL(string: "https://api.koios.rest/api/v1")!,
            transport: RawJSONTransport(json: json)
        )
    }

    private func decimal(_ text: String) -> Decimal {
        Decimal(string: text, locale: Locale(identifier: "en_US_POSIX"))!
    }

    // MARK: - Ratios

    struct RatioCase: Sendable, CustomTestStringConvertible {
        let json: String
        let expected: String
        var testDescription: String { json }
    }

    static let ratioCases: [RatioCase] = [
        RatioCase(json: "0.0577", expected: "0.0577"),
        RatioCase(json: "0.0000721", expected: "0.0000721"),
        RatioCase(json: "7.21e-05", expected: "0.0000721"),
        RatioCase(json: "7.21e-5", expected: "0.0000721"),
        RatioCase(json: "3.0e-3", expected: "0.003"),
        RatioCase(json: "0.3", expected: "0.3"),
        RatioCase(json: "0.1", expected: "0.1"),
        RatioCase(json: "0", expected: "0"),
        RatioCase(json: "1", expected: "1"),
        RatioCase(json: "0.0034839235", expected: "0.0034839235"),
        RatioCase(json: "0.1234567890123456789012", expected: "0.1234567890123456789012"),
    ]

    @Test("Epoch params ratios decode exactly", arguments: ExactLedgerNumbersTests.ratioCases)
    func epochParamsRatio(_ ratio: RatioCase) throws {
        let params = try decode(
            Components.Schemas.EpochParams.self,
            #"[{"price_step": \#(ratio.json), "dvt_treasury_withdrawal": \#(ratio.json)}]"#
        )
        #expect(params[0].priceStep == decimal(ratio.expected))
        #expect(params[0].dvtTreasuryWithdrawal == decimal(ratio.expected))
    }

    @Test("A sub-Double ratio keeps its exact significand and exponent")
    func exactSignificand() throws {
        let params = try decode(Components.Schemas.EpochParams.self, #"[{"price_step": 0.0000721}]"#)
        let priceStep = try #require(params[0].priceStep)
        #expect(priceStep.significand == 721)
        #expect(priceStep.exponent == -7)
        // A Double cannot hold it: the old decoding was off.
        #expect(Decimal(0.0000721) != priceStep)
    }

    // MARK: - Epoch params

    static let epochParamsJSON = #"""
    [{"epoch_no":664,"era":"Conway","min_fee_a":44,"min_fee_b":155381,"max_block_size":90112,
      "max_tx_size":16384,"max_bh_size":1100,"key_deposit":"2000000","pool_deposit":"500000000",
      "max_epoch":18,"optimal_pool_count":500,"influence":0.3,"monetary_expand_rate":0.003,
      "treasury_growth_rate":0.2,"decentralisation":0,"extra_entropy":null,"protocol_major":11,
      "protocol_minor":0,"min_utxo_value":"0","min_pool_cost":"170000000",
      "nonce":"c9b17d5afebaa19cb3e745195b293b8d66af292d2342eefba6db6eae8abc5fd8",
      "block_hash":"8e922070e4b22923e355a6e5a9537421f4c3701b03ebf9fd4088ee5cff97b3b8",
      "cost_models":{"PlutusV1":[100788,420,1],"PlutusV3":[100788,420,-900,617887431]},
      "price_mem":0.0577,"price_step":7.21e-05,"max_tx_ex_mem":16500000,
      "max_tx_ex_steps":10000000000,"max_block_ex_mem":72000000,"max_block_ex_steps":20000000000,
      "max_val_size":5000,"collateral_percent":150,"max_collateral_inputs":3,
      "coins_per_utxo_size":"4310","pvt_motion_no_confidence":0.51,"pvt_committee_normal":0.51,
      "pvt_committee_no_confidence":0.51,"pvt_hard_fork_initiation":0.51,
      "dvt_motion_no_confidence":0.67,"dvt_committee_normal":0.67,"dvt_committee_no_confidence":0.6,
      "dvt_update_to_constitution":0.75,"dvt_hard_fork_initiation":0.6,"dvt_p_p_network_group":0.67,
      "dvt_p_p_economic_group":0.67,"dvt_p_p_technical_group":0.67,"dvt_p_p_gov_group":0.75,
      "dvt_treasury_withdrawal":0.67,"committee_min_size":5,"committee_max_term_length":146,
      "gov_action_lifetime":6,"gov_action_deposit":"100000000000","drep_deposit":"500000000",
      "drep_activity":20,"pvtpp_security_group":0.51,"min_fee_ref_script_cost_per_byte":15}]
    """#

    @Test("Epoch params decode exactly through the client")
    func epochParams() async throws {
        let response = try await client(answering: Self.epochParamsJSON).epochParams()
        let params = try #require(try response.ok.body.json.first)

        #expect(params.minFeeA == 44)
        #expect(params.minFeeB == 155381)
        #expect(params.maxBlockSize == 90112)
        #expect(params.maxTxSize == 16384)
        #expect(params.maxBhSize == 1100)
        #expect(params.maxEpoch == 18)
        #expect(params.optimalPoolCount == 500)
        #expect(params.protocolMajor == 11)
        #expect(params.protocolMinor == 0)
        #expect(params.maxTxExMem == 16500000)
        #expect(params.maxTxExSteps == 10000000000)
        #expect(params.maxBlockExMem == 72000000)
        #expect(params.maxBlockExSteps == 20000000000)
        #expect(params.maxValSize == 5000)
        #expect(params.collateralPercent == 150)
        #expect(params.maxCollateralInputs == 3)
        #expect(params.committeeMinSize == 5)
        #expect(params.committeeMaxTermLength == 146)
        #expect(params.govActionLifetime == 6)
        #expect(params.drepActivity == 20)

        #expect(params.influence == decimal("0.3"))
        #expect(params.monetaryExpandRate == decimal("0.003"))
        #expect(params.treasuryGrowthRate == decimal("0.2"))
        #expect(params.decentralisation == 0)
        #expect(params.priceMem == decimal("0.0577"))
        #expect(params.priceStep == decimal("0.0000721"))
        #expect(params.pvtMotionNoConfidence == decimal("0.51"))
        #expect(params.pvtppSecurityGroup == decimal("0.51"))
        #expect(params.dvtCommitteeNoConfidence == decimal("0.6"))
        #expect(params.dvtUpdateToConstitution == decimal("0.75"))
        #expect(params.dvtPPGovGroup == decimal("0.75"))
        #expect(params.minFeeRefScriptCostPerByte == 15)

        // String amounts were already exact and stay strings.
        #expect(params.keyDeposit == "2000000")
        #expect(params.govActionDeposit == "100000000000")

        let costModels = try #require(params.costModels?.additionalProperties)
        #expect(costModels["PlutusV1"] == [100788, 420, 1])
        #expect(costModels["PlutusV3"] == [100788, 420, -900, 617887431])
    }

    struct IntegerCase: Sendable, CustomTestStringConvertible {
        let json: String
        let expected: UInt64
        var testDescription: String { json }
    }

    static let integerCases: [IntegerCase] = [
        IntegerCase(json: "0", expected: 0),
        IntegerCase(json: "44", expected: 44),
        IntegerCase(json: "9007199254740993", expected: 9_007_199_254_740_993),  // 2^53 + 1
        IntegerCase(json: "18446744073709551615", expected: UInt64.max),
    ]

    @Test("Integer protocol parameters keep the full Word64 range", arguments: ExactLedgerNumbersTests.integerCases)
    func integerParameter(_ value: IntegerCase) throws {
        let params = try decode(
            Components.Schemas.EpochParams.self,
            #"[{"max_tx_ex_steps": \#(value.json), "min_fee_b": \#(value.json)}]"#
        )
        #expect(params[0].maxTxExSteps == value.expected)
        #expect(params[0].minFeeB == value.expected)
    }

    @Test("An integer parameter past UInt64 fails instead of rounding")
    func integerOverflowThrows() {
        #expect(throws: DecodingError.self) {
            try decode(Components.Schemas.EpochParams.self, #"[{"max_tx_ex_steps": 18446744073709551616}]"#)
        }
    }

    // MARK: - cli_protocol_params

    static let cliProtocolParamsJSON = #"""
    {"collateralPercentage":150,"committeeMaxTermLength":146,"committeeMinSize":5,
     "costModels":{"PlutusV1":[100788,420,1],"PlutusV2":[100788,420],"PlutusV3":[-900,617887431]},
     "dRepActivity":20,"dRepDeposit":500000000,
     "dRepVotingThresholds":{"committeeNoConfidence":0.6,"committeeNormal":0.67,"hardForkInitiation":0.6,
       "motionNoConfidence":0.67,"ppEconomicGroup":0.67,"ppGovGroup":0.75,"ppNetworkGroup":0.67,
       "ppTechnicalGroup":0.67,"treasuryWithdrawal":0.67,"updateToConstitution":0.75},
     "executionUnitPrices":{"priceMemory":5.77e-2,"priceSteps":7.21e-5},
     "govActionDeposit":100000000000,"govActionLifetime":6,"maxBlockBodySize":90112,
     "maxBlockExecutionUnits":{"memory":72000000,"steps":20000000000},"maxBlockHeaderSize":1100,
     "maxCollateralInputs":3,"maxTxExecutionUnits":{"memory":16500000,"steps":10000000000},
     "maxTxSize":16384,"maxValueSize":5000,"minFeeRefScriptCostPerByte":15,"minPoolCost":170000000,
     "monetaryExpansion":3.0e-3,"poolPledgeInfluence":0.3,"poolRetireMaxEpoch":18,
     "poolVotingThresholds":{"committeeNoConfidence":0.51,"committeeNormal":0.51,"hardForkInitiation":0.51,
       "motionNoConfidence":0.51,"ppSecurityGroup":0.51},
     "protocolVersion":{"major":11,"minor":0},"stakeAddressDeposit":2000000,"stakePoolDeposit":500000000,
     "stakePoolTargetNum":500,"treasuryCut":0.2,"txFeeFixed":155381,"txFeePerByte":44,"utxoCostPerByte":4310,
     "extraPraosEntropy":null,"someFutureKey":"kept"}
    """#

    @Test("cli_protocol_params is typed and exact")
    func cliProtocolParams() async throws {
        let response = try await client(answering: Self.cliProtocolParamsJSON).cliProtocolParams()
        let params = try response.ok.body.json

        #expect(params.txFeePerByte == 44)
        #expect(params.txFeeFixed == 155381)
        #expect(params.utxoCostPerByte == 4310)
        #expect(params.govActionDeposit == 100000000000)
        #expect(params.maxBlockExecutionUnits?.steps == 20000000000)
        #expect(params.protocolVersion?.major == 11)
        #expect(params.monetaryExpansion == decimal("0.003"))
        #expect(params.treasuryCut == decimal("0.2"))
        #expect(params.poolPledgeInfluence == decimal("0.3"))
        #expect(params.minFeeRefScriptCostPerByte == 15)
        #expect(params.executionUnitPrices?.priceMemory == decimal("0.0577"))
        #expect(params.executionUnitPrices?.priceSteps == decimal("0.0000721"))
        #expect(params.dRepVotingThresholds?.ppGovGroup == decimal("0.75"))
        #expect(params.dRepVotingThresholds?.committeeNoConfidence == decimal("0.6"))
        #expect(params.poolVotingThresholds?.ppSecurityGroup == decimal("0.51"))
        #expect(params.costModels?.additionalProperties["PlutusV3"] == [-900, 617887431])

        // Keys the schema does not name are kept, not dropped.
        #expect(params.additionalProperties.value["someFutureKey"] as? String == "kept")
        #expect(params.additionalProperties.value.keys.contains("extraPraosEntropy"))
    }

    @Test("cli_protocol_params re-encodes its rationals exactly")
    func cliProtocolParamsRoundTrip() throws {
        let params = try decode(Components.Schemas.CliProtocolParams.self, Self.cliProtocolParamsJSON)
        let reencoded = try JSONEncoder().encode(params)
        let again = try JSONDecoder().decode(Components.Schemas.CliProtocolParams.self, from: reencoded)
        #expect(again == params)
        #expect(again.executionUnitPrices?.priceSteps == decimal("0.0000721"))
        #expect(String(decoding: reencoded, as: UTF8.self).contains("0.0000721"))
    }

    // MARK: - Pools

    @Test("Pool info margin and sigma decode exactly")
    func poolInfo() async throws {
        let json = #"""
        [{"pool_id_bech32":"pool155efqn9xpcf73pphkk88cmlkdwx4ulkg606tne970qswczg3asc",
          "margin":0.009,"fixed_cost":"170000000","pledge":"100000000000","sigma":0.0034839235,
          "active_stake":"64328627680963","live_saturation":94.52}]
        """#
        let response = try await client(answering: json).poolInfo(body: .json(.init(_poolBech32Ids: [])))
        let pool = try #require(try response.ok.body.json.first)
        #expect(pool.margin == decimal("0.009"))
        #expect(pool.sigma == decimal("0.0034839235"))
        #expect(pool.pledge == "100000000000")
    }

    @Test("Pool list, pool updates and pool history margins decode exactly")
    func poolMargins() throws {
        let list = try decode(Components.Schemas.PoolList.self, #"[{"margin":0.049}]"#)
        #expect(list[0].margin == decimal("0.049"))
        let updates = try decode(Components.Schemas.PoolUpdates.self, #"[{"margin":0.0577}]"#)
        #expect(updates[0].margin == decimal("0.0577"))
        let history = try decode(Components.Schemas.PoolHistoryInfo.self, #"[{"margin":0.125}]"#)
        #expect(history[0].margin == decimal("0.125"))
        let missing = try decode(Components.Schemas.PoolInfo.self, #"[{"margin":null}]"#)
        #expect(missing[0].margin == nil)
    }

    // MARK: - Governance

    @Test("Committee quorum and proposed parameters decode exactly")
    func governance() throws {
        let committee = try decode(
            Components.Schemas.CommitteeInfo.self,
            #"{"quorum_numerator":2,"quorum_denominator":3}"#
        )
        #expect(committee.quorumNumerator == 2)
        #expect(committee.quorumDenominator == 3)

        let proposals = try decode(
            Components.Schemas.ProposalList.self,
            #"""
            [{"proposal_type":"ParameterChange",
              "param_proposal":{"min_pool_cost":75000000,"max_tx_ex_steps":10000000000,"price_step":0.0000721,
                                "dvt_treasury_withdrawal":0.67,"cost_model_id":42}},
             {"proposal_type":"InfoAction","param_proposal":null}]
            """#
        )
        let proposed = try #require(proposals[0].paramProposal)
        #expect(proposed.minPoolCost == 75000000)
        #expect(proposed.maxTxExSteps == 10000000000)
        #expect(proposed.priceStep == decimal("0.0000721"))
        #expect(proposed.dvtTreasuryWithdrawal == decimal("0.67"))
        #expect(proposed.additionalProperties.value.keys.contains("cost_model_id"))
        #expect(proposals[1].paramProposal == nil)
    }

    @Test("Protocol versions on blocks and era summaries are integers")
    func protocolVersions() throws {
        let blocks = try decode(Components.Schemas.Blocks.self, #"[{"proto_major":10,"proto_minor":2}]"#)
        #expect(blocks[0].protoMajor == 10)
        #expect(blocks[0].protoMinor == 2)
        let eras = try decode(Components.Schemas.EraSummaries.self, #"[{"protocol_major":11,"protocol_minor":0}]"#)
        #expect(eras[0].protocolMajor == 11)
        let protocols = try decode(Components.Schemas.EpochBlockProtocols.self, #"[{"proto_major":9,"proto_minor":1}]"#)
        #expect(protocols[0].protoMajor == 9)
    }

    // MARK: - Execution budgets

    @Test("Redeemer execution budgets decode as exact integers or strings")
    func redeemerBudgets() throws {
        let redeemers = try decode(
            Components.Schemas.ScriptRedeemers.self,
            #"""
            [{"redeemers":[{"unit_mem":520448,"unit_steps":18446744073709551615,"fee":"45282"},
                           {"unit_mem":"520448","unit_steps":null}]}]
            """#
        )
        let budgets = try #require(redeemers[0].redeemers)
        #expect(budgets[0].unitMem?.value2 == 520448)
        #expect(budgets[0].unitSteps?.value2 == UInt64.max)
        #expect(budgets[1].unitMem?.value1 == "520448")
        #expect(budgets[1].unitSteps == nil)
    }

    @Test("Transaction redeemer budgets decode as exact integers")
    func txInfoBudgets() throws {
        let txs = try decode(
            Components.Schemas.TxInfo.self,
            #"""
            [{"plutus_contracts":[{"input":{"redeemer":{"unit":{"steps":211535239,"mem":520448}}}}]}]
            """#
        )
        let unit = try #require(txs[0].plutusContracts?.first?.input?.redeemer?.unit)
        #expect(unit.steps?.value2 == 211535239)
        #expect(unit.mem?.value2 == 520448)
    }

    // MARK: - Output quantities

    @Test("Output lovelace and token quantities stay exact strings up to 2^64-1")
    func outputQuantities() throws {
        let utxos = try decode(
            Components.Schemas.UtxoInfos.self,
            #"""
            [{"tx_hash":"f144a8264acf4bdfe2e1241170969c930d64ab6b0996a4a45237b623f1dd670e","tx_index":0,
              "value":"18446744073709551615",
              "asset_list":[{"policy_id":"313534a537bc476c86ff7c57ec511bd7a24a9d3654ca1ab3e5e8b41e",
                             "asset_name":"4e7574636f696e","decimals":0,"quantity":"18446744073709551615",
                             "fingerprint":"asset1q7e4w3nu6la8ux6r7fsn3jl0k53xsyh5l6q4r6"}]}]
            """#
        )
        #expect(utxos[0].value == "18446744073709551615")
        #expect(UInt64(utxos[0].value!) == UInt64.max)
        let quantity = try #require(utxos[0].assetList?.first?.quantity)
        #expect(UInt64(quantity) == UInt64.max)
    }

    // MARK: - Datums, metadata and scripts

    @Test("Datums and metadata keep integers outside Int64", arguments: ["18446744073709551615", "-9223372036854775809"])
    func ledgerObjects(number: String) async throws {
        let expected = LedgerJSON.number(decimal(number))
        let infos = try await client(answering: #"[{"value": {"int": \#(number)}}]"#)
            .datumInfo(body: .json(.init(_datumHashes: ["00"]))).ok.body.json
        #expect(infos.first?.value?["int"] == expected)

        let row = #"[{"metadata": {"674": {"n": \#(number)}}, "outputs": [{"inline_datum": {"value": {"int": \#(number)}}}]}]"#
        let transactions = try decode(Components.Schemas.TxInfo.self, row)
        #expect(transactions.first?.metadata?["674"]?["n"] == expected)
        #expect(transactions.first?.outputs?.first?.inlineDatum?.value?["int"] == expected)

        let metadata = try decode(Components.Schemas.TxMetadata.self, #"[{"metadata": {"674": \#(number)}}, {"metadata": null}]"#)
        #expect(metadata.first?.metadata?["674"] == expected)
        #expect(metadata.last?.metadata == nil)
    }
}

/// Answers every request with the same raw JSON body.
private struct RawJSONTransport: ClientTransport {
    let json: String

    func send(
        _ request: HTTPRequest, body: HTTPBody?, baseURL: URL, operationID: String
    ) async throws -> (HTTPResponse, HTTPBody?) {
        (HTTPResponse(status: .ok, headerFields: [.contentType: "application/json"]), HTTPBody(json))
    }
}
