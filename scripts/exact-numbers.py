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
to the field's new definition so they get the exact type too. Every other
deep `$ref` is then inlined as well, and OpenAPI 3.1 `anyOf: [X, {type: null}]`
(which the generator drops) becomes X with `"null"` in its `type`, so those
fields get their real types instead of `OpenAPIValueContainer` or nothing.
Last, free-form objects that carry ledger data (datums, metadata, scripts) are
pointed at `LedgerJSON`.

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
    "LedgerJSON": """\
description: Free-form JSON carrying ledger values (datums, redeemers, transaction metadata, native scripts, certificates, governance action descriptions), with numbers decoded exactly (LedgerJSON via typeOverrides).""",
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
        ("proposal_list/items/properties/proposal_description", [ref("LedgerJSON")]),
        ("voter_proposal_list/items/properties/proposal_description", [ref("LedgerJSON")]),
        ("tx_info/items/properties/proposal_procedures/items/properties/description", [ref("LedgerJSON")]),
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


# ---------------------------------------------------------------------------
# Deep `$ref`s and OpenAPI 3.1 nullable `anyOf`s
#
# swift-openapi-generator (via OpenAPIKit) only resolves `$ref`s of the form
# `#/components/schemas/<Name>`; a ref that goes deeper (into `items` or
# `properties`) parses as an empty schema and generates an untyped
# `OpenAPIValueContainer`. And it drops a property whose schema is
# `anyOf: [X, {type: "null"}]` altogether. Every deep ref is inlined (the
# referring site's own keys, such as `description`, win over the target's), a
# single-member `allOf` around one is collapsed, and `anyOf: [X, null]` becomes
# X with `"null"` added to its `type` (the OpenAPI 3.1 spelling of `nullable`,
# which OpenAPIKit reads without a warning). Inlining repeats until no deep ref
# is left, so targets that are themselves deep refs or nullable anyOfs resolve.
# ---------------------------------------------------------------------------

SCHEMA_REF = re.compile(r"""^\$ref:\s*["']?#/components/schemas/([^"'\s]+)["']?\s*$""")
NULL_ITEM = re.compile(r"""^-\s+type:\s*["']?null["']?\s*$""")

# Properties that upstream spells `anyOf: [X, null]`; each must end up with a
# nullable `type`, or the run fails (catches upstream renames and new shapes).
EXPECTED_NULLABLE = {
    "address_info/items/properties/stake_address": "string",
    "address_list/items/properties/stake_address": "string",
    "address_list/items/properties/stake_address_hex": "string",
    "account_rewards/items/properties/rewards/items/properties/pool_id": "string",
    "account_reward_history/items/properties/pool_id_bech32": "string",
    "block_tx_info/items/properties/inputs": "array",
    "tx_info/items/properties/collateral_inputs": "array",
    "tx_info/items/properties/reference_inputs": "array",
}


def deep_target(line):
    """The `<Name>/...` path of a deep schema ref on this (stripped) line, else None."""
    m = SCHEMA_REF.match(line.strip())
    return m.group(1) if m and "/" in m.group(1) else None


def child_key(lines, lo, hi, key):
    """Index of `key:` among the direct children of the block lines[lo:hi], else None."""
    ind = next((indent_of(l) for l in lines[lo:hi] if is_content(l)), None)
    pattern = re.compile(r"\s*" + re.escape(key) + r":\s*(#.*)?$")
    return next(
        (j for j in range(lo, hi)
         if is_content(lines[j]) and indent_of(lines[j]) == ind and pattern.match(lines[j])),
        None,
    )


def locate_schema(lines, path, depth=0):
    """(key line, block end) of components/schemas/<path>, following `$ref`s on the way."""
    if depth > 50:
        raise SystemExit(f"exact-numbers: $ref cycle while resolving {path}")
    segs = path.split("/")
    start, end = find(lines, ["components", "schemas", segs[0]])
    for k, seg in enumerate(segs[1:], start=1):
        j = child_key(lines, start + 1, end, seg)
        if j is None:
            ind = next((indent_of(l) for l in lines[start + 1 : end] if is_content(l)), None)
            ref = next((l for l in lines[start + 1 : end]
                        if is_content(l) and indent_of(l) == ind and SCHEMA_REF.match(l.strip())), None)
            if ref is None:
                raise SystemExit(f"exact-numbers: cannot resolve #/components/schemas/{path}")
            rest = "/".join([SCHEMA_REF.match(ref.strip()).group(1)] + segs[k:])
            return locate_schema(lines, rest, depth + 1)
        start, end = j, block_end(lines, j)
    return start, end


