"""
cortex.parser
~~~~~~~~~~~~~
AST-driven codeflow parser powered by Tree-Sitter.

Extracts:
  - Class and function signatures (with docstrings)
  - Outbound function call sites
  - Import edges (for cross-file symbol resolution)
  - Control-flow branch counts (if/for/while/try)

All data is keyed with minimal single-char keys for token-dense LLM context.
"""
import tree_sitter
import tree_sitter_python
from typing import Dict, List, Any, Optional, Tuple


class CortexParser:
    """
    Tree-Sitter powered AST parser for Python source files.

    Produces a compact structural map of each file suitable for feeding
    to an LLM as dense context without brute-force full-file ingestion.
    """

    def __init__(self):
        self.language = tree_sitter.Language(tree_sitter_python.language())
        self.parser = tree_sitter.Parser(self.language)

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def parse_file(self, file_path: str, content: str) -> Dict[str, Any]:
        """
        Parse a Python file and return a micro-optimised structural map.

        Keys:
          f        - relative file path
          d        - module-level docstring (optional)
          c        - dict of class_name -> class_data
          fn       - list of top-level function signatures
          imports  - list of raw import statement strings
          calls    - list of unique outbound call names (deduped)
          cf       - control-flow branch count {if, for, while, try}
        """
        tree = self.parser.parse(bytes(content, "utf8"))
        root = tree.root_node

        result: Dict[str, Any] = {"f": file_path}

        # Module docstring
        doc = self._get_docstring(root)
        if doc:
            result["d"] = doc

        # Structural map
        classes: Dict[str, Any] = {}
        functions: List[str] = []
        for child in root.children:
            if child.type == "class_definition":
                info = self._handle_class(child)
                classes[info["name"]] = info["data"]
            elif child.type == "function_definition":
                functions.append(self._get_function_signature(child))

        if classes:
            result["c"] = classes
        if functions:
            result["fn"] = functions

        # Call graph edges
        calls = self._extract_calls(root)
        if calls:
            result["calls"] = sorted(set(calls))

        # Import edges
        imports = self._extract_imports(root)
        if imports:
            result["imports"] = imports

        # Control-flow complexity
        cf = self._count_control_flow(root)
        if any(cf.values()):
            result["cf"] = {k: v for k, v in cf.items() if v > 0}

        return result

    # ------------------------------------------------------------------
    # Call Graph Extraction
    # ------------------------------------------------------------------

    def _extract_calls(self, node: tree_sitter.Node) -> List[str]:
        """
        Recursively walk the AST and collect all call expression targets.

        Handles:
          - Simple calls:          foo()
          - Attribute calls:       obj.method()
          - Chained calls:         a.b.c()
          - Nested call args:      foo(bar())
        """
        calls: List[str] = []
        self._collect_calls(node, calls)
        return calls

    def _collect_calls(self, node: tree_sitter.Node, acc: List[str]) -> None:
        if node.type == "call":
            func_node = node.child_by_field_name("function")
            if func_node:
                name = self._resolve_call_name(func_node)
                if name:
                    acc.append(name)
        for child in node.children:
            self._collect_calls(child, acc)

    def _resolve_call_name(self, node: tree_sitter.Node) -> Optional[str]:
        """
        Resolve the textual name of a call target from AST nodes.

        Returns the full dotted name (e.g. 'os.path.join', 'self.mapper.full_sync').
        """
        if node.type == "identifier":
            return node.text.decode("utf8")
        if node.type == "attribute":
            obj = node.child_by_field_name("object")
            attr = node.child_by_field_name("attribute")
            if obj and attr:
                obj_name = self._resolve_call_name(obj)
                attr_name = attr.text.decode("utf8")
                if obj_name:
                    return f"{obj_name}.{attr_name}"
        return None

    # ------------------------------------------------------------------
    # Import Extraction
    # ------------------------------------------------------------------

    def _extract_imports(self, node: tree_sitter.Node) -> List[Dict[str, str]]:
        """
        Extract import statements from the top-level of the module.

        Returns a list of dicts:
          {"type": "import",      "module": "os"}
          {"type": "from",        "module": "cortex.parser", "names": ["CortexParser"]}
        """
        imports: List[Dict[str, str]] = []
        for child in node.children:
            if child.type == "import_statement":
                for name_node in child.children:
                    if name_node.type in ("dotted_name", "aliased_import"):
                        module = name_node.text.decode("utf8").split(" as ")[0].strip()
                        imports.append({"type": "import", "module": module})
            elif child.type == "import_from_statement":
                # from X import Y, Z
                module_node = child.child_by_field_name("module_name")
                module = module_node.text.decode("utf8") if module_node else "?"
                names: List[str] = []
                for name_node in child.children:
                    if name_node.type in ("dotted_name", "aliased_import", "identifier"):
                        if name_node != module_node:
                            raw = name_node.text.decode("utf8").split(" as ")[0].strip()
                            if raw not in ("import", "from", "*"):
                                names.append(raw)
                entry: Dict[str, str] = {"type": "from", "module": module}
                if names:
                    entry["names"] = names  # type: ignore[assignment]
                imports.append(entry)
        return imports

    # ------------------------------------------------------------------
    # Control-Flow Complexity
    # ------------------------------------------------------------------

    def _count_control_flow(self, node: tree_sitter.Node) -> Dict[str, int]:
        """Count branching constructs to give LLM a complexity signal."""
        counts: Dict[str, int] = {"if": 0, "for": 0, "while": 0, "try": 0}
        self._walk_cf(node, counts)
        return counts

    def _walk_cf(self, node: tree_sitter.Node, counts: Dict[str, int]) -> None:
        mapping = {
            "if_statement": "if",
            "for_statement": "for",
            "while_statement": "while",
            "try_statement": "try",
        }
        if node.type in mapping:
            counts[mapping[node.type]] += 1
        for child in node.children:
            self._walk_cf(child, counts)

    # ------------------------------------------------------------------
    # Structural Helpers
    # ------------------------------------------------------------------

    def _get_docstring(self, node: tree_sitter.Node) -> Optional[str]:
        """Extract the docstring from a module, class, or function node.

        Handles both tree-sitter <=0.25 (expression_statement has a named
        'value' field) and 0.26+ (string is a direct child of the statement).
        Also handles class/function bodies where the docstring lives inside
        a 'block' child, even when the parent node has non-preamble children
        appearing before the block (e.g. 'class', 'name', ':' tokens).
        """
        # For class_definition and function_definition, the body is
        # always in a named 'body' field — go there directly.
        body = node.child_by_field_name("body")
        if body is not None:
            return self._get_docstring(body)

        # For module and block nodes, scan children linearly
        for child in node.children:
            if child.type == "block":
                return self._get_docstring(child)
            if child.type == "expression_statement":
                # Try field name first (tree-sitter <=0.25)
                string_node = child.child_by_field_name("value")
                # Fallback: direct child scan (tree-sitter 0.26+)
                if string_node is None or string_node.type != "string":
                    for sub in child.children:
                        if sub.type == "string":
                            string_node = sub
                            break
                if string_node and string_node.type == "string":
                    text = string_node.text.decode("utf8")
                    if text.startswith('"""') or text.startswith("'''"):
                        return text[3:-3].strip()
                    if text.startswith('"') or text.startswith("'"):
                        return text[1:-1].strip()
                # If the first real statement isn't a string, no docstring
                break
            if child.type not in ("comment", "decorator", "newline", "indent"):
                # Stop scanning if we hit a non-preamble node
                break
        return None

    def _handle_class(self, node: tree_sitter.Node) -> Dict[str, Any]:
        name_node = node.child_by_field_name("name")
        name = name_node.text.decode("utf8") if name_node else "Unknown"

        data: Dict[str, Any] = {}
        doc = self._get_docstring(node)
        if doc:
            data["d"] = doc

        # Base classes
        bases: List[str] = []
        args_node = node.child_by_field_name("superclasses")
        if args_node:
            for b in args_node.children:
                if b.type not in ("(", ")", ","):
                    bases.append(b.text.decode("utf8"))
        if bases:
            data["bases"] = bases

        # Methods
        methods: List[Any] = []
        body = node.child_by_field_name("body")
        if body:
            for child in body.children:
                if child.type == "function_definition":
                    method_doc = self._get_docstring(child)
                    sig = self._get_function_signature(child)
                    if method_doc and any(
                        kw in method_doc for kw in ("Raises:", "Returns:", "constraints", "Args:")
                    ):
                        methods.append({"s": sig, "d": method_doc})
                    else:
                        methods.append(sig)

        if methods:
            data["m"] = methods

        return {"name": name, "data": data}

    def _get_function_signature(self, node: tree_sitter.Node) -> str:
        name_node = node.child_by_field_name("name")
        params_node = node.child_by_field_name("parameters")
        ret_node = node.child_by_field_name("return_type")

        name = name_node.text.decode("utf8") if name_node else "func"
        params = params_node.text.decode("utf8") if params_node else "()"
        ret = f" -> {ret_node.text.decode('utf8')}" if ret_node else ""

        sig = f"{name}{params}{ret}"
        return " ".join(sig.split())


