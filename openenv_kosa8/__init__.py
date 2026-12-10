"""openenv-kosa8: run OpenEnv environment servers in kosa8 Cloud microVM sandboxes."""

from ._provider import Kosa8Provider

__version__ = "0.1.1"

__all__ = ["Kosa8Provider", "__version__"]
