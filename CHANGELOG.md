# Changelog

## 0.1.1 - 2026-12-09

- Docs, example and live tier use the public image ghcr.io/openenv/openenv-echo-env (the PyPI README now shows it).

## 0.1.0

- First version: `Kosa8Provider`, an OpenEnv `ContainerProvider` that boots an OpenEnv environment image as a kosa8 Cloud sandbox (microVM), starts the server from `openenv.yaml` (or `cmd=`) and returns a `base_url` for `EnvClient`, including the `/ws` WebSocket (openenv 0.15).
- Private, token-gated preview by default, reached through a loopback proxy that adds the token; `public=True` returns the preview's `https://` URL directly.
- Every sandbox gets a size (`1x2`), a lifetime (`ttl_s`, default 1 hour), the label `openenv=1`, and never auto-sleeps; `stop_container()`/`close()` delete it, also after a failed start. `egress=` sets its network policy.
- The same provider is proposed upstream as `openenv[kosa8]`.
