from rq import Queue

from app.jobs.queue import get_queue


def test_get_queue_returns_rq_queue_named_default():
    queue = get_queue()
    assert isinstance(queue, Queue)
    assert queue.name == "default"


def test_get_queue_is_a_singleton():
    assert get_queue() is get_queue()
