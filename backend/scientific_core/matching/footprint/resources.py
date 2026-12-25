"""Deterministic resource controls and exact rational evidence for offline ALG-02."""

from collections.abc import Iterable, Mapping
from dataclasses import asdict, dataclass, fields
from decimal import Decimal
from fractions import Fraction
from itertools import chain
import json
from math import isfinite
import re
from typing import Any

from ... import identity
from ...errors import Diagnostic, ScientificError
from ...parsing import RoundedFraction


@dataclass(frozen=True, slots=True)
class ExecutionBudget:
    """Finite capacity of an offline attempt, independent of scientific identity."""

    input_units: int = 16 * 1024**2
    segments: int = 8_192
    pairs: int = 4_096
    work_units: int = 24_000_000
    arithmetic_bits: int = 65_536
    evidence_bytes: int = 8 * 1024**2

    def __post_init__(self) -> None:
        if any(
            type(value := getattr(self, field.name)) is not int or value <= 0
            for field in fields(self)
        ):
            raise ValueError("Execution budgets must be positive finite integers.")


DEFAULT_BUDGET = ExecutionBudget()


class IncompleteFootprint(ScientificError):
    """Execution did not finish. No scientific bundle or partial result is published."""

    def __init__(
        self,
        phase: str,
        limit: str,
        allowed: int,
        required: int,
        usage: Mapping,
        budget: ExecutionBudget,
    ):
        self.phase = phase
        self.limit = limit
        self.allowed = allowed
        self.required = required
        self.usage = dict(usage)
        self.budget = budget
        super().__init__(
            Diagnostic(
                "execution",
                "ALG02_INCOMPLETE_BUDGET",
                f"Budget exceeded during {phase}. Retry the same inputs with a higher explicit finite budget.",
                (limit,),
            )
        )


