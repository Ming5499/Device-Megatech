from app.services.zk_tcp_client import trigger_enrollment, delete_user


class FakeUser:
    def __init__(self, uid, user_id):
        self.uid = uid
        self.user_id = user_id


class FakeZK:
    def __init__(self, users=None, raise_on_connect=None, raise_on_action=None):
        self._users = users or []
        self._raise_on_connect = raise_on_connect
        self._raise_on_action = raise_on_action
        self.disconnected = False
        self.enrolled = None
        self.deleted_uid = None

    def connect(self):
        if self._raise_on_connect:
            raise self._raise_on_connect

    def get_users(self):
        return self._users

    def enroll_user(self, uid, temp_id, user_id):
        if self._raise_on_action:
            raise self._raise_on_action
        self.enrolled = (uid, temp_id, user_id)

    def delete_user(self, uid):
        if self._raise_on_action:
            raise self._raise_on_action
        self.deleted_uid = uid

    def disconnect(self):
        self.disconnected = True


def test_trigger_enrollment_success_finds_uid_and_enrolls():
    fake = FakeZK(users=[FakeUser(uid=1, user_id="admin"), FakeUser(uid=7, user_id="003")])
    result = trigger_enrollment(
        "192.168.1.1", 4370, 123456, "003", "fingerprint", zk_factory=lambda ip, port, key: fake
    )
    assert result.ok is True
    assert result.error is None
    assert fake.enrolled == (7, 0, "003")
    assert fake.disconnected is True


def test_trigger_enrollment_unknown_pin_returns_error():
    fake = FakeZK(users=[FakeUser(uid=1, user_id="admin")])
    result = trigger_enrollment(
        "192.168.1.1", 4370, 123456, "999", "fingerprint", zk_factory=lambda ip, port, key: fake
    )
    assert result.ok is False
    assert "chưa có trên thiết bị" in result.error
    assert fake.disconnected is True


def test_trigger_enrollment_connection_error_returns_error():
    fake = FakeZK(raise_on_connect=ConnectionRefusedError())
    result = trigger_enrollment(
        "192.168.1.1", 4370, 123456, "003", "fingerprint", zk_factory=lambda ip, port, key: fake
    )
    assert result.ok is False
    assert "Không kết nối" in result.error


def test_trigger_enrollment_invalid_biometric_type_returns_error():
    fake = FakeZK(users=[FakeUser(uid=7, user_id="003")])
    result = trigger_enrollment(
        "192.168.1.1", 4370, 123456, "003", "card", zk_factory=lambda ip, port, key: fake
    )
    assert result.ok is False
    assert "không hỗ trợ" in result.error


def test_delete_user_success_finds_uid_and_deletes():
    fake = FakeZK(users=[FakeUser(uid=7, user_id="003")])
    result = delete_user("192.168.1.1", 4370, 123456, "003", zk_factory=lambda ip, port, key: fake)
    assert result.ok is True
    assert fake.deleted_uid == 7
    assert fake.disconnected is True


def test_delete_user_unknown_pin_returns_error():
    fake = FakeZK(users=[])
    result = delete_user("192.168.1.1", 4370, 123456, "003", zk_factory=lambda ip, port, key: fake)
    assert result.ok is False
    assert "chưa có trên thiết bị" in result.error
