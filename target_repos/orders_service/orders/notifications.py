"""Warehouse notifications over TCP."""
import socket

WAREHOUSE_HOST = "127.0.0.1"
WAREHOUSE_PORT = 1  # nothing listens here in the demo environment


def notify_warehouse(order_id, host=WAREHOUSE_HOST, port=WAREHOUSE_PORT):
    with socket.create_connection((host, port), timeout=0.5) as conn:
        conn.sendall(f"NEW_ORDER {order_id}\n".encode())
    return True
