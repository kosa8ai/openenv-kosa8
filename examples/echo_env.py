"""Run OpenEnv's echo environment in a kosa8 Cloud sandbox and call it.

pip install openenv-kosa8
export KOSA8_API_KEY=k8_...   # or: kosa8 login
python examples/echo_env.py
"""

from openenv.core.mcp_client import MCPToolClient

from openenv_kosa8 import Kosa8Provider


def main() -> None:
    provider = Kosa8Provider(
        image="registry.hf.space/openenv-echo-env:latest",
        ttl_s=900,
        egress={"internet": False},  # default-deny: the echo server needs no network
    )
    base_url = provider.start_container()
    provider.wait_for_ready(base_url, timeout_s=180)
    # The client stops the provider, deleting the sandbox, when the block ends.
    with MCPToolClient(base_url=base_url, provider=provider).sync() as env:
        env.reset()
        print("tools:", [t.name for t in env.list_tools()])
        print("echo_message ->", env.call_tool("echo_message", message="Hello from kosa8!"))


if __name__ == "__main__":
    main()
