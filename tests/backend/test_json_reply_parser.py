import pytest

from llm.json_reply_parser import JsonReplyParser, ReplyFormatError


def test_parses_json_tagged_fence():
    parser = JsonReplyParser()

    assert parser.parse('```json\n[{"a":1}]\n```') == [{"a": 1}]


def test_parses_bare_fence():
    parser = JsonReplyParser()

    assert parser.parse('```\n{"a":1}\n```') == {"a": 1}


def test_parses_plain_json():
    parser = JsonReplyParser()

    assert parser.parse('{"a":1}') == {"a": 1}


def test_parses_with_surrounding_whitespace():
    parser = JsonReplyParser()

    assert parser.parse(' [1] ') == [1]


@pytest.mark.parametrize(
    ("text", "preview"),
    [("", "''"), ("hello", "hello"), ("```json\n{bad\n```", "{bad")],
)
def test_invalid_reply_raises_reply_format_error(text: str, preview: str):
    parser = JsonReplyParser()

    with pytest.raises(ReplyFormatError) as excinfo:
        parser.parse(text)

    assert preview in str(excinfo.value)
    assert "not valid JSON" in str(excinfo.value)
