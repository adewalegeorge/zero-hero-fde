"""An offline stand-in for the Anthropic Python SDK client.

The labs test your code against FakeClient so that they run without an API key,
cost nothing, and give the same result every time. FakeClient copies the shape of
the real SDK objects that the labs use:

    client.messages.create(**kwargs) -> Message
    message.content            -> list of blocks with .type ("text", "tool_use", "thinking")
    message.stop_reason        -> "end_turn" | "tool_use" | "max_tokens" | "refusal" | ...
    message.usage.input_tokens / output_tokens / cache_read_input_tokens / ...

Real SDK objects are richer. If you write code that only touches the attributes
above, the same code works against anthropic.Anthropic().
"""

import itertools
import json

_ids = itertools.count(1)


class Block(object):
    """A content block: text, tool_use, or thinking."""

    def __init__(self, type, text=None, id=None, name=None, input=None, thinking=None):
        self.type = type
        self.text = text
        self.id = id
        self.name = name
        self.input = input
        self.thinking = thinking

    def to_dict(self):
        """Returns the block as the dict you send back in the next request."""
        if self.type == "text":
            return {"type": "text", "text": self.text}
        if self.type == "tool_use":
            return {"type": "tool_use", "id": self.id, "name": self.name, "input": self.input}
        if self.type == "thinking":
            return {"type": "thinking", "thinking": self.thinking or ""}
        return {"type": self.type}

    # The real SDK uses pydantic models, which offer model_dump().
    model_dump = to_dict

    def __repr__(self):
        return "Block(%r)" % (self.to_dict(),)


class Usage(object):
    def __init__(self, input_tokens=10, output_tokens=10,
                 cache_creation_input_tokens=0, cache_read_input_tokens=0):
        self.input_tokens = input_tokens
        self.output_tokens = output_tokens
        self.cache_creation_input_tokens = cache_creation_input_tokens
        self.cache_read_input_tokens = cache_read_input_tokens


class Message(object):
    def __init__(self, content, stop_reason="end_turn", usage=None,
                 model="claude-opus-5-5", stop_details=None):
        self.id = "msg_fake_%d" % next(_ids)
        self.type = "message"
        self.role = "assistant"
        self.content = content
        self.stop_reason = stop_reason
        self.usage = usage or Usage()
        self.model = model
        self.stop_details = stop_details


def text_message(text, stop_reason="end_turn", input_tokens=10, output_tokens=None, **kw):
    """Builds a message with one text block."""
    if output_tokens is None:
        output_tokens = max(1, len(text) // 4)
    return Message([Block("text", text=text)], stop_reason=stop_reason,
                   usage=Usage(input_tokens, output_tokens, **kw))


def json_message(obj, **kw):
    """Builds a text message whose text is obj serialized as JSON."""
    return text_message(json.dumps(obj), **kw)


def tool_use_message(calls, text=None):
    """Builds a message that asks for one or more tool calls.

    calls is a list of (name, input) pairs, or a single (name, input) pair.
    """
    if calls and isinstance(calls, tuple):
        calls = [calls]
    content = []
    if text:
        content.append(Block("text", text=text))
    for name, args in calls:
        content.append(Block("tool_use", id="toolu_fake_%d" % next(_ids), name=name, input=args))
    return Message(content, stop_reason="tool_use")


def refusal_message(category="cyber"):
    """Builds a message that a safety classifier declined."""
    return Message([], stop_reason="refusal",
                   stop_details={"type": "refusal", "category": category, "explanation": "declined"})


class FakeAPIError(Exception):
    """Mimics anthropic.APIStatusError: has status_code and response headers."""

    def __init__(self, status_code, message="error", headers=None):
        Exception.__init__(self, message)
        self.status_code = status_code
        self.headers = headers or {}


class FakeRateLimitError(FakeAPIError):
    def __init__(self, retry_after=None):
        headers = {"retry-after": str(retry_after)} if retry_after is not None else {}
        FakeAPIError.__init__(self, 429, "rate_limit_error", headers)


class FakeOverloadedError(FakeAPIError):
    def __init__(self):
        FakeAPIError.__init__(self, 529, "overloaded_error")


class FakeMessages(object):
    def __init__(self, script=None, responder=None):
        self._script = list(script or [])
        self._responder = responder
        self.calls = []

    def create(self, **kwargs):
        # Records a deep copy so later mutation of `messages` by the caller doesn't
        # rewrite history in the record. Tests often assert on what was sent.
        self.calls.append(json.loads(json.dumps(kwargs, default=_jsonable)))
        if self._responder is not None:
            result = self._responder(kwargs)
        elif self._script:
            result = self._script.pop(0)
        else:
            raise AssertionError("FakeClient ran out of scripted responses "
                                 "(your code made more API calls than expected).")
        if isinstance(result, Exception):
            raise result
        if isinstance(result, str):
            return text_message(result)
        return result


def _jsonable(obj):
    if hasattr(obj, "to_dict"):
        return obj.to_dict()
    return repr(obj)


class FakeClient(object):
    """Drop-in for anthropic.Anthropic() in tests.

    Give it either a script (a list of Message objects, strings, or exceptions,
    returned in order) or a responder (a function that receives the request
    kwargs and returns one of those).
    """

    def __init__(self, script=None, responder=None):
        self.messages = FakeMessages(script, responder)

    @property
    def calls(self):
        return self.messages.calls


def last_user_text(kwargs):
    """Returns the text of the last user message in a request. Handy in responders."""
    for msg in reversed(kwargs.get("messages", [])):
        if msg.get("role") != "user":
            continue
        content = msg.get("content")
        if isinstance(content, str):
            return content
        parts = []
        for block in content:
            if isinstance(block, dict) and block.get("type") == "text":
                parts.append(block.get("text", ""))
            elif isinstance(block, dict) and block.get("type") == "tool_result":
                c = block.get("content")
                parts.append(c if isinstance(c, str) else json.dumps(c))
        return "\n".join(parts)
    return ""
