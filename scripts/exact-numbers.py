#!/usr/bin/env python3
"""Point the Koios spec's ledger numbers at exact Swift types.

The upstream Koios spec types protocol parameters, pool margins and similar
ledger values as plain `number`, which swift-openapi-generator turns into
`Double`, and leaves `cli_protocol_params` untyped (`OpenAPIObjectContainer`,
which also stores numbers as `Double`). This script adds a few named schemas
(`LedgerDecimal`, `LedgerUInt64`, `LedgerInt64`, `CostModels`, `ParamProposal`)
that `openapi-generator-config.yaml` overrides to `Foundation.Decimal`,
`Swift.UInt64` and `Swift.Int64`, and points the ledger fields at them. Deep
`$ref`s into a changed field (which the generator cannot resolve) are rewritten
to the field's new definition so they get the exact type too.

It edits the YAML as text (Python 3 standard library only), keeps every
field's description and example, and is idempotent: run it after every spec refresh.

Usage: scripts/exact-numbers.py [path/to/openapi.yaml]
"""

import re
import sys
from pathlib import Path

DEFAULT_SPEC = Path(__file__).resolve().parent.parent / "Sources/SwiftKoios/openapi.yaml"


def ref(name):
    return f'$ref: "#/components/schemas/{name}"'


DEC = [ref("LedgerDecimal")]
U64 = [ref("LedgerUInt64")]

# Named schemas inserted at the top of `components.schemas`.
NAMED_SCHEMAS = {
    "LedgerDecimal": """\
description: A ledger rational sent as a JSON number, decoded exactly from its text (Foundation.Decimal via typeOverrides).
type: number""",
    "LedgerUInt64": """\
description: A non-negative ledger integer up to 2^64-1 (Swift.UInt64 via typeOverrides).
type: integer
minimum: 0""",
    "LedgerInt64": """\
description: A signed ledger integer (Swift.Int64 via typeOverrides).
type: integer""",
    "CostModels": """\
description: Plutus cost models keyed by language (PlutusV1, PlutusV2, PlutusV3, ...), each the ordered list of cost parameters (which can be negative).
type: object
additionalProperties:
  type: array
  items:
    $ref: "#/components/schemas/LedgerInt64\"""",
    "ParamProposal": """\
description: Protocol parameters proposed by a governance action (only the changed ones are present). Unlisted keys land in additionalProperties.
type: object
properties:
  min_fee_a: {u}
  min_fee_b: {u}
  max_block_size: {u}
  max_tx_size: {u}
  max_bh_size: {u}
  key_deposit: {u}
  pool_deposit: {u}
  max_epoch: {u}
  optimal_pool_count: {u}
  influence: {d}
  monetary_expand_rate: {d}
  treasury_growth_rate: {d}
  decentralisation: {d}
  protocol_major: {u}
  protocol_minor: {u}
  min_utxo_value: {u}
  min_pool_cost: {u}
  coins_per_utxo_size: {u}
  price_mem: {d}
  price_step: {d}
  max_tx_ex_mem: {u}
  max_tx_ex_steps: {u}
  max_block_ex_mem: {u}
  max_block_ex_steps: {u}
  max_val_size: {u}
  collateral_percent: {u}
  max_collateral_inputs: {u}
  pvt_motion_no_confidence: {d}
  pvt_committee_normal: {d}
  pvt_committee_no_confidence: {d}
  pvt_hard_fork_initiation: {d}
  pvtpp_security_group: {d}
  dvt_motion_no_confidence: {d}
  dvt_committee_normal: {d}
  dvt_committee_no_confidence: {d}
  dvt_update_to_constitution: {d}
  dvt_hard_fork_initiation: {d}
  dvt_p_p_network_group: {d}
  dvt_p_p_economic_group: {d}
  dvt_p_p_technical_group: {d}
  dvt_p_p_gov_group: {d}
  dvt_treasury_withdrawal: {d}
  committee_min_size: {u}
  committee_max_term_length: {u}
  gov_action_lifetime: {u}
  gov_action_deposit: {u}
  drep_deposit: {u}
  drep_activity: {u}
  min_fee_ref_script_cost_per_byte: {d}
additionalProperties: true""",
}

EX_UNITS = """\
type: object
properties:
  memory: {u}
  steps: {u}"""