def dedent(block):
    """Strip the common indent of a block's content lines; drop surrounding blank lines."""
    content = [l for l in block if is_content(l)]
    if not content:
        return []
    ind = min(indent_of(l) for l in content)
    out = [(l[ind:] if indent_of(l) >= ind else l.lstrip()) if l.strip() else "" for l in block]
    while out and not out[0].strip():
        out.pop(0)
    while out and not out[-1].strip():
        out.pop()
    return out


def entries(block):
    """Split dedented mapping lines into an ordered list of (key, lines)."""
    out = []
    for line in block:
        if line.startswith("#"):
            continue  # a comment between keys is about the source location
        if is_content(line) and indent_of(line) == 0:
            if line.startswith("- "):
                raise SystemExit(f"exact-numbers: unexpected list item in a mapping: {line!r}")
            out.append([line.split(":", 1)[0].strip(), [line]])
        elif out:
            out[-1][1].append(line)
        # top-level comments before the first key are dropped
    return [(k, v) for k, v in out]


def list_items(entry_lines):
    """The items (dedented to mappings) of a `key:` entry whose value is a block list."""
    body = dedent(entry_lines[1:])
    items = []
    for line in body:
        if is_content(line) and indent_of(line) == 0:
            if not line.startswith("- "):
                raise SystemExit(f"exact-numbers: expected a list item, got {line!r}")
            items.append(["  " + line[2:]])
        elif items:
            items[-1].append(line)
    return [dedent(i) for i in items]


def merge(target, site):
    """Target entries overlaid with the site's (the site's keys win)."""
    site_keys = dict(site)
    out = [(k, site_keys.pop(k, v)) for k, v in target]
    return out + [(k, v) for k, v in site if k in site_keys]


def make_nullable(ents, where):
    for idx, (k, v) in enumerate(ents):
        if k != "type":
            continue
        value = v[0].split(":", 1)[1].strip()
        if value.startswith("["):
            types = [t.strip().strip("\"'") for t in value.strip("[]").split(",")]
        else:
            types = [value.strip("\"'")]
        if "null" not in types:
            types.append("null")
        rendered = ", ".join('"null"' if t == "null" else t for t in types)
        ents[idx] = ("type", [f"type: [{rendered}]"] + v[1:])
        return ents
    raise SystemExit(f"exact-numbers: anyOf with null at {where} has no `type` to make nullable")


def normalize(lines, ents, where, depth=0):
    """Resolve a mapping's top-level deep ref, single allOf and nullable anyOf."""
    if depth > 50:
        raise SystemExit(f"exact-numbers: $ref cycle at {where}")
    keys = dict(ents)
    if "$ref" in keys and deep_target(keys["$ref"][0]):
        path = deep_target(keys["$ref"][0])
        start, end = locate_schema(lines, path)
        target = normalize(lines, entries(dedent(lines[start + 1 : end])), path, depth + 1)
        return normalize(lines, merge(target, [e for e in ents if e[0] != "$ref"]), where, depth + 1)
    if "allOf" in keys:
        items = list_items(keys["allOf"])
        if len(items) == 1 and deep_target(items[0][0]) and len(entries(items[0])) == 1:
            inner = normalize(lines, entries(items[0]), where, depth + 1)
            return normalize(lines, merge(inner, [e for e in ents if e[0] != "allOf"]), where, depth + 1)
    if "anyOf" in keys:
        items = list_items(keys["anyOf"])
        nulls = [i for i in items if len(i) == 1 and NULL_ITEM.match("- " + i[0].strip())]
        if nulls:
            others = [i for i in items if i not in nulls]
            if len(others) != 1:
                raise SystemExit(f"exact-numbers: anyOf with null and {len(others)} other members at {where}")
            other = entries(others[0])
            if "$ref" in dict(other) and not deep_target(dict(other)["$ref"][0]):
                raise SystemExit(f"exact-numbers: anyOf [named $ref, null] at {where} is not handled")
            inner = normalize(lines, other, where, depth + 1)
            merged = merge(inner, [e for e in ents if e[0] != "anyOf"])
            return make_nullable(merged, where)
    return ents


def render(ents, ind, dash=False):
    out = []
    for k, v in ents:
        out += v
    pad = " " * ind
    rendered = [pad + l if l.strip() else "" for l in out]
    if dash and rendered:
        rendered[0] = " " * (ind - 2) + "- " + rendered[0][ind:]
    return rendered


