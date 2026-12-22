from app.main import live_failure_message


def test_quota_message():
    assert "quota" in live_failure_message(Exception("1011 quota exceeded")).lower()


def test_auth_message_does_not_expose_provider_details():
    class AuthError(Exception):
        code = 403
    message = live_failure_message(AuthError("private detail"))
    assert "API key" in message
    assert "private detail" not in message


def test_missing_model_message():
    class MissingError(Exception):
        code = 404
    assert "model" in live_failure_message(MissingError()).lower()