# The body of `cli_protocol_params` (its description is kept).
CLI_PROTOCOL_PARAMS = f"""\
type: object
properties:
  collateralPercentage: {{u}}
  committeeMaxTermLength: {{u}}
  committeeMinSize: {{u}}
  costModels:
    {ref("CostModels")}
  dRepActivity: {{u}}
  dRepDeposit: {{u}}
  dRepVotingThresholds:
    type: object
    properties:
      committeeNoConfidence: {{d}}
      committeeNormal: {{d}}
      hardForkInitiation: {{d}}
      motionNoConfidence: {{d}}
      ppEconomicGroup: {{d}}
      ppGovGroup: {{d}}
      ppNetworkGroup: {{d}}
      ppTechnicalGroup: {{d}}
      treasuryWithdrawal: {{d}}
      updateToConstitution: {{d}}
  decentralization: {{d}}
  executionUnitPrices:
    type: object
    properties:
      priceMemory: {{d}}
      priceSteps: {{d}}
  govActionDeposit: {{u}}
  govActionLifetime: {{u}}
  maxBlockBodySize: {{u}}
  maxBlockExecutionUnits:
{{ex}}
  maxBlockHeaderSize: {{u}}
  maxCollateralInputs: {{u}}
  maxTxExecutionUnits:
{{ex}}
  maxTxSize: {{u}}
  maxValueSize: {{u}}
  minFeeRefScriptCostPerByte: {{d}}
  minPoolCost: {{u}}
  minUTxOValue: {{u}}
  monetaryExpansion: {{d}}
  poolPledgeInfluence: {{d}}
  poolRetireMaxEpoch: {{u}}
  poolVotingThresholds:
    type: object
    properties:
      committeeNoConfidence: {{d}}
      committeeNormal: {{d}}
      hardForkInitiation: {{d}}
      motionNoConfidence: {{d}}
      ppSecurityGroup: {{d}}
  protocolVersion:
    type: object
    properties:
      major: {{u}}
      minor: {{u}}
  stakeAddressDeposit: {{u}}
  stakePoolDeposit: {{u}}
  stakePoolTargetNum: {{u}}
  treasuryCut: {{d}}
  txFeeFixed: {{u}}
  txFeePerByte: {{u}}
  utxoCostPerByte: {{u}}
  utxoCostPerWord: {{u}}
additionalProperties: true"""

EPOCH_PARAMS_DEC = [
    "influence", "monetary_expand_rate", "treasury_growth_rate", "decentralisation",
    "price_mem", "price_step",
    "pvt_motion_no_confidence", "pvt_committee_normal", "pvt_committee_no_confidence",
    "pvt_hard_fork_initiation", "pvtpp_security_group",
    "dvt_motion_no_confidence", "dvt_committee_normal", "dvt_committee_no_confidence",
    "dvt_update_to_constitution", "dvt_hard_fork_initiation", "dvt_p_p_network_group",
    "dvt_p_p_economic_group", "dvt_p_p_technical_group", "dvt_p_p_gov_group",
    "dvt_treasury_withdrawal", "min_fee_ref_script_cost_per_byte",
]
EPOCH_PARAMS_U64 = [
    "min_fee_a", "min_fee_b", "max_block_size", "max_tx_size", "max_bh_size", "max_epoch",
    "optimal_pool_count", "protocol_major", "protocol_minor", "max_tx_ex_mem",
    "max_tx_ex_steps", "max_block_ex_mem", "max_block_ex_steps", "max_val_size",
    "collateral_percent", "max_collateral_inputs", "committee_min_size",
    "committee_max_term_length", "gov_action_lifetime", "drep_activity",
]
# Koios has sent execution budgets both as numbers and as strings. A `null`
# member in the anyOf makes the generator drop the whole property, so null is
# left to the property's optionality instead.
UNIT_BUDGET = [
    "anyOf:",
    "  - type: string",
    "  - " + ref("LedgerUInt64"),
]

# (schema path below components/schemas, new body lines)
FIELDS = (
    [(f"epoch_params/items/properties/{p}", DEC) for p in EPOCH_PARAMS_DEC]
    + [(f"epoch_params/items/properties/{p}", U64) for p in EPOCH_PARAMS_U64]
    + [
        ("epoch_params/items/properties/cost_models", [ref("CostModels")]),
        ("epoch_block_protocols/items/properties/proto_major", U64),
        ("epoch_block_protocols/items/properties/proto_minor", U64),
        ("pool_info/items/properties/margin", DEC),
        ("pool_info/items/properties/sigma", DEC),
        ("pool_history_info/items/properties/margin", DEC),
        ("committee_info/properties/quorum_numerator", U64),
        ("committee_info/properties/quorum_denominator", U64),
        ("proposal_list/items/properties/param_proposal", [ref("ParamProposal")]),
        ("script_redeemers/items/properties/redeemers/items/properties/unit_mem", UNIT_BUDGET),
        ("script_redeemers/items/properties/redeemers/items/properties/unit_steps", UNIT_BUDGET),
    ]
)


