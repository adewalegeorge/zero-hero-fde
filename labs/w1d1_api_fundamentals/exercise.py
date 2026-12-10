"""Lab w1d1: API fundamentals. Replace every NotImplementedError."""

from labs.common.models import DEFAULT_MODEL, PRICES


class TruncatedResponse(Exception):
    """Raised when the model stopped because it hit max_tokens."""


class Refused(Exception):
    """Raised when the model declined the request (stop_reason == "refusal")."""


def extract_text(message):
    """Returns the text of every text block in message.content, joined with "".

    Ignores blocks of any other type, such as thinking or tool_use.
    """
    raise NotImplementedError("TODO: extract_text")


def ask(client, question, system=None, model=DEFAULT_MODEL, max_tokens=1024):
    """Sends one user question and returns the answer text.

    - Passes model, max_tokens, and messages to client.messages.create.
    - Passes system only when it isn't None.
    - Raises TruncatedResponse when stop_reason is "max_tokens".
    - Raises Refused when stop_reason is "refusal".
    """
    raise NotImplementedError("TODO: ask")


class Conversation(object):
    """A multi-turn chat that remembers every turn.

    history is a list of {"role": ..., "content": ...} dicts that you send as
    `messages` on every request.
    """

    def __init__(self, client, system=None, model=DEFAULT_MODEL, max_tokens=1024):
        raise NotImplementedError("TODO: Conversation.__init__")

    def send(self, text):
        """Adds a user turn, calls the API, records the assistant turn, returns its text.

        Record the assistant turn as a list of block dicts (block.to_dict() on the
        fake, block.model_dump() on the real SDK), not only the text.
        """
        raise NotImplementedError("TODO: Conversation.send")


def estimate_cost(messages, model=DEFAULT_MODEL):
    """Returns the total cost in US dollars of a list of responses, rounded to 6 places.

    cost = input_tokens * input_price + output_tokens * output_price
           + cache_read_input_tokens * cache_read_price
    where prices in PRICES are per million tokens.
    """
    raise NotImplementedError("TODO: estimate_cost")
