import math
from socket import socket, AF_INET, SOCK_STREAM


class AmmeterError(Exception):
    """A reading could not be obtained from an ammeter."""


def read_current(port: int, command: bytes, timeout: float = 2.0) -> float:
    """
    Request one measurement and return it in amperes.
    Raises AmmeterError if the ammeter is unreachable or its reply is not a valid number.
    """
    try:
        with socket(AF_INET, SOCK_STREAM) as s:
            s.connect(('localhost', port))
            # Set after connecting: on Windows, connecting with a timeout takes up to ~25 ms longer,
            # which disturbs the sampling. A local connection is accepted or refused by the OS itself.
            s.settimeout(timeout)
            s.sendall(command)
            # The ammeter closes the connection after replying, so read until the end.
            reply = b''
            while chunk := s.recv(1024):
                reply += chunk
    except OSError as error:
        raise AmmeterError(f"Communication with port {port} failed: {error}") from error

    if not reply:
        raise AmmeterError(f"Port {port} sent no data for command {command!r}")
    try:
        current = float(reply)
    except ValueError as error:
        raise AmmeterError(f"Port {port} sent a non-numeric reply: {reply!r}") from error
    if not math.isfinite(current):
        raise AmmeterError(f"Port {port} sent a non-finite value: {reply!r}")
    return current


def request_current_from_ammeter(port: int, command: bytes):
    with socket(AF_INET, SOCK_STREAM) as s:
        s.connect(('localhost', port))
        s.sendall(command)
        data = s.recv(1024)
        if data:
            print(f"Received current measurement from port {port}: {data.decode('utf-8')} A")
        else:
            print("No data received.")