def expand(template):
    """Turn a template into body lines, expanding {u}/{d}/{ex} placeholders."""
    out = []
    for line in template.splitlines():
        stripped = line.strip()
        indent = line[: len(line) - len(line.lstrip(" "))]
        if stripped == "{ex}":
            out += [indent + "    " + l for l in expand(EX_UNITS)]
        elif stripped.endswith(": {u}") or stripped.endswith(": {d}"):
            key = stripped[: -len(": {u}")]
            target = U64 if stripped.endswith("{u}") else DEC
            out += [f"{indent}{key}:", f"{indent}  {target[0]}"]
        else:
            out.append(line)
    return out


def indent_of(line):
    return len(line) - len(line.lstrip(" "))


def is_content(line):
    s = line.strip()
    return bool(s) and not s.startswith("#")


def block_end(lines, start):
    ind = indent_of(lines[start])
    i = start + 1
    while i < len(lines) and not (is_content(lines[i]) and indent_of(lines[i]) <= ind):
        i += 1
    while i - 1 > start and not lines[i - 1].strip():
        i -= 1
    return i


def find(lines, path):
    """Return (key line index, block end) of a mapping key given as a list path."""
    lo, hi, start = 0, len(lines), None
    for key in path:
        child = next((indent_of(l) for l in lines[lo:hi] if is_content(l)), None)
        pattern = re.compile(r"\s*" + re.escape(key) + r":\s*(#.*)?$")
        start = next(
            (j for j in range(lo, hi)
             if is_content(lines[j]) and indent_of(lines[j]) == child and pattern.match(lines[j])),
            None,
        )
        if start is None:
            raise KeyError("/".join(path))
        lo, hi = start + 1, block_end(lines, start)
    return start, hi


KEPT_KEYS = ("description:", "example:")


def kept_lines(block, ind):
    """The `description:`/`example:` entries (with continuation lines) of a block body."""
    kept, i = [], 0
    while i < len(block):
        line = block[i]
        j = i + 1
        while j < len(block) and (not block[j].strip() or indent_of(block[j]) > ind):
            j += 1
        if indent_of(line) == ind and line.strip().startswith(KEPT_KEYS):
            kept += block[i:j]
        i = j
    while kept and not kept[-1].strip():
        kept.pop()
    return kept


def set_body(lines, path, body):
    start, end = find(lines, path)
    ind = indent_of(lines[start]) + 2
    kept = kept_lines(lines[start + 1 : end], ind)
    lines[start + 1 : end] = kept + [" " * ind + b for b in body]


INLINED = "# exact-numbers: inlined from "
INLINED_END = "# exact-numbers: end"


def rewrite_deep_refs(lines, target, body):
    """Replace `$ref`s to components/schemas/<target> with the target's new body.

    A one-line body (a named `$ref`) replaces the reference in place. A longer
    body is inlined between marker comments, so a later run refreshes it.
    """
    pattern = re.compile(
        r"^(\s*)(- )?\$ref:\s*[\"']#/components/schemas/" + re.escape(target) + r"[\"']\s*$"
    )
    i = 0
    while i < len(lines):
        if lines[i].strip() == INLINED + target:
            lead = lines[i][: indent_of(lines[i])]
            end = next(j for j in range(i + 1, len(lines)) if lines[j].strip() == INLINED_END)
            lines[i + 1 : end] = [lead + b for b in body]
            i += len(body) + 2
            continue
        m = pattern.match(lines[i])
        if not m:
            i += 1
            continue
        lead, dash = m.group(1), m.group(2) or ""
        if len(body) == 1:
            lines[i] = lead + dash + body[0]
        elif dash:
            raise ValueError(f"cannot inline {target} into a list item at line {i + 1}")
        else:
            lines[i : i + 1] = [lead + INLINED + target] + [lead + b for b in body] + [lead + INLINED_END]
        i += 1


def main():
    spec = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_SPEC
    text = spec.read_text()
    lines = text.split("\n")

    # 1. Named schemas: replace if present, otherwise insert under `schemas:`.
    schemas_line, _ = find(lines, ["components", "schemas"])
    for name in reversed(list(NAMED_SCHEMAS)):
        new = [f"    {name}:"] + ["      " + l for l in expand(NAMED_SCHEMAS[name])]
        try:
            start, end = find(lines, ["components", "schemas", name])
            lines[start:end] = new
        except KeyError:
            lines[schemas_line + 1 : schemas_line + 1] = new

    # 2. Deep refs into changed fields, then the fields themselves.
    for path, body in FIELDS:
        rewrite_deep_refs(lines, path, body)
        set_body(lines, ["components", "schemas"] + path.split("/"), body)

    # 3. cli_protocol_params gets a typed body.
    set_body(lines, ["components", "schemas", "cli_protocol_params"], expand(CLI_PROTOCOL_PARAMS))

    new_text = "\n".join(lines)
    if new_text != text:
        spec.write_text(new_text)
        print(f"Updated {spec}")
    else:
        print(f"{spec} already up to date")


if __name__ == "__main__":
    main()
