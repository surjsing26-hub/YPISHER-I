"""Public tunneling is intentionally unavailable in this local-only lab."""


class CloudflareTunnel:
    def status(self):
        return {
            "available": False,
            "running": False,
            "message": "Public tunnels are disabled. This demo binds to 127.0.0.1 only.",
        }

    def start(self):
        raise RuntimeError("Public tunneling is disabled to keep consent demos local-only.")

    def stop(self):
        return False
