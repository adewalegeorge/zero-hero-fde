"""Lab w2d5: reference solution."""

from datetime import datetime, timezone

STATUS_NAMES = {1: "pending", 2: "processing", 3: "shipped", 4: "delivered",
                5: "returned", 6: "cancelled"}

REQUIRES_VERIFICATION = ("process_refund",)

HANDOFF_REQUIRED = ("customer_id", "issue", "recommended_action")


class ToolGate(object):
    def __init__(self, tools, pre_hooks=None, post_hooks=None):
        self.tools = tools
        self.pre_hooks = list(pre_hooks or [])
        self.post_hooks = list(post_hooks or [])
        self.state = {"verified_customer_id": None}
        self.log = []

    def call(self, name, args):
        # Pre-hooks run in code, before the tool. Unlike a prompt instruction, they
        # can't be talked out of a rule, so a blocked call never reaches the backend.
        for hook in self.pre_hooks:
            decision = hook(name, args, self.state)
            if decision:
                self.log.append({"tool": name, "args": args, "outcome": "blocked"})
                return {"ok": False, "blocked": True, "reason": decision["reason"],
                        "redirect": decision.get("redirect")}
        if name not in self.tools:
            self.log.append({"tool": name, "args": args, "outcome": "error"})
            return {"ok": False, "blocked": False, "error": "Unknown tool: %s" % name}
        try:
            result = self.tools[name](**args)
        except Exception as exc:
            self.log.append({"tool": name, "args": args, "outcome": "error"})
            return {"ok": False, "blocked": False, "error": "%s: %s" % (type(exc).__name__, exc)}
        for hook in self.post_hooks:
            result = hook(name, result)
        # The gate, not the model, records who was verified. The model can claim
        # anything in text; only a real get_customer result unlocks refunds.
        if name == "get_customer" and isinstance(result, dict) and result.get("verified") is True:
            self.state["verified_customer_id"] = result.get("customer_id")
        self.log.append({"tool": name, "args": args, "outcome": "ok"})
        return {"ok": True, "result": result}


def require_verified_customer(name, args, state):
    if name not in REQUIRES_VERIFICATION:
        return None
    verified = state.get("verified_customer_id")
    if verified is None or verified != args.get("customer_id"):
        return {"reason": "Verify the customer with get_customer before calling %s." % name,
                "redirect": "get_customer"}
    return None


def refund_limit(limit=500.0):
    def hook(name, args, state):
        if name == "process_refund" and float(args.get("amount", 0)) > limit:
            return {"reason": "Refunds over $%.2f need a human supervisor." % limit,
                    "redirect": "escalate_to_human"}
        return None
    hook.__name__ = "refund_limit_%d" % int(limit)
    return hook


def _to_utc_iso(value):
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        dt = datetime.fromtimestamp(value, tz=timezone.utc)
    elif isinstance(value, str):
        try:
            # Python 3.9's fromisoformat doesn't accept a trailing "Z".
            dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError:
            return value
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        dt = dt.astimezone(timezone.utc)
    else:
        return value
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


def _normalize(value, key=None):
    if isinstance(value, dict):
        return {k: _normalize(v, k) for k, v in value.items()}
    if isinstance(value, list):
        return [_normalize(v) for v in value]
    if key is not None and key.endswith("_at"):
        return _to_utc_iso(value)
    if key == "status" and isinstance(value, int) and not isinstance(value, bool):
        return STATUS_NAMES.get(value, "unknown")
    return value


def normalize_record(name, result):
    # One format for every tool, so the model compares like with like. "1762178700"
    # and "2025-11-03T14:05:00+00:00" are the same moment; the model shouldn't
    # have to work that out on every turn.
    return _normalize(result)


def build_handoff(case):
    missing = [k for k in HANDOFF_REQUIRED if not case.get(k)]
    if missing:
        raise ValueError("Handoff is missing: %s" % ", ".join(missing))
    return {
        "customer_id": case["customer_id"],
        "customer_name": case.get("customer_name"),
        "order_id": case.get("order_id"),
        "issue_summary": case["issue"],
        "root_cause": case.get("root_cause") or "unknown",
        "refund_amount": case.get("refund_amount"),
        "actions_taken": list(case.get("actions_taken") or []),
        "escalation_reason": case.get("escalation_reason"),
        "recommended_action": case["recommended_action"],
    }


def _fact(value):
    if value is None:
        return "unknown"
    if isinstance(value, float):
        return "%.2f" % value
    if isinstance(value, (list, tuple)):
        return ", ".join(_fact(v) for v in value)
    return str(value)


def case_facts_block(facts):
    # Facts live outside the summarized history, verbatim, so "$612.40 by
    # 12 December" never decays into "a refund soon".
    lines = ["%s: %s" % (k, _fact(facts[k])) for k in sorted(facts)]
    return "<case_facts>\n" + "\n".join(lines) + "\n</case_facts>"
