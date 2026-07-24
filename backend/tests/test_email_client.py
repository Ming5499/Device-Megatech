import smtplib

from app.core import email_client
from app.core.config import settings


def test_is_configured_false_when_smtp_host_and_from_empty(monkeypatch):
    monkeypatch.setattr(settings, "smtp_host", "")
    monkeypatch.setattr(settings, "smtp_from", "")

    assert email_client.is_configured() is False


def test_is_configured_true_when_smtp_host_and_from_set(monkeypatch):
    monkeypatch.setattr(settings, "smtp_host", "smtp.example.com")
    monkeypatch.setattr(settings, "smtp_from", "noreply@fuwa.com.vn")

    assert email_client.is_configured() is True


def test_send_email_returns_false_when_smtp_connection_raises(monkeypatch):
    monkeypatch.setattr(settings, "smtp_host", "smtp.example.com")
    monkeypatch.setattr(settings, "smtp_port", 587)
    monkeypatch.setattr(settings, "smtp_from", "noreply@fuwa.com.vn")

    def raise_connect(*args, **kwargs):
        raise OSError("Connection refused")

    monkeypatch.setattr(smtplib, "SMTP", raise_connect)

    result = email_client.send_email("target@company.com", "Subject", "Body")

    assert result is False


def test_send_email_succeeds_and_sends_correct_message(monkeypatch):
    monkeypatch.setattr(settings, "smtp_host", "smtp.example.com")
    monkeypatch.setattr(settings, "smtp_port", 587)
    monkeypatch.setattr(settings, "smtp_from", "noreply@fuwa.com.vn")
    monkeypatch.setattr(settings, "smtp_user", "user")
    monkeypatch.setattr(settings, "smtp_password", "pass")
    monkeypatch.setattr(settings, "smtp_use_tls", True)

    sent = []

    class FakeSMTP:
        def __init__(self, host, port, timeout=None):
            assert host == "smtp.example.com"
            assert port == 587
            assert timeout == 10

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def starttls(self):
            pass

        def login(self, user, password):
            assert user == "user"
            assert password == "pass"

        def send_message(self, message):
            sent.append(message)

    monkeypatch.setattr(smtplib, "SMTP", FakeSMTP)

    result = email_client.send_email("target@company.com", "Mật khẩu tạm thời - Fuwa AMS", "Mật khẩu tạm: Xk9#mQ2p")

    assert result is True
    assert len(sent) == 1
    assert sent[0]["To"] == "target@company.com"
    assert sent[0]["From"] == "noreply@fuwa.com.vn"
    assert sent[0]["Subject"] == "Mật khẩu tạm thời - Fuwa AMS"
    assert sent[0].get_content().strip() == "Mật khẩu tạm: Xk9#mQ2p"


def test_send_email_returns_false_when_subject_contains_invalid_header_characters(monkeypatch):
    monkeypatch.setattr(settings, "smtp_host", "smtp.example.com")
    monkeypatch.setattr(settings, "smtp_from", "noreply@fuwa.com.vn")

    result = email_client.send_email("target@company.com", "Subject\nX-Injected: evil", "Body")

    assert result is False
