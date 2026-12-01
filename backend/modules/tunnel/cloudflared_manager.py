"""
ACAD Assistant - Cloudflare Tunnel Manager.
Enables local-first offline execution on laptop with on-demand public HTTPS tunneling,
allowing students to access quizzes and attendance portals via mobile cellular data (4G/5G).
"""

import os
import socket
import threading
import logging
from typing import Optional, Dict, Any

logger = logging.getLogger("acad.tunnel")


def _is_serverless_env() -> bool:
    return bool(
        os.environ.get("VERCEL")
        or os.environ.get("VERCEL_ENV")
        or os.environ.get("AWS_LAMBDA_FUNCTION_NAME")
        or (os.environ.get("ACAD_READONLY_FS", "").strip().lower() in ("1", "true", "yes"))
    )


class CloudflaredTunnelManager:
    """Thread-safe manager for Cloudflare TryCloudflare tunnels."""
    _instance = None
    _lock = threading.Lock()

    def __new__(cls):
        with cls._lock:
            if cls._instance is None:
                cls._instance = super().__new__(cls)
                cls._instance._initialized = False
            return cls._instance

    def __init__(self):
        if self._initialized:
            return
        self._initialized = True
        self.public_url: Optional[str] = None
        self.metrics_url: Optional[str] = None
        self.is_active: bool = False
        self._process = None
        self._starting: bool = False
        self._start_error: Optional[str] = None

    def get_local_ip(self) -> str:
        """Determines machine local Wi-Fi / LAN IP address."""
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.connect(("8.8.8.8", 80))
            ip = s.getsockname()[0]
            s.close()
            return ip
        except Exception:
            return "127.0.0.1"

    def get_status(self) -> Dict[str, Any]:
        """Returns live tunnel status and URLs."""
        is_cloud = _is_serverless_env()
        with self._lock:
            return {
                "is_active": self.is_active and bool(self.public_url),
                "is_starting": self._starting,
                "cloud_managed_https": is_cloud,
                "public_url": self.public_url,
                "local_ip": "cloud" if is_cloud else self.get_local_ip(),
                "local_url": "" if is_cloud else f"http://{self.get_local_ip()}:8000",
                "error": self._start_error
            }

    def start_tunnel(self, port: int = 8000, timeout: float = 30.0) -> Dict[str, Any]:
        """
        Launches Cloudflare quick tunnel to expose port 8000 over a free,
        secure, public HTTPS URL (*.trycloudflare.com).
        """
        if _is_serverless_env():
            with self._lock:
                self._start_error = "Cloudflare Tunnel hanya untuk mode server lokal; deployment cloud sudah menyediakan HTTPS otomatis."
            return self.get_status()
        with self._lock:
            if self.is_active and self.public_url:
                return self.get_status()

            if self._starting:
                return self.get_status()

            self._starting = True
            self._start_error = None

        def _worker():
            try:
                from pycloudflared import try_cloudflare
                logger.info(f"Menginisialisasi Cloudflare Tunnel pada port {port}...")
                urls = try_cloudflare(port=port, verbose=False)
                with self._lock:
                    self.public_url = urls.tunnel
                    self.metrics_url = urls.metrics
                    self._process = urls.process
                    self.is_active = True
                    self._starting = False
                    self._start_error = None
                logger.info(f"Cloudflare Tunnel Berhasil Aktif: {self.public_url}")
            except Exception as e:
                with self._lock:
                    self.is_active = False
                    self.public_url = None
                    self._process = None
                    self._starting = False
                    self._start_error = str(e)
                logger.error(f"Gagal memulai Cloudflare Tunnel: {e}")

        t = threading.Thread(target=_worker, daemon=True)
        t.start()

        # Wait up to timeout for initial startup
        import time
        start_time = time.time()
        while time.time() - start_time < timeout:
            with self._lock:
                if self.is_active and self.public_url:
                    break
                if self._start_error or not self._starting:
                    break
            time.sleep(0.5)

        return self.get_status()

    def stop_tunnel(self) -> Dict[str, Any]:
        """Terminates active Cloudflare Tunnel and closes public internet ingress."""
        with self._lock:
            if self._process:
                try:
                    self._process.terminate()
                    self._process.wait(timeout=3)
                except Exception as e:
                    logger.warning(f"Error terminating tunnel process: {e}")
                    try:
                        self._process.kill()
                    except Exception:
                        pass
                self._process = None

            self.public_url = None
            self.metrics_url = None
            self.is_active = False
            self._starting = False
            self._start_error = None

        logger.info("Cloudflare Tunnel berhasil dimatikan. Sistem kembali offline murni.")
        return self.get_status()


tunnel_manager = CloudflaredTunnelManager()

