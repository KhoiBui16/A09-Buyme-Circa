"""Read and validate the audit and checkout settings from YAML."""

import re
from dataclasses import dataclass
from pathlib import Path

import yaml
from yaml.nodes import MappingNode, Node, ScalarNode

ROOT = Path(__file__).resolve().parents[1]
CONFIG_PATH = ROOT / "config.yaml"
YAML_STRING = "tag:yaml.org,2002:str"
YAML_INTEGER = "tag:yaml.org,2002:int"


@dataclass(frozen=True)
class AuditRules:
    """Status accepted for revenue and the USD-to-VND conversion rate."""

    accepted_status: str
    usd_to_vnd: int

    @property
    def exchange_rate_vnd(self) -> dict[str, int]:
        """Return the only two supported currency rates in VND."""
        return {"VND": 1, "USD": self.usd_to_vnd}


@dataclass(frozen=True)
class CheckoutRules:
    """Discount, shipping and validation parameters shared by v1 and v2."""

    max_amount: int
    discount_threshold: int
    discount_percent: int
    discount_cap: int
    free_shipping_threshold: int


@dataclass(frozen=True)
class Config:
    """Runtime configuration for all three exercises."""

    audit: AuditRules
    checkout: CheckoutRules


def read_fields(node: Node | None, names: tuple[str, ...], location: str) -> dict[str, Node]:
    """Require exactly the expected mapping keys and detect duplicate keys."""
    if not isinstance(node, MappingNode):
        raise ValueError(f"{location} phải là một nhóm khóa YAML.")
    values: dict[str, Node] = {}
    for key, value in node.value:
        if not isinstance(key, ScalarNode) or key.tag != YAML_STRING or key.value not in names:
            label = key.value if isinstance(key, ScalarNode) else "(khóa phức hợp)"
            raise ValueError(f"{location} có khóa không hỗ trợ: {label}.")
        if key.value in values:
            raise ValueError(f"{location} lặp khóa {key.value}.")
        values[key.value] = value
    missing = [name for name in names if name not in values]
    if missing:
        raise ValueError(f"{location} thiếu khóa: {', '.join(missing)}.")
    return values


def read_integer(node: Node, location: str) -> int:
    """Require an unquoted non-negative base-ten integer using only digits."""
    if (
        not isinstance(node, ScalarNode)
        or node.tag != YAML_INTEGER
        or node.style is not None
        or not re.fullmatch(r"0|[1-9][0-9]*", node.value)
    ):
        raise ValueError(f"{location} cần số nguyên không âm, ví dụ 110000.")
    return int(node.value)


def parse_config(document: str) -> Config:
    """Validate YAML syntax, exact keys, integer notation and rule bounds."""
    try:
        root = yaml.compose(document, Loader=yaml.SafeLoader)
    except yaml.YAMLError as exc:
        raise ValueError(f"YAML sai cú pháp. {exc}") from exc

    groups = read_fields(root, ("audit", "checkout"), "config.yaml")
    audit = read_fields(groups["audit"], ("accepted_status", "exchange_rate_vnd"), "audit")
    status = audit["accepted_status"]
    if (
        not isinstance(status, ScalarNode) or status.tag != YAML_STRING
        or not status.value or status.value != status.value.strip()
    ):
        raise ValueError("audit.accepted_status cần chuỗi trạng thái có giá trị.")
    rates = read_fields(audit["exchange_rate_vnd"], ("VND", "USD"), "audit.exchange_rate_vnd")
    vnd = read_integer(rates["VND"], "audit.exchange_rate_vnd.VND")
    usd = read_integer(rates["USD"], "audit.exchange_rate_vnd.USD")
    if vnd != 1 or usd == 0:
        raise ValueError("Tỷ giá VND phải bằng 1 và tỷ giá USD phải lớn hơn 0.")

    checkout_fields = ("max_amount", "discount_threshold", "discount_percent", "discount_cap", "free_shipping_threshold")
    fields = read_fields(groups["checkout"], checkout_fields, "checkout")
    rules = CheckoutRules(**{name: read_integer(node, f"checkout.{name}") for name, node in fields.items()})
    if rules.discount_percent > 100:
        raise ValueError("checkout.discount_percent phải từ 0 đến 100.")
    if max(rules.discount_threshold, rules.free_shipping_threshold) > rules.max_amount:
        raise ValueError("Ngưỡng giảm giá và miễn giao hàng phải nằm trong khoảng từ 0 đến checkout.max_amount.")
    return Config(AuditRules(status.value, usd), rules)


def load_config(path: Path = CONFIG_PATH) -> Config:
    """Read one UTF-8 YAML file and return validated settings."""
    return parse_config(path.read_text(encoding="utf-8-sig"))
