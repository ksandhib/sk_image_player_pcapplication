"""Single-instance IPC via QLocalServer / QLocalSocket for SKI App."""

from __future__ import annotations

import json
from typing import Sequence

from PySide6.QtCore import QObject, Signal
from PySide6.QtNetwork import QLocalServer, QLocalSocket

from ski_app.app_info import IPC_SERVER_NAME


class SingleInstanceBridge(QObject):
    files_received = Signal(list)

    def __init__(self, server_name: str = IPC_SERVER_NAME, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.server_name = server_name
        self._server: QLocalServer | None = None

    def try_send_to_existing(self, paths: Sequence[str], timeout_ms: int = 800) -> bool:
        socket = QLocalSocket()
        socket.connectToServer(self.server_name)
        if not socket.waitForConnected(timeout_ms):
            return False
        payload = json.dumps({"paths": list(paths)}, ensure_ascii=False).encode("utf-8")
        socket.write(payload)
        socket.flush()
        socket.waitForBytesWritten(timeout_ms)
        socket.disconnectFromServer()
        return True

    def start_server(self) -> bool:
        QLocalServer.removeServer(self.server_name)
        self._server = QLocalServer(self)
        self._server.newConnection.connect(self._on_new_connection)
        return self._server.listen(self.server_name)

    def _on_new_connection(self) -> None:
        if self._server is None:
            return
        while self._server.hasPendingConnections():
            client = self._server.nextPendingConnection()
            if client is None:
                continue
            client.readyRead.connect(lambda c=client: self._read_client(c))
            client.disconnected.connect(client.deleteLater)

    def _read_client(self, client: QLocalSocket) -> None:
        raw = bytes(client.readAll()).decode("utf-8", errors="replace")
        try:
            data = json.loads(raw)
            paths = data.get("paths", [])
            if isinstance(paths, list):
                self.files_received.emit([str(p) for p in paths])
        except Exception:
            pass

    def stop(self) -> None:
        if self._server is not None:
            self._server.close()
            self._server = None
