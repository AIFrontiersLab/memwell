"""QLoRA Memory Lab: governed reference service.

Optimizing Fine-Tuning with QLoRA: Balancing Quality and Memory Efficiency

Public entry points:

* ``build_container`` - wire the full object graph from settings.
* ``run`` - execute a single request and return the outcome as a dict.
"""

from qlora_memory_lab.application.pipeline import run
from qlora_memory_lab.container import build_container
from qlora_memory_lab.version import __version__

__all__ = ["__version__", "build_container", "run"]
