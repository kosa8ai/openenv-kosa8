"""Live tier: a real OpenEnv echo environment on kosa8 Cloud. Skipped unless KOSA8_API_KEY is set.

For a private (token-gated) preview and a public one, it checks that the
preview answers the ``/ws`` upgrade with ``101`` (and refuses it, and
``/health``, without the token when private), that ``reset()`` and ``step()``
complete over ``EnvClient``'s WebSocket, that the cloud metadata endpoint is
not reachable from the sandbox (nor the internet, under
``egress={"internet": False}``), and that the sandbox is gone afterwards.

Every sandbox gets a 15 minute lifetime and a label.
"""

from __future__ import annotations

import asyncio
import json
import os

import pytest
import requests

pytestmark = pytest.mark.kosa8_live

_IMAGE = os.environ.get("OPENENV_KOSA8_IMAGE", "registry.hf.space/openenv-echo-env:latest")
_METADATA_PROBE = (
    'python -c "import urllib.request as u\n'
    "try:\n"
    "    u.urlopen('http://169.254.169.254/latest/meta-data/', timeout=5)\n"
    "    print('METADATA_REACHABLE')\n"
    "except Exception as e:\n"
    "    print('METADATA_DENIED', type(e).__name__)\""
)


_INTERNET_PROBE = (
    'python -c "import urllib.request as u\n'
    "try:\n"
    "    u.urlopen('https://pypi.org/simple/', timeout=5)\n"
    "    print('INTERNET_REACHABLE')\n"
    "except Exception as e:\n"
    "    print('INTERNET_DENIED', type(e).__name__)\""
)


async def _ws_status(url: str, headers: dict[str, str]) -> int:
    from websockets.asyncio.client import connect
    from websockets.exceptions import InvalidStatus

    try:
        async with connect(url, additional_headers=headers) as ws:
            await ws.send(json.dumps({"type": "reset", "data": {}}))
            reply = json.loads(await ws.recv())
            assert reply["type"] == "observation", reply
            return ws.response.status_code
    except InvalidStatus as exc:
        return exc.response.status_code


def _assert_metadata_denied(provider) -> None:
    out = provider._adapter.exec(provider._sandbox, _METADATA_PROBE, timeout_s=30)
    assert "METADATA_DENIED" in out, out


def _assert_deleted(sandbox_id: str) -> None:
    import kosa8

    try:
        box = kosa8.Cloud().sandboxes.get(sandbox_id)
    except kosa8.Kosa8NotFoundError:
        return
    assert box.state in ("deleted", "deleting"), box.state


@pytest.mark.parametrize("public", [False, True], ids=["private", "public"])
def test_kosa8_round_trip(public: bool) -> None:
    from openenv.core.env_server.mcp_types import CallToolAction
    from openenv.core.mcp_client import MCPToolClient

    from openenv_kosa8 import Kosa8Provider

    provider = Kosa8Provider(
        image=_IMAGE,
        ttl_s=900,
        public=public,
        # The private case also runs under default-deny egress.
        egress=None if public else {"internet": False},
        labels={"purpose": "openenv-kosa8-tests"},
    )
    sandbox_id = None
    try:
        # The echo client is an MCP client, which takes a base_url, so the provider
        # is started first and handed to the client, which stops it on close.
        base_url = provider.start_container()
        sandbox_id = provider.sandbox_id
        assert sandbox_id is not None
        provider.wait_for_ready(base_url, timeout_s=180)
        with MCPToolClient(base_url=base_url, provider=provider).sync() as env:
            reset = env.reset()
            assert reset.done is False
            step = env.step(CallToolAction(tool_name="echo_message", arguments={"message": "hello kosa8"}))
            assert "hello kosa8" in json.dumps(step.observation.model_dump(), default=str)
            assert env.call_tool("echo_with_length", message="four") == {
                "message": "four",
                "length": 4,
            }

            if public:
                assert base_url.startswith("https://")
                upstream, headers = base_url, {}
            else:
                assert base_url.startswith("http://127.0.0.1:")
                proxy = provider._proxy
                upstream = f"https://{proxy._host}"
                headers = dict(proxy._headers)
                # Without the token the private preview refuses HTTP and /ws.
                assert requests.get(f"{upstream}/health", timeout=10).status_code == 401
                assert asyncio.run(_ws_status(f"wss://{proxy._host}/ws", {})) == 401
                # The loopback proxy relays the upgrade.
                assert asyncio.run(_ws_status(f"ws://{base_url[7:]}/ws", {})) == 101

            ws_url = "wss://" + upstream[len("https://") :] + "/ws"
            assert asyncio.run(_ws_status(ws_url, headers)) == 101
            _assert_metadata_denied(provider)
            if not public:
                out = provider._adapter.exec(provider._sandbox, _INTERNET_PROBE, timeout_s=30)
                assert "INTERNET_DENIED" in out, out
    finally:
        provider.close()
    _assert_deleted(sandbox_id)