# ------------------------------------------------------------------
# Cross-file Call Graph Builder
# ------------------------------------------------------------------

class CallGraphBuilder:
    """
    Builds a directed call graph across all files in a repository.

    Given the per-file parse results from CortexParser, resolves which
    files call into which other files based on:
      1. Symbols exported by each file (classes + top-level functions)
      2. Import edges (from X import Y  →  X is a dependency of current file)
      3. Call sites that match exported symbol names

    Output:
      {
        "src/a.py": {
          "calls": ["src/b.py", "src/c.py"],
          "called_by": ["src/main.py"]
        },
        ...
      }
    """

    def build(self, map_data: Dict[str, Dict[str, Any]]) -> Dict[str, Any]:
        """
        Build the cross-file call graph from a map_data dict.

        Args:
            map_data: { rel_path -> parse_result } as produced by CortexMapper

        Returns:
            graph: { rel_path -> {"calls": [...], "called_by": [...], "symbols": [...]} }
        """
        # 1. Build symbol table: symbol_name -> defining file
        symbol_table: Dict[str, str] = {}
        for path, data in map_data.items():
            for cls_name in data.get("c", {}).keys():
                symbol_table[cls_name] = path
            for fn_sig in data.get("fn", []):
                fn_name = fn_sig.split("(")[0] if isinstance(fn_sig, str) else fn_sig.get("s", "").split("(")[0]
                if fn_name:
                    symbol_table[fn_name] = path

        # 2. Build import-based module map: module path -> file
        module_map: Dict[str, str] = {}
        for path in map_data:
            # Convert src/cortex/parser.py -> cortex.parser
            dotted = path.replace("/", ".").replace("\\", ".")
            if dotted.endswith(".py"):
                dotted = dotted[:-3]
            # Strip leading src. if present
            if dotted.startswith("src."):
                dotted = dotted[4:]
            module_map[dotted] = path

        # 3. Resolve edges for each file
        graph: Dict[str, Any] = {}
        for path, data in map_data.items():
            exported = list(data.get("c", {}).keys()) + [
                (fn.split("(")[0] if isinstance(fn, str) else fn.get("s", "").split("(")[0])
                for fn in data.get("fn", [])
            ]

            call_targets: List[str] = set()  # type: ignore[assignment]

            # Edge type 1: import-based edges
            for imp in data.get("imports", []):
                mod = imp.get("module", "")
                if mod in module_map and module_map[mod] != path:
                    call_targets.add(module_map[mod])  # type: ignore[attr-defined]

            # Edge type 2: symbol call-site matching
            for call in data.get("calls", []):
                # Match the root symbol (before the first dot)
                root_sym = call.split(".")[0]
                if root_sym in symbol_table and symbol_table[root_sym] != path:
                    call_targets.add(symbol_table[root_sym])  # type: ignore[attr-defined]

            graph[path] = {
                "symbols": [s for s in exported if s],
                "calls": sorted(call_targets),  # type: ignore[arg-type]
            }

        # 4. Build reverse edges (called_by)
        for path in graph:
            graph[path]["called_by"] = []

        for path, node in graph.items():
            for target in node["calls"]:
                if target in graph:
                    graph[target]["called_by"].append(path)

        # Deduplicate called_by
        for path in graph:
            graph[path]["called_by"] = sorted(set(graph[path]["called_by"]))

        return graph
