"""
cortex-codeflow
~~~~~~~~~~~~~~~
AST-driven codeflow analysis engine for LLM agents.

Parses Python repositories using Tree-Sitter to extract:
  - Class and function signatures
  - Cross-file call graphs
  - Import dependency edges
  - Symbol reference topology
  - Control-flow complexity metrics

Quickstart:
    from cortex import CortexParser, CortexMapper, CallGraphBuilder

    parser  = CortexParser()
    result  = parser.parse_file("mymodule.py", open("mymodule.py").read())

    mapper  = CortexMapper("/path/to/repo")
    mapper.full_sync()
    graph   = mapper.build_call_graph()
"""

from cortex.parser import CortexParser, CallGraphBuilder
from cortex.mapper import CortexMapper
from cortex.brain import CortexBrain

__version__ = "0.2.0"
__all__ = [
    "CortexParser",
    "CallGraphBuilder",
    "CortexMapper",
    "CortexBrain",
]
