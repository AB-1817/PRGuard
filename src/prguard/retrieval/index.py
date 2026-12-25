"""An in-memory index of functions, classes, imports and call sites.

Python is dynamic, so the call graph is approximate. A call is linked only when the name
resolves in one of a few plain ways; every other call is recorded as unresolved.
"""

from dataclasses import dataclass, field

import tree_sitter_python
from tree_sitter import Language, Node, Parser

_PYTHON = Language(tree_sitter_python.language())

Key = tuple[str, str]  # (file path, qualified name)


@dataclass(frozen=True)
class Call:
    name: str  # the function or method name
    owner: str  # "" for `name()`, else the text before the dot


@dataclass(frozen=True)
class Definition:
    path: str
    qualname: str
    code: str
    class_name: str  # enclosing class qualified name, "" if none
    calls: tuple[Call, ...]

    @property
    def key(self) -> Key:
        return (self.path, self.qualname)


@dataclass(frozen=True)
class ClassInfo:
    header: str  # the class line and the signature of each method, never a partial body
    methods: tuple[str, ...]


@dataclass
class Module:
    functions: dict[str, Definition] = field(default_factory=dict)
    classes: dict[str, ClassInfo] = field(default_factory=dict)
    imports: dict[str, tuple[str, str]] = field(default_factory=dict)  # name -> (module, member)
    import_lines: dict[str, str] = field(default_factory=dict)  # name -> source line


def _text(node: Node | None) -> str:
    return node.text.decode("utf-8", "replace") if node is not None and node.text else ""


def _calls(definition: Node) -> tuple[Call, ...]:
    found: list[Call] = []
    stack = [definition]
    while stack:
        node = stack.pop()
        if node.type == "call":
            target = node.child_by_field_name("function")
            if target is not None and target.type == "identifier":
                found.append(Call(_text(target), ""))
            elif target is not None and target.type == "attribute":
                name = _text(target.child_by_field_name("attribute"))
                found.append(Call(name, _text(target.child_by_field_name("object"))))
        stack.extend(reversed(node.children))
    return tuple(dict.fromkeys(found))


def _resolve_relative(module: str, path: str) -> str:
    """`..a` written in `pkg/sub/mod.py` means `pkg.a`."""
    dots = len(module) - len(module.lstrip("."))
    if not dots:
        return module
    package = path.removesuffix(".py").split("/")[:-dots]
    rest = module.lstrip(".")
    return ".".join([*package, *([rest] if rest else [])])


def _read_import(node: Node, path: str, module: Module) -> None:
    line = _text(node)
    if node.type == "import_statement":
        for item in node.children_by_field_name("name"):
            if item.type == "aliased_import":
                name = _text(item.child_by_field_name("alias"))
                target = _text(item.child_by_field_name("name"))
            else:
                name = target = _text(item)
            module.imports[name] = (target, "")
            module.import_lines[name] = line
        return
    source = _resolve_relative(_text(node.child_by_field_name("module_name")), path)
    for item in node.children_by_field_name("name"):
        if item.type == "aliased_import":
            name = _text(item.child_by_field_name("alias"))
            member = _text(item.child_by_field_name("name"))
        else:
            name = member = _text(item)
        module.imports[name] = (source, member)
        module.import_lines[name] = line


def parse_module(path: str, source: str) -> Module:
    module = Module()
    lines = source.split("\n")
    tree = Parser(_PYTHON).parse(source.encode("utf-8"))
    stack: list[tuple[Node, tuple[str, ...], str]] = [(tree.root_node, (), "")]
    while stack:
        node, scope, class_name = stack.pop()
        if node.type in ("import_statement", "import_from_statement"):
            _read_import(node, path, module)
            continue
        if node.type in ("class_definition", "function_definition"):
            scope = (*scope, _text(node.child_by_field_name("name")) or "<unknown>")
            qualname = ".".join(scope)
            parent = node.parent
            outer = parent if parent and parent.type == "decorated_definition" else node
            if node.type == "class_definition":
                class_name = qualname
                body = node.child_by_field_name("body")
                signatures, names = [], []
                for child in body.children if body else []:
                    item = child
                    if child.type == "decorated_definition":
                        item = child.child_by_field_name("definition") or child
                    if item.type == "function_definition":
                        names.append(_text(item.child_by_field_name("name")))
                        signatures.append(f"    {lines[item.start_point.row].strip()} ...")
                header = "\n".join([lines[node.start_point.row].strip(), *signatures])
                module.classes[qualname] = ClassInfo(header, tuple(names))
            else:
                code = "\n".join(lines[outer.start_point.row : outer.end_point.row + 1])
                module.functions[qualname] = Definition(
                    path, qualname, code, class_name, _calls(node)
                )
                class_name = ""  # a nested function is not a method
        stack.extend((child, scope, class_name) for child in reversed(node.children))
    return module


class Index:
    def __init__(self, sources: dict[str, str]) -> None:
        self.modules = {path: parse_module(path, text) for path, text in sources.items()}
        # "pkg.mod" and, for src layouts, every shorter tail that is not ambiguous.
        names: dict[str, list[str]] = {}
        for path in self.modules:
            parts = path.removesuffix(".py").removesuffix("/__init__").split("/")
            for start in range(len(parts)):
                names.setdefault(".".join(parts[start:]), []).append(path)
        self._paths = {name: paths[0] for name, paths in names.items() if len(paths) == 1}

    def module_path(self, name: str) -> str | None:
        return self._paths.get(name)

    def resolve(self, caller: Definition, call: Call) -> Definition | None:
        module = self.modules[caller.path]
        if not call.owner:
            local = module.functions.get(call.name)
            if local:
                return local
            imported = module.imports.get(call.name)
            if imported and imported[1]:
                return self._member(imported[0], imported[1])
            return None
        if call.owner in ("self", "cls") and caller.class_name:
            return module.functions.get(f"{caller.class_name}.{call.name}")
        if call.owner in module.classes:
            return module.functions.get(f"{call.owner}.{call.name}")
        imported = module.imports.get(call.owner)
        if imported:
            source, member = imported
            if not member:
                return self._member(source, call.name)
            submodule = f"{source}.{member}"  # `from pkg import mod` then `mod.f()`
            if self.module_path(submodule):
                return self._member(submodule, call.name)
            return self._member(source, f"{member}.{call.name}")  # an imported class
        return None

    def _member(self, module_name: str, member: str) -> Definition | None:
        path = self.module_path(module_name)
        return self.modules[path].functions.get(member) if path else None

    def callers(self, target: Definition) -> list[Definition]:
        short = target.qualname.rsplit(".", 1)[-1]
        found = []
        for module in self.modules.values():
            for function in module.functions.values():
                if function.key == target.key:
                    continue
                for call in function.calls:
                    if call.name != short:
                        continue
                    resolved = self.resolve(function, call)
                    if resolved and resolved.key == target.key:
                        found.append(function)
                        break
        return found