def needs_work(lines, i):
    """Whether line i is the first key of a mapping (or list item) normalize would change."""
    s = lines[i].strip()
    if deep_target(s.removeprefix("- ")):
        return True
    if s in ("anyOf:", "allOf:", "- anyOf:", "- allOf:"):
        end = block_end(lines, i)
        body = [l.strip() for l in lines[i + 1 : end] if is_content(l)]
        if s.endswith("anyOf:"):
            return any(NULL_ITEM.match(b) for b in body)
        items = [b for b in body if b.startswith("- ")]
        return len(items) == 1 and deep_target(items[0][2:]) is not None and len(body) == 1
    return False


def mapping_bounds(lines, i):
    """(start, end, indent, is_list_item) of the mapping holding the key on line i."""
    line = lines[i]
    if line.strip().startswith("- "):
        ind = indent_of(line) + 2
        start = i
        end = i + 1
        while end < len(lines) and not (is_content(lines[end]) and indent_of(lines[end]) < ind):
            end += 1
        while end - 1 > start and not lines[end - 1].strip():
            end -= 1
        return start, end, ind, True
    ind = indent_of(line)
    start = i
    while start - 1 >= 0 and (not is_content(lines[start - 1]) or indent_of(lines[start - 1]) >= ind):
        if is_content(lines[start - 1]) and indent_of(lines[start - 1]) == ind and lines[start - 1].strip().startswith("- "):
            break
        start -= 1
    while start < i and not is_content(lines[start]):
        start += 1
    if start - 1 >= 0 and lines[start - 1].strip().startswith("- ") and indent_of(lines[start - 1]) + 2 == ind:
        start -= 1
        is_item = True
    else:
        is_item = False
    end = i + 1
    while end < len(lines) and not (is_content(lines[end]) and (indent_of(lines[end]) < ind or (
            indent_of(lines[end]) == ind and lines[end].strip().startswith("- ")))):
        end += 1
    while end - 1 > i and not lines[end - 1].strip():
        end -= 1
    return start, end, ind, is_item


def resolve_refs(lines):
    """Inline every deep `$ref` and rewrite `anyOf: [X, null]`. Returns the number of sites."""
    fixed, i, guard = 0, 0, 0
    while i < len(lines):
        if not is_content(lines[i]) or not needs_work(lines, i):
            i += 1
            continue
        guard += 1
        if guard > 100000:
            raise SystemExit("exact-numbers: deep $ref inlining does not terminate")
        start, end, ind, is_item = mapping_bounds(lines, i)
        block = lines[start:end]
        if is_item:
            block = [" " * ind + block[0].lstrip()[2:]] + block[1:]
        ents = entries(dedent(block))
        new = render(normalize(lines, ents, f"line {i + 1}"), ind, dash=is_item)
        if new == lines[start:end]:
            raise SystemExit(f"exact-numbers: cannot rewrite the schema at line {i + 1}: {lines[i].strip()}")
        lines[start:end] = new
        fixed += 1
        i = start
    return fixed


def check_resolved(lines):
    left = [n + 1 for n, l in enumerate(lines)
            if is_content(l) and (deep_target(l.strip().removeprefix("- ")) or NULL_ITEM.match(l.strip()))]
    if left:
        raise SystemExit(f"exact-numbers: unresolved deep $ref or null anyOf at lines {left[:10]}")
    for path, kind in EXPECTED_NULLABLE.items():
        start, end = find(lines, ["components", "schemas"] + path.split("/"))
        types = [l.split(":", 1)[1].strip() for l in lines[start + 1 : end]
                 if is_content(l) and indent_of(l) == indent_of(lines[start]) + 2
                 and l.strip().startswith("type:")]
        got = types[0] if types else None
        if got != f'[{kind}, "null"]':
            raise SystemExit(f"exact-numbers: expected {path} to be type [{kind}, null], got {got}")


# Property names that upstream types as `number` but are always non-negative
# integers (epochs, slots, indexes, op-cert counters). Every schema property
# with one of these names and type `number` (nullable or not) is pointed at
# LedgerUInt64; nullability is left to the property's optionality.
INTEGER_NAMES = {
    "epoch_no", "abs_slot", "epoch_slot", "absolute_slot", "active_epoch_no",
    "retiring_epoch", "earned_epoch", "spendable_epoch", "epoch", "expires_epoch_no",
    "proposed_epoch", "ratified_epoch", "enacted_epoch", "dropped_epoch", "expired_epoch",
    "expiration", "expiration_epoch", "tx_index", "index", "cert_index",
    "proposal_index", "op_cert_counter", "tx_block_index",
}
NUMBER_TYPE = re.compile(r"""^type:\s*(number|\[number,\s*["']?null["']?\])\s*$""")


