import tree_sitter
import tree_sitter_python
from typing import Dict, List, Any, Optional

class CortexParser:
    def __init__(self):
        self.language = tree_sitter.Language(tree_sitter_python.language())
        self.parser = tree_sitter.Parser(self.language)

    def parse_file(self, file_path: str, content: str) -> Dict[str, Any]:
        """
        Parses a Python file and returns a micro-optimized structural map.
        """
        tree = self.parser.parse(bytes(content, 'utf8'))
        root_node = tree.root_node
        
        result = {"f": file_path}
        
        # Extract module docstring
        module_doc = self._get_docstring(root_node)
        if module_doc:
            result["d"] = module_doc
            
        classes = {}
        functions = []
        
        for child in root_node.children:
            if child.type == 'class_definition':
                class_info = self._handle_class(child)
                classes[class_info['name']] = class_info['data']
            elif child.type == 'function_definition':
                functions.append(self._get_function_signature(child))
        
        if classes:
            result["c"] = classes
        if functions:
            result["fn"] = functions
            
        return result

    def _get_docstring(self, node: tree_sitter.Node) -> Optional[str]:
        """
        Extracts the docstring from a node (module, class, or function).
        """
        # In Python, the docstring is the first expression statement if it contains a string
        for child in node.children:
            if child.type == 'block': # For classes and functions
                return self._get_docstring(child)
            if child.type == 'expression_statement':
                string_node = child.child_by_field_name('value')
                if string_node and string_node.type == 'string':
                    # Extract the string content and strip triple quotes
                    text = string_node.text.decode('utf8')
                    if (text.startswith('"""') and text.endswith('"""')) or \
                       (text.startswith("'''") and text.endswith("'''")):
                        return text[3:-3].strip()
                    elif (text.startswith('"') and text.endswith('"')) or \
                         (text.startswith("'") and text.endswith("'")):
                        return text[1:-1].strip()
            # We only look at the first few children for docstrings
            if child.type not in ('comment', 'decorator'):
                if child.type != 'expression_statement':
                    break
        return None

    def _handle_class(self, node: tree_sitter.Node) -> Dict[str, Any]:
        name_node = node.child_by_field_name('name')
        name = name_node.text.decode('utf8') if name_node else "Unknown"
        
        data = {}
        doc = self._get_docstring(node)
        if doc:
            data["d"] = doc
            
        methods = []
        body = node.child_by_field_name('body')
        if body:
            for child in body.children:
                if child.type == 'function_definition':
                    # Check for docstring with constraints
                    method_doc = self._get_docstring(child)
                    sig = self._get_function_signature(child)
                    if method_doc and ("Raises:" in method_doc or "constraints" in method_doc.lower()):
                        # If we have a special docstring, we might want a more complex method representation
                        # But for now, let's keep it simple as per "golfed" keys
                        methods.append({"s": sig, "d": method_doc})
                    else:
                        methods.append(sig)
        
        if methods:
            data["m"] = methods
            
        return {"name": name, "data": data}

    def _get_function_signature(self, node: tree_sitter.Node) -> str:
        name_node = node.child_by_field_name('name')
        params_node = node.child_by_field_name('parameters')
        return_type_node = node.child_by_field_name('return_type')
        
        name = name_node.text.decode('utf8') if name_node else "func"
        params = params_node.text.decode('utf8') if params_node else "()"
        ret = f" -> {return_type_node.text.decode('utf8')}" if return_type_node else ""
        
        # Normalize whitespace
        sig = f"{name}{params}{ret}"
        return " ".join(sig.split())
