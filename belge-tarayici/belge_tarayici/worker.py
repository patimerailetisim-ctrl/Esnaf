"""Uzun işleri arayüzü dondurmadan arka planda çalıştırır.

Tk iş parçacığı güvenli değildir: iş parçacığı yalnızca kuyruğa yazar, bütün
geri çağrılar Tk ana döngüsünde çalışır.
"""

from __future__ import annotations

import queue
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor

POLL_MS = 25


class Worker:
    """Aynı anda tek iş çalıştırır; ``busy`` iken yeni iş kabul etmez."""

    def __init__(self, widget):
        self._widget = widget
        self._queue: queue.SimpleQueue = queue.SimpleQueue()
        self._pool = ThreadPoolExecutor(1, "tarama")
        self._closed = False
        self.busy = False
        self._after_id = widget.after(POLL_MS, self._poll)

    def run(self, task: Callable[[], object], done: Callable, failed: Callable) -> None:
        if self.busy:
            raise RuntimeError("Önceki iş sürüyor.")
        self.busy = True

        def work():
            try:
                result = task()
            except BaseException as exc:  # iş parçacığında hiçbir hata kaybolmasın
                self._queue.put((self._finish, (failed, exc)))
            else:
                self._queue.put((self._finish, (done, result)))

        self._pool.submit(work)

    def report(self, callback: Callable, *args) -> None:
        """İş parçacığından arayüze güvenli ara bildirim."""
        self._queue.put((callback, args))

    def _finish(self, callback: Callable, value) -> None:
        self.busy = False
        callback(value)

    def _poll(self) -> None:
        if self._closed:
            return
        # Geri çağrı iletişim kutusu açıp iç döngü başlatsa da yoklama sürsün.
        self._after_id = self._widget.after(POLL_MS, self._poll)
        while not self._closed:
            try:
                callback, args = self._queue.get_nowait()
            except queue.Empty:
                break
            callback(*args)

    def close(self) -> None:
        self._closed = True
        self._widget.after_cancel(self._after_id)
        self._pool.shutdown(wait=True, cancel_futures=True)
