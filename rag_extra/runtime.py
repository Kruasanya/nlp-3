"""One active v2 command/request at a time, also across processes."""
from contextlib import contextmanager
import fcntl

from .client import VERSION_ROOT


@contextmanager
def exclusive_run():
    path = VERSION_ROOT / 'results/.run.lock'
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('a') as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise ValueError('Другой запрос версии 2 уже выполняется. Дождитесь его завершения.') from None
        try:
            yield
        finally:
            fcntl.flock(lock, fcntl.LOCK_UN)
