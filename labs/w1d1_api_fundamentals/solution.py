"""Lab w1d1: reference solution."""

from labs.common.models import DEFAULT_MODEL, PRICES


class TruncatedResponse(Exception):
    """Raised when the model stopped because it hit max_tokens."""


class Refused(Exception):
    """Raised when the model declined the request (stop_reason == "refusal")."""


def extract_text(message):
    # A response can hold several blocks (thinking, text, tool_use). Reading only
    # content[0] breaks as soon as a thinking block comes first.
    return "".join(b.text for b in message.content if b.type == "text")


def ask(client, question, system=None, model=DEFAULT_MODEL, max_tokens=1024):
    params = {
        "model": model,
        "max_tokens": max_tokens,
        "messages": [{"role": "user", "content": question}],
    }
    if system is not None:
        params["system"] = system
    response = client.messages.create(**params)
    # stop_reason, not the text, tells you how the turn ended. A truncated answer
    # looks like a normal answer that stops early, so callers must hear about it.
    if response.stop_reason == "max_tokens":
        raise TruncatedResponse("Raise max_tokens or ask for a shorter answer.")
    if response.stop_reason == "refusal":
        raise Refused(str(response.stop_details))
    return extract_text(response)


def _block_dict(block):
    if hasattr(block, "model_dump"):
        return block.model_dump()
    return block.to_dict()


class Conversation(object):
    def __init__(self, client, system=None, model=DEFAULT_MODEL, max_tokens=1024):
        self.client = client
        self.system = system
        self.model = model
        self.max_tokens = max_tokens
        self.history = []

    def send(self, text):
        self.history.append({"role": "user", "content": text})
        params = {"model": self.model, "max_tokens": self.max_tokens, "messages": self.history}
        if self.system is not None:
            params["system"] = self.system
        response = self.client.messages.create(**params)
        # The API is stateless: memory is whatever you resend. Keep the full blocks
        # so later turns can carry tool_use and thinking blocks unchanged.
        self.history.append({"role": "assistant",
                             "content": [_block_dict(b) for b in response.content]})
        return extract_text(response)


def estimate_cost(messages, model=DEFAULT_MODEL):
    price = PRICES[model]
    total = 0.0
    for m in messages:
        u = m.usage
        total += u.input_tokens * price["input"]
        total += u.output_tokens * price["output"]
        total += (getattr(u, "cache_read_input_tokens", 0) or 0) * price["cache_read"]
    return round(total / 1000000.0, 6)