class Meter:
    """Bound preparation and reserve the same work for independent verification."""

    def __init__(
        self,
        plan: ExecutionBudget,
        phase: str,
        *,
        input_units: int = 0,
        work_units: int = 0,
        arithmetic_bits: int = 0,
    ):
        self.plan = plan
        self.phase = phase
        self.usage = dict.fromkeys(asdict(plan), 0)
        self.usage["input_units"] = input_units
        self.usage["work_units"] = work_units
        self.completed_pairs = 0
        self.peak("arithmetic_bits", arithmetic_bits)

    def check(self, limit: str, required: int) -> None:
        allowed = getattr(self.plan, limit)
        if required > allowed:
            raise IncompleteFootprint(
                self.phase,
                limit,
                allowed,
                required,
                {**self.usage, "completed_pairs_in_pass": self.completed_pairs},
                self.plan,
            )

    def peak(self, limit: str, required: int) -> None:
        self.check(limit, required)
        self.usage[limit] = max(self.usage[limit], required)

    def charge(self, limit: str, quantity: int) -> None:
        required = self.usage[limit] + quantity
        self.check(limit, required)
        self.usage[limit] = required

    def scratch(self, estimate: int) -> None:
        self.check("input_units", self.usage["input_units"] + estimate)
        self.usage["scratch_input_units"] = max(self.usage.get("scratch_input_units", 0), estimate)

    def work(self, quantity: int) -> None:
        self.charge("work_units", quantity * (1 if self.phase == "preparation" else 2))

    def integer_work(self, bits: int, operations: int = 1) -> None:
        self.peak("arithmetic_bits", bits)
        # A conservatively sized limb product is a deterministic cost proxy.
        self.work(((bits + 63) // 64) ** 2 * operations)

    def scan_input(self, *roots: Any) -> None:
        """Charge in-place before snapshots, canonicalization or list copies."""
        stack: list[Iterable] = [iter(roots)]
        while stack:
            nodes = stack[-1]
            value = next(nodes, _END)
            if value is _END:
                stack.pop()
                continue
            if isinstance(value, Mapping):
                self.charge("input_units", 128)
                stack.append(iter(chain.from_iterable(value.items())))
            elif isinstance(value, (tuple, list)):
                self.charge("input_units", 128)
                stack.append(iter(value))
            elif isinstance(value, str):
                self.charge("input_units", 16 + 6 * len(value))
            elif isinstance(value, bytes):
                self.charge("input_units", 16 + len(value))
            elif type(value) is int:
                self.charge("input_units", 16 + value.bit_length())
            else:
                self.charge("input_units", 40)


_END = object()
_RATIONAL = re.compile(r"(0|-?[1-9][0-9]*)(?:/([1-9][0-9]*))?")


def encode_exact(value: Fraction, meter: Meter) -> str:
    """Keep the existing normalized decimal integer or n/d evidence encoding."""
    n, d = value.numerator, value.denominator
    meter.integer_work(n.bit_length())
    if d != 1:
        meter.integer_work(d.bit_length())
    # Decimal from int is exact and independent of the context precision.
    # Each component is metered before its local decimal encoding.
    text = str(Decimal(n))
    return text if d == 1 else f"{text}/{Decimal(d)}"


def _reserve_decimal_integer(part: str, meter: Meter) -> None:
    """Prove the decimal magnitude fits and reserve work before conversion."""
    magnitude = part.removeprefix("-")
    digits = len(magnitude)
    cap = meter.plan.arithmetic_bits
    # Fixed rational bounds enclosing log2(10). Zero can use the same
    # one-digit estimate; the rare ambiguous boundary is compared exactly.
    min_bits = (max(0, digits - 1) * 332_192) // 100_000 + 1
    upper_bits = (digits * 332_193 + 99_999) // 100_000
    meter.check("arithmetic_bits", min_bits)
    if upper_bits > cap:
        # This branch is reachable only when cap is comparable to the input
        # length. Build 2**cap - 1 using two cap-bit operands and no cap+1
        # bit sentinel. Charge before both construction and conversion.
        meter.integer_work(cap, 2)
        top_bit = 1 << (cap - 1)
        maximum = str(Decimal(top_bit | (top_bit - 1)))
        if (digits, magnitude) > (len(maximum), maximum):
            meter.check("arithmetic_bits", cap + 1)
    meter.integer_work(min(cap, upper_bits))


def _decode_integer(part: str, meter: Meter) -> int:
    _reserve_decimal_integer(part, meter)
    return int(Decimal(part))


def reserve_canonical_numbers(value: Any, meter: Meter) -> None:
    """Preflight numeric formatting before the RFC 8785 serializer runs."""
    meter.work(1)
    if isinstance(value, Mapping):
        for child in value.values():
            reserve_canonical_numbers(child, meter)
    elif isinstance(value, (list, tuple)):
        for child in value:
            reserve_canonical_numbers(child, meter)
    elif type(value) is int:
        meter.integer_work(value.bit_length())
    elif type(value) in (float, RoundedFraction):
        # The pinned serializer formats a binary64, then passes the exponent
        # from that same spelling to int(). Inspect its text before that call.
        _, _, exponent = str(float(value)).partition("e")
        if exponent:
            _reserve_decimal_integer(exponent.lstrip("+-0") or "0", meter)


def canonical_json(value: Any, meter: Meter) -> bytes:
    """Keep shared canonical bytes with an attempt-local numeric preflight."""
    reserve_canonical_numbers(value, meter)
    return identity.canonical_bytes(value)


def load_budgeted_json(content: bytes, meter: Meter) -> Any:
    """Decode canonical scientific JSON within the active attempt's limits."""
    meter.work((len(content) + 63) // 64)

    def integer(part: str) -> int:
        meter.work(len(part))
        _reserve_decimal_integer(part, meter)
        # Retain the standard JSON parser's interpreter-level digit limit.
        return int(part)

    def binary64(part: str) -> float:
        meter.work(len(part))
        # A canonical binary64 spelling has at most 17 significant digits.
        # Fixed notation can add a sign, decimal point, and up to six zeros
        # before the first significant digit.
        if len(part) > 25:
            raise ValueError("Expected a canonical-length binary64 number.")
        value = float(part)
        if not isfinite(value):
            raise ValueError("Expected a finite JSON number.")
        return value

    return json.loads(content, parse_int=integer, parse_float=binary64, parse_constant=binary64)


def decode_exact(text: str, *, budget: ExecutionBudget = DEFAULT_BUDGET) -> Fraction:
    """Read one exact canonical metric within explicit byte and arithmetic limits."""
    meter = Meter(budget, "readback")
    if not isinstance(text, str):
        raise ValueError("Expected a canonical decimal rational string.")
    meter.peak("evidence_bytes", len(text))
    permitted_digits = budget.arithmetic_bits * 30_103 // 100_000 + 1
    # Refuse arbitrarily large decimal conversions before parsing. The digit
    # bound admits at most a few extra bits and the exact bound follows.
    if len(text) > 2 * permitted_digits + 2:
        raise IncompleteFootprint(
            "readback",
            "arithmetic_bits",
            budget.arithmetic_bits,
            budget.arithmetic_bits + 1,
            meter.usage,
            budget,
        )
    meter.work(len(text))
    match = _RATIONAL.fullmatch(text)
    if match is None:
        raise ValueError("Expected a canonical decimal rational string.")
    parts = tuple(part for part in match.groups() if part is not None)
    integers = [_decode_integer(part, meter) for part in parts]
    meter.integer_work(max(value.bit_length() for value in integers), 2)
    rational = Fraction(*integers)
    if encode_exact(rational, meter) != text:
        raise ValueError("Exact metric is not in reduced canonical form.")
    return rational


def _operand_bits(left: Fraction, right: Fraction) -> tuple[int, int, int, int]:
    return (
        left.numerator.bit_length(),
        left.denominator.bit_length(),
        right.numerator.bit_length(),
        right.denominator.bit_length(),
    )


def add_exact(left: Fraction, right: Fraction, meter: Meter | None) -> Fraction:
    """Reserve both unreduced cross-products, the sum and normalization."""
    if meter is not None:
        a, b, c, d = _operand_bits(left, right)
        meter.integer_work(max(a, b, c, d, a + d + 1, c + b + 1, b + d))
    return left + right


def multiply_exact(left: Fraction, right: Fraction, meter: Meter | None) -> Fraction:
    """Reserve operands and both unreduced products before multiplication."""
    if meter is not None:
        a, b, c, d = _operand_bits(left, right)
        meter.integer_work(max(a, b, c, d, a + c, b + d))
    return left * right


def divide_exact(left: Fraction, right: Fraction, meter: Meter | None) -> Fraction:
    """Reserve operands and both unreduced products before division."""
    if meter is not None:
        a, b, c, d = _operand_bits(left, right)
        meter.integer_work(max(a, b, c, d, a + d, b + c))
    return left / right


def at_most_exact(left: Fraction, right: Fraction, meter: Meter | None) -> bool:
    """Reserve both cross-products before Fraction's comparison runs."""
    if meter is not None:
        a, b, c, d = _operand_bits(left, right)
        meter.integer_work(max(a, b, c, d, a + d, c + b), 2)
    return left <= right


def wire_float(value: Fraction, meter: Meter) -> float:
    """Reserve operands and binary64 rounding shifts before conversion."""
    bits = max(value.numerator.bit_length(), value.denominator.bit_length())
    meter.integer_work(bits + 1075)
    return float(value)


def reported_time_limit_us(encoded_seconds: bytes, meter: Meter) -> int:
    """Convert a canonical, finite JSON number to a metered integral µs gate."""
    # The canonical binary64 spelling bounds the coefficient and exponent
    # lengths. Shift the decimal spelling without creating a power of ten.
    coefficient, _, exponent = encoded_seconds.decode().partition("e")
    whole, _, fractional = coefficient.partition(".")
    digits = (whole + fractional).lstrip("0")
    if not digits:
        return 0
    shift = 6 - len(fractional)
    if exponent:
        meter.integer_work(16)
        shift += int(exponent)
    if shift < 0:
        split = len(digits) + shift
        if split <= 0 or any(digit != "0" for digit in digits[split:]):
            raise ScientificError(
                Diagnostic("semantic", "ALG02_TIME_GATE", "Use an exact microsecond threshold.")
            )
        digits = digits[:split]
    else:
        digits += "0" * shift
    return _decode_integer(digits, meter)
