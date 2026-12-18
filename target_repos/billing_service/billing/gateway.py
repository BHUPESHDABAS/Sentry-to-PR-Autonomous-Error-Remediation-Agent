"""Payment gateway client."""
import socket

GATEWAY = ("127.0.0.1", 9)  # discard port; closed in the demo environment


def charge(amount_cents, token, addr=GATEWAY):
    with socket.create_connection(addr, timeout=0.5) as conn:
        conn.sendall(f"CHARGE {token} {amount_cents}\n".encode())
        return conn.recv(64).decode()
