"""Uzun işleri arayüzü dondurmadan arka planda çalıştırır.

Tk iş parçacığı güvenli değildir: iş parçacığı yalnızca kuyruğa yazar, bütün
geri çağrılar Tk ana döngüsünde çalışır.
"""

from __future__ import annotations

import logging
import queue
import threading
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor

log = logging.getLogger(__name__)
POLL_MS = 25


class Job:
    """Çalışan işin iptal ve ilerleme kolu."""

    def __init__(self, post: Callable):
        self._post = post
        self._cancel = threading.Event()

    def cancel(self) -> None:
        self._cancel.set()

    def is_cancelled(self) -> bool:
        return self._cancel.is_set()

    def report(self, callback: Callable, *args) -> None:
        """İş parçacığından arayüze güvenli ara bildirim."""
        self._post(callback, args)


class Worker:
    def __init__(self, widget):
        self._widget = widget
        self._queue: queue.SimpleQueue = queue.SimpleQueue()
        # Önizleme ayrı hatta: uzun bir PDF kaydı düzenlemeyi bekletmez.
        self._pools = {
            "batch": ThreadPoolExecutor(1, "batch"),
            "preview": ThreadPoolExecutor(1, "preview"),
        }
        self._jobs: set[Job] = set()
        self._closed = False
        self._after_id = widget.after(POLL_MS, self._poll)

    def submit(self, task: Callable[[Job], object], done: Callable, failed: Callable, lane: str = "batch") -> Job:
        """``task(job)`` sonucunu ``done``, istisnasını ``failed`` geri çağrısına verir."""
        job = Job(lambda callback, args: self._queue.put((callback, args)))
        self._jobs.add(job)

        def run():
            try:
                result = task(job)
            except BaseException as exc:  # iş parçacığında hiçbir hata kaybolmasın
                log.debug("Arka plan işi başarısız", exc_info=True)
                self._queue.put((self._finish, (job, failed, exc)))
            else:
                self._queue.put((self._finish, (job, done, result)))

        self._pools[lane].submit(run)
        return job

    def _finish(self, job: Job, callback: Callable, value) -> None:
        self._jobs.discard(job)
        callback(value)

    def _poll(self) -> None:
        if self._closed:
            return
        # Bir geri çağrı iletişim kutusu açıp iç döngü başlatsa da yoklama sürsün.
        self._after_id = self._widget.after(POLL_MS, self._poll)
        while not self._closed:
            try:
                callback, args = self._queue.get_nowait()
            except queue.Empty:
                break
            callback(*args)

    def close(self) -> None:
        """Bekleyen işleri iptal eder ve çalışanın bitmesini bekler."""
        self._closed = True
        self._widget.after_cancel(self._after_id)
        for job in self._jobs:
            job.cancel()
        for pool in self._pools.values():
            pool.shutdown(wait=True, cancel_futures=True)
