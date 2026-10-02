"""
tests/test_parser.py
~~~~~~~~~~~~~~~~~~~~
Unit tests for cortex.parser.CortexParser and cortex.parser.CallGraphBuilder.
"""
import pytest
import sys
import os

# Ensure src/ is on the path when running tests from the repo root
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from cortex.parser import CortexParser, CallGraphBuilder


# ------------------------------------------------------------------
# Fixtures
# ------------------------------------------------------------------

@pytest.fixture
def parser():
    return CortexParser()


SIMPLE_MODULE = """\
\"\"\"A simple module docstring.\"\"\"

import os
from pathlib import Path

class MyClass:
    \"\"\"A sample class.\"\"\"

    def greet(self, name: str) -> str:
        return f"Hello, {name}"

    def farewell(self) -> None:
        pass


def top_level_func(x: int, y: int) -> int:
    \"\"\"Add two numbers.\"\"\"
    return x + y
"""

CALLER_MODULE = """\
from mymodule import MyClass, top_level_func

def run():
    obj = MyClass()
    result = top_level_func(1, 2)
    obj.greet("world")
    return result
"""


# ------------------------------------------------------------------
# Test 1: Basic signature extraction
# ------------------------------------------------------------------

class TestSignatureExtraction:
    def test_module_docstring(self, parser):
        result = parser.parse_file("mymodule.py", SIMPLE_MODULE)
        assert result["d"] == "A simple module docstring."

    def test_class_extraction(self, parser):
        result = parser.parse_file("mymodule.py", SIMPLE_MODULE)
        assert "MyClass" in result["c"]

    def test_class_docstring(self, parser):
        result = parser.parse_file("mymodule.py", SIMPLE_MODULE)
        assert result["c"]["MyClass"]["d"] == "A sample class."

    def test_class_methods(self, parser):
        result = parser.parse_file("mymodule.py", SIMPLE_MODULE)
        methods = result["c"]["MyClass"]["m"]
        method_sigs = [m if isinstance(m, str) else m["s"] for m in methods]
        assert any("greet" in sig for sig in method_sigs)
        assert any("farewell" in sig for sig in method_sigs)

    def test_top_level_function(self, parser):
        result = parser.parse_file("mymodule.py", SIMPLE_MODULE)
        assert "fn" in result
        assert any("top_level_func" in sig for sig in result["fn"])

    def test_function_return_type(self, parser):
        result = parser.parse_file("mymodule.py", SIMPLE_MODULE)
        sigs = result["fn"]
        greet_sigs = [s for s in sigs if "top_level_func" in s]
        assert greet_sigs
        assert "-> int" in greet_sigs[0]


# ------------------------------------------------------------------
# Test 2: Import extraction
# ------------------------------------------------------------------

class TestImportExtraction:
    def test_bare_import(self, parser):
        result = parser.parse_file("mymodule.py", SIMPLE_MODULE)
        assert "imports" in result
        modules = [imp["module"] for imp in result["imports"]]
        assert "os" in modules

    def test_from_import(self, parser):
        result = parser.parse_file("mymodule.py", SIMPLE_MODULE)
        from_imports = [imp for imp in result["imports"] if imp["type"] == "from"]
        assert any(imp["module"] == "pathlib" for imp in from_imports)

    def test_from_import_names(self, parser):
        result = parser.parse_file("caller.py", CALLER_MODULE)
        from_imports = [imp for imp in result.get("imports", []) if imp["type"] == "from"]
        mymodule_imp = next((i for i in from_imports if i["module"] == "mymodule"), None)
        assert mymodule_imp is not None
        assert "MyClass" in mymodule_imp.get("names", [])


# ------------------------------------------------------------------
# Test 3: Call graph extraction
# ------------------------------------------------------------------

class TestCallGraph:
    def test_calls_present(self, parser):
        result = parser.parse_file("caller.py", CALLER_MODULE)
        assert "calls" in result

    def test_calls_include_known_symbols(self, parser):
        result = parser.parse_file("caller.py", CALLER_MODULE)
        calls = result["calls"]
        # MyClass() and top_level_func() should appear
        assert "MyClass" in calls or any("MyClass" in c for c in calls)

    def test_cross_file_call_graph(self, parser):
        """CallGraphBuilder should link caller.py -> mymodule.py via import edges."""
        map_data = {
            "mymodule.py": parser.parse_file("mymodule.py", SIMPLE_MODULE),
            "caller.py": parser.parse_file("caller.py", CALLER_MODULE),
        }
        builder = CallGraphBuilder()
        graph = builder.build(map_data)

        assert "mymodule.py" in graph
        assert "caller.py" in graph

        # caller.py should have outbound edges to mymodule.py
        caller_calls = graph["caller.py"]["calls"]
        assert "mymodule.py" in caller_calls, (
            f"Expected caller.py -> mymodule.py edge. Got: {caller_calls}"
        )

    def test_called_by_reverse_edge(self, parser):
        """mymodule.py.called_by should include caller.py."""
        map_data = {
            "mymodule.py": parser.parse_file("mymodule.py", SIMPLE_MODULE),
            "caller.py": parser.parse_file("caller.py", CALLER_MODULE),
        }
        builder = CallGraphBuilder()
        graph = builder.build(map_data)

        assert "caller.py" in graph["mymodule.py"]["called_by"]

    def test_symbols_exported(self, parser):
        """Each file should report its exported symbols."""
        map_data = {
            "mymodule.py": parser.parse_file("mymodule.py", SIMPLE_MODULE),
        }
        builder = CallGraphBuilder()
        graph = builder.build(map_data)
        symbols = graph["mymodule.py"]["symbols"]
        assert "MyClass" in symbols


# ------------------------------------------------------------------
# Test 4: Control-flow complexity
# ------------------------------------------------------------------

class TestControlFlow:
    CF_CODE = """\
def process(items):
    for item in items:
        if item > 0:
            try:
                result = item * 2
            except ValueError:
                pass
    while False:
        break
"""

    def test_control_flow_counts(self, parser):
        result = parser.parse_file("cf_test.py", self.CF_CODE)
        cf = result.get("cf", {})
        assert cf.get("for", 0) >= 1
        assert cf.get("if", 0) >= 1
        assert cf.get("try", 0) >= 1
        assert cf.get("while", 0) >= 1
