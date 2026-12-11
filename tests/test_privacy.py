"""Redaction: Duo codes, passwords and SJSU IDs never reach the model, a ticket, or a log."""

import pytest

from techassist.privacy import redact


@pytest.mark.parametrize(
    ("text", "expected", "kinds"),
    [
        # 6-digit Duo passcodes
        ("My Duo code is 123456 but it fails", "My Duo code is [Duo code removed] but it fails",
         ["Duo code"]),
        ("tried 123 456 twice", "tried [Duo code removed] twice", ["Duo code"]),
        ("code:654321.", "code:[Duo code removed].", ["Duo code"]),
        # Passwords stated in the message
        ("my password is hunter2 and it won't work", "my password is [password removed] and it won't work",
         ["password"]),
        ("Password: 'correct horse battery'", "Password: [password removed]", ["password"]),
        ('my pw="Sp@rtan!2026" ok', "my pw=[password removed] ok", ["password"]),
        ("my passcode was 4471abc", "my passcode was [password removed]", ["password"]),
        ("my password is Sp4rtan!", "my password is [password removed]", ["password"]),
        ("password is hunter2.", "password is [password removed]", ["password"]),
        # 9-digit SJSU IDs
        ("my SJSU ID is 012345678", "my SJSU ID is [SJSU ID removed]", ["SJSU ID"]),
        ("ID 012-345-678 locked", "ID [SJSU ID removed] locked", ["SJSU ID"]),
        ("ID 012 345 678 locked", "ID [SJSU ID removed] locked", ["SJSU ID"]),
    ],
)
def test_redacts(text, expected, kinds):
    result = redact(text)
    assert result.text == expected
    assert result.kinds == kinds


@pytest.mark.parametrize(
    "text",
    [
        "Call the Service Desk at (408) 924-1530",
        "It broke in 2026 after the update",
        "Ticket #14 is still open",
        "Error code 1234567 shows up",  # 7 digits: not a Duo code or an ID
        "Account 12345678",  # 8 digits
        "Phone 4089241530",  # 10 digits
        "I forgot my password and can't sign in",  # mentions a password, states none
        "What is the password policy?",
        "Room 101, building 3",
        # Describing a password is not stating one
        "my password is not working",
        "My password is expired",
        "my password is wrong and Duo is fine",
        "the password was reset yesterday",
    ],
)
def test_leaves_ordinary_text_alone(text):
    result = redact(text)
    assert result.text == text
    assert result.kinds == []


def test_several_kinds_reported_once_each_in_a_fixed_order():
    result = redact("ID 012345678, code 111222 then 333444, my password is pa55word")
    assert "012345678" not in result.text
    assert "111222" not in result.text and "333444" not in result.text
    assert "pa55word" not in result.text
    assert result.kinds == ["password", "SJSU ID", "Duo code"]


def test_empty_and_none_are_safe():
    assert redact("").text == ""
    assert redact(None).text == ""
    assert redact(None).kinds == []


@pytest.mark.parametrize(
    "text",
    [
        "my password is hunter2",
        "Password: 'correct horse battery'",
        "code 123 456 and ID 012-345-678",
        "my pw=abc, passcode was 99xx",
    ],
)
def test_redacting_twice_changes_nothing(text):
    once = redact(text)
    twice = redact(once.text)
    assert twice.text == once.text
    assert twice.kinds == []