def integer_fields(lines):
    """Point number-typed epoch/slot/index properties at LedgerUInt64. Returns names seen."""
    schemas, end = find(lines, ["components", "schemas"])
    seen, i = set(), schemas + 1
    while i < end:
        line = lines[i]
        m = re.match(r"^(\s*)([A-Za-z_][A-Za-z0-9_]*):\s*$", line)
        if m and m.group(2) in INTEGER_NAMES:
            bend = block_end(lines, i)
            ind = indent_of(line) + 2
            body = [l for l in lines[i + 1 : bend] if is_content(l) and indent_of(l) == ind]
            if any(NUMBER_TYPE.match(l.strip()) for l in body):
                kept = kept_lines(lines[i + 1 : bend], ind)
                new = kept + [" " * ind + U64[0]]
                lines[i + 1 : bend] = new
                end += len(new) - (bend - i - 1)
                seen.add(m.group(2))
            elif any(l.strip() == U64[0] for l in body):
                seen.add(m.group(2))
        i += 1
    missing = INTEGER_NAMES - seen
    if missing:
        raise SystemExit(f"exact-numbers: integer fields not found (upstream rename?): {sorted(missing)}")
    left = []
    for n, l in enumerate(lines[schemas:end], start=schemas):
        m = re.match(r"^(\s*)([A-Za-z_][A-Za-z0-9_]*):\s*$", l)
        if m and m.group(2) in INTEGER_NAMES:
            b = block_end(lines, n)
            if any(NUMBER_TYPE.match(x.strip()) for x in lines[n + 1 : b]
                   if indent_of(x) == indent_of(l) + 2):
                left.append(n + 1)
    if left:
        raise SystemExit(f"exact-numbers: integer fields still typed number at lines {left[:10]}")


# Free-form objects that hold no ledger data: documents published off chain, and
# answers forwarded from Ogmios. Everything else free-form is ledger data.
UNTYPED_OBJECTS = {"meta_json", "ogmiosresponse"}
FREE_OBJECT = re.compile(r'''^type:\s*(object|\[object, "null"\])\s*$''')
SHAPED = ("properties:", "additionalProperties:", "allOf:", "anyOf:", "oneOf:")


def ledger_objects(lines):
    """Point every free-form object in components/schemas at LedgerJSON.

    An untyped object generates as `OpenAPIObjectContainer`, which rounds a number
    outside Int64 through Double. New fields upstream are covered as well.
    """
    start, end = find(lines, ["components", "schemas"])
    changed, path, i = 0, [], start + 1
    while i < end:
        line = lines[i]
        if not is_content(line):
            i += 1
            continue
        ind = indent_of(line)
        while path and path[-1][0] >= ind:
            path.pop()
        key = re.match(r"\s*([\w-]+):\s*(#.*)?$", line)
        if key:
            path.append((ind, key.group(1), i))
        elif FREE_OBJECT.match(line.strip()) and path and path[-1][1] not in UNTYPED_OBJECTS:
            parent = path[-1][2]
            stop = block_end(lines, parent)
            siblings = [l.strip() for l in lines[parent + 1 : stop] if is_content(l) and indent_of(l) == ind]
            if not any(s.startswith(SHAPED) for s in siblings):
                lines[i] = " " * ind + ref("LedgerJSON")
                changed += 1
        i += 1
    return changed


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

    # 4. Every other deep `$ref` is inlined, and nullable anyOfs become nullable types.
    resolved = resolve_refs(lines)
    check_resolved(lines)

    # 5. Epoch/slot/index numbers become UInt64.
    integer_fields(lines)

    # 6. Free-form ledger objects become LedgerJSON.
    objects = ledger_objects(lines)
    if objects:
        print(f"Pointed {objects} free-form object(s) at LedgerJSON")
    if resolved:
        print(f"Inlined or made nullable {resolved} schema(s)")

    new_text = "\n".join(lines)
    if new_text != text:
        spec.write_text(new_text)
        print(f"Updated {spec}")
    else:
        print(f"{spec} already up to date")


if __name__ == "__main__":
    main()
