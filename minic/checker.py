from __future__ import annotations

from dataclasses import dataclass

from minic.ast import (
    AssignStmt,
    BinaryExpr,
    BlockStmt,
    BoolExpr,
    CallExpr,
    Expr,
    ExprStmt,
    FunctionDecl,
    IfStmt,
    NumberExpr,
    PrintStmt,
    Program,
    ReturnStmt,
    Stmt,
    UnaryExpr,
    VarDeclStmt,
    VarExpr,
    WhileStmt,
)
from minic.lexer import Lexer
from minic.parser import Parser


class SemanticError(Exception):
    pass


@dataclass
class FuncSignature:
    name: str
    param_types: list[str]
    return_type: str


class TypeChecker:
    def __init__(self) -> None:
        self.functions: dict[str, FuncSignature] = {}
        self.scopes: list[dict[str, str]] = []
        self.current_return_type: str | None = None

    def push_scope(self) -> None:
        self.scopes.append({})

    def pop_scope(self) -> None:
        self.scopes.pop()

    def declare_var(self, name: str, var_type: str) -> None:
        current = self.scopes[-1]
        if name in current:
            raise SemanticError(f"Variable {name!r} already declared in this scope")
        current[name] = var_type

    def assign_var(self, name: str, value_type: str) -> None:
        for scope in reversed(self.scopes):
            if name in scope:
                if scope[name] != value_type:
                    raise SemanticError(
                        f"Cannot assign {value_type!r} to variable {name!r} of type {scope[name]!r}"
                    )
                return
        raise SemanticError(f"Assignment to undeclared variable {name!r}")

    def lookup_var(self, name: str) -> str:
        for scope in reversed(self.scopes):
            if name in scope:
                return scope[name]
        raise SemanticError(f"Use of undeclared variable {name!r}")

    def check(self, program: Program) -> None:
        for fn in program.functions:
            if fn.name in self.functions:
                raise SemanticError(f"Duplicate function {fn.name!r}")
            self.functions[fn.name] = FuncSignature(
                name=fn.name,
                param_types=[p.type.name for p in fn.params],
                return_type=fn.return_type.name,
            )

        for fn in program.functions:
            self.check_function(fn)

    def check_function(self, fn: FunctionDecl) -> None:
        self.current_return_type = fn.return_type.name
        self.push_scope()
        for param in fn.params:
            self.declare_var(param.name, param.type.name)

        for stmt in fn.body.statements:
            self.check_stmt(stmt)

        self.pop_scope()
        self.current_return_type = None

    def check_stmt(self, stmt: Stmt) -> None:
        if isinstance(stmt, BlockStmt):
            self.push_scope()
            for inner in stmt.statements:
                self.check_stmt(inner)
            self.pop_scope()
            return

        if isinstance(stmt, VarDeclStmt):
            init_type = self.check_expr(stmt.init)
            if init_type != stmt.var_type.name:
                raise SemanticError(
                    f"Cannot initialize {stmt.var_type.name!r} variable {stmt.name!r} with {init_type!r}"
                )
            self.declare_var(stmt.name, stmt.var_type.name)
            return

        if isinstance(stmt, AssignStmt):
            val_type = self.check_expr(stmt.value)
            self.assign_var(stmt.name, val_type)
            return

        if isinstance(stmt, ExprStmt):
            self.check_expr(stmt.expr)
            return

        if isinstance(stmt, PrintStmt):
            self.check_expr(stmt.expr)
            return

        if isinstance(stmt, IfStmt):
            cond_type = self.check_expr(stmt.condition)
            if cond_type != "bool":
                raise SemanticError(f"If condition must be 'bool', got {cond_type!r}")
            self.check_stmt(stmt.then_branch)
            if stmt.else_branch is not None:
                self.check_stmt(stmt.else_branch)
            return

        if isinstance(stmt, WhileStmt):
            cond_type = self.check_expr(stmt.condition)
            if cond_type != "bool":
                raise SemanticError(f"While condition must be 'bool', got {cond_type!r}")
            self.check_stmt(stmt.body)
            return

        if isinstance(stmt, ReturnStmt):
            if stmt.value is None:
                if self.current_return_type is not None:
                    raise SemanticError(
                        f"Function returning {self.current_return_type!r} cannot return nothing"
                    )
                return
            val_type = self.check_expr(stmt.value)
            if val_type != self.current_return_type:
                raise SemanticError(
                    f"Cannot return {val_type!r} from function expecting {self.current_return_type!r}"
                )
            return
        
        raise SemanticError(f"Unhandled statement node: {type(stmt).__name__}")

    def check_expr(self, expr: Expr) -> str:
        if isinstance(expr, NumberExpr):
            return "int"
        if isinstance(expr, BoolExpr):
            return "bool"
        if isinstance(expr, VarExpr):
            return self.lookup_var(expr.name)

        if isinstance(expr, UnaryExpr):
            op_type = self.check_expr(expr.operand)
            if expr.op == "-":
                if op_type != "int":
                    raise SemanticError(f"Unary '-' requires 'int', got {op_type!r}")
                return "int"
            if expr.op == "!":
                if op_type != "bool":
                    raise SemanticError(f"Unary '!' requires 'bool', got {op_type!r}")
                return "bool"
            raise SemanticError(f"Unknown unary operator {expr.op!r}")

        if isinstance(expr, BinaryExpr):
            left_type = self.check_expr(expr.left)
            right_type = self.check_expr(expr.right)

            if expr.op in ("+", "-", "*", "/"):
                if left_type != "int" or right_type != "int":
                    raise SemanticError(
                        f"Operator {expr.op!r} requires ('int', 'int'), got ({left_type!r}, {right_type!r})"
                    )
                return "int"

            if expr.op in ("<", "<=", ">", ">="):
                if left_type != "int" or right_type != "int":
                    raise SemanticError(
                        f"Comparison {expr.op!r} requires ('int', 'int'), got ({left_type!r}, {right_type!r})"
                    )
                return "bool"

            if expr.op in ("==", "!="):
                if left_type != right_type:
                    raise SemanticError(
                        f"Equality {expr.op!r} requires matching types, got ({left_type!r}, {right_type!r})"
                    )
                return "bool"

            if expr.op in ("&&", "||"):
                if left_type != "bool" or right_type != "bool":
                    raise SemanticError(
                        f"Logical {expr.op!r} requires ('bool', 'bool'), got ({left_type!r}, {right_type!r})"
                    )
                return "bool"

            raise SemanticError(f"Unknown binary operator {expr.op!r}")

        if isinstance(expr, CallExpr):
            if expr.callee not in self.functions:
                raise SemanticError(f"Call to undeclared function {expr.callee!r}")
            sig = self.functions[expr.callee]
            if len(expr.args) != len(sig.param_types):
                raise SemanticError(
                    f"Function {expr.callee!r} expects {len(sig.param_types)} args, got {len(expr.args)}"
                )
            for idx, (arg, expected_t) in enumerate(zip(expr.args, sig.param_types)):
                actual_t = self.check_expr(arg)
                if actual_t != expected_t:
                    raise SemanticError(
                        f"Argument {idx + 1} of {expr.callee!r} expects {expected_t!r}, got {actual_t!r}"
                    )
            return sig.return_type

        raise SemanticError(f"Unhandled expression node: {type(expr).__name__}")


if __name__ == "__main__":
    with open("sample.mc", encoding="utf-8") as f:
        tokens = Lexer(f.read()).tokenize()
    program = Parser(tokens).parse()
    TypeChecker().check(program)
    print("Type check passed!")