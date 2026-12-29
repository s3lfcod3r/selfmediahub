"""Regressionstests fuer den Proxy-Fehler bei aendernden Anfragen."""
import os
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

from app import main as main_module


class ProxyStartTests(unittest.TestCase):
    def test_uvicorn_does_not_rewrite_client_before_app(self):
        with patch.object(main_module.config, "TRUSTED_PROXIES", {"127.0.0.1"}):
            with patch("uvicorn.run") as run:
                main_module.main()
        self.assertIs(run.call_args.kwargs["proxy_headers"], False)

    def test_origin_check_runs_before_proxy_headers(self):
        root = Path(__file__).resolve().parents[1]
        env = os.environ.copy()
        env["SMH_TRUSTED_PROXIES"] = "127.0.0.1"
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        env["PYTHONPATH"] = os.pathsep.join(
            filter(None, (str(root), env.get("PYTHONPATH")))
        )
        code = (
            "from app.main import app\n"
            "names = [item.cls.__name__ for item in app.user_middleware]\n"
            "assert names.index('SecurityMiddleware') < "
            "names.index('ProxyHeadersMiddleware') < names.index('AuthMiddleware'), names\n"
        )
        result = subprocess.run(
            [sys.executable, "-c", code], cwd=root, env=env,
            capture_output=True, text=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr or result.stdout)


if __name__ == "__main__":
    unittest.main()
