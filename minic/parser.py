from __future__ import annotations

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
    Param,
    PrintStmt,
    Program,
    ReturnStmt,
    Stmt,
    Type,
    UnaryExpr,
    VarDeclStmt,
    VarExpr,
    WhileStmt,
)
from minic.lexer import Lexer, Token, TokenType


class ParseError(Exception):
    pass


class Parser:
    def __init__(self, tokens: list[Token]):
        self.tokens = tokens
        self.current = 0

    def peek(self, offset: int = 0) -> Token:
        idx = self.current + offset
        if idx >= len(self.tokens):
            return self.tokens[-1]
        return self.tokens[idx]

    def previous(self) -> Token:
        return self.tokens[self.current - 1]

    def is_at_end(self) -> bool:
        return self.peek().type == TokenType.EOF

    def check(self, token_type: TokenType) -> bool:
        if self.is_at_end():
            return False
        return self.peek().type == token_type

    def advance(self) -> Token:
        if not self.is_at_end():
            self.current += 1
        return self.previous()

    def match(self, *types: TokenType) -> bool:
        for t in types:
            if self.check(t):
                self.advance()
                return True
        return False

    def consume(self, token_type: TokenType, message: str) -> Token:
        if self.check(token_type):
            return self.advance()
        tok = self.peek()
        raise ParseError(f"{message} at line {tok.line}, col {tok.col} (got {tok.type.name} {tok.lexeme!r})")

    def parse(self) -> Program:
        functions: list[FunctionDecl] = []
        while not self.is_at_end():
            functions.append(self.function_decl())
        return Program(functions=functions)

    def function_decl(self) -> FunctionDecl:
        self.consume(TokenType.FN, "Expected 'fn'")
        name_tok = self.consume(TokenType.IDENT, "Expected function name")
        self.consume(TokenType.LPAREN, "Expected '(' after function name")

        params: list[Param] = []
        if not self.check(TokenType.RPAREN):
            while True:
                p_type = self.type_spec()
                p_name = self.consume(TokenType.IDENT, "Expected parameter name")
                params.append(Param(type=p_type, name=p_name.lexeme))
                if not self.match(TokenType.COMMA):
                    break

        self.consume(TokenType.RPAREN, "Expected ')' after parameters")
        self.consume(TokenType.ARROW, "Expected '->' before return type")
        ret_type = self.type_spec()
        body = self.block()
        return FunctionDecl(name=name_tok.lexeme, params=params, return_type=ret_type, body=body)

    def type_spec(self) -> Type:
        if self.match(TokenType.INT):
            return Type("int")
        if self.match(TokenType.BOOL):
            return Type("bool")
        tok = self.peek()
        raise ParseError(f"Expected type ('int' or 'bool') at line {tok.line}, col {tok.col}")

    def block(self) -> BlockStmt:
        self.consume(TokenType.LBRACE, "Expected '{'")
        statements: list[Stmt] = []
        while not self.check(TokenType.RBRACE) and not self.is_at_end():
            statements.append(self.statement())
        self.consume(TokenType.RBRACE, "Expected '}' after block")
        return BlockStmt(statements=statements)

    def statement(self) -> Stmt:
        if self.check(TokenType.INT) or self.check(TokenType.BOOL):
            return self.var_decl_stmt()
        if self.match(TokenType.IF):
            return self.if_stmt()
        if self.match(TokenType.WHILE):
            return self.while_stmt()
        if self.match(TokenType.RETURN):
            return self.return_stmt()
        if self.match(TokenType.PRINT):
            return self.print_stmt()
        if self.check(TokenType.LBRACE):
            return self.block()

        # Assignment (`IDENT = expr ;`) vs expression statement (`expr ;`)
        if self.check(TokenType.IDENT) and self.peek(1).type == TokenType.ASSIGN:
            name = self.advance().lexeme
            self.consume(TokenType.ASSIGN, "Expected '='")
            value = self.expression()
            self.consume(TokenType.SEMICOLON, "Expected ';' after assignment")
            return AssignStmt(name=name, value=value)

        expr = self.expression()
        self.consume(TokenType.SEMICOLON, "Expected ';' after expression")
        return ExprStmt(expr=expr)

    def var_decl_stmt(self) -> VarDeclStmt:
        var_type = self.type_spec()
        name = self.consume(TokenType.IDENT, "Expected variable name").lexeme
        self.consume(TokenType.ASSIGN, "Expected '=' in variable declaration")
        init = self.expression()
        self.consume(TokenType.SEMICOLON, "Expected ';' after variable declaration")
        return VarDeclStmt(var_type=var_type, name=name, init=init)

    def if_stmt(self) -> IfStmt:
        self.consume(TokenType.LPAREN, "Expected '(' after 'if'")
        condition = self.expression()
        self.consume(TokenType.RPAREN, "Expected ')' after if condition")
        then_branch = self.statement()
        else_branch = self.statement() if self.match(TokenType.ELSE) else None
        return IfStmt(condition=condition, then_branch=then_branch, else_branch=else_branch)

    def while_stmt(self) -> WhileStmt:
        self.consume(TokenType.LPAREN, "Expected '(' after 'while'")
        condition = self.expression()
        self.consume(TokenType.RPAREN, "Expected ')' after while condition")
        body = self.statement()
        return WhileStmt(condition=condition, body=body)
    
    def return_stmt(self) -> ReturnStmt:
        value = None if self.check(TokenType.SEMICOLON) else self.expression()
        self.consume(TokenType.SEMICOLON, "Expected ';' after return")
        return ReturnStmt(value=value)

    def print_stmt(self) -> PrintStmt:
        self.consume(TokenType.LPAREN, "Expected '(' after 'print'")
        expr = self.expression()
        self.consume(TokenType.RPAREN, "Expected ')' after print argument")
        self.consume(TokenType.SEMICOLON, "Expected ';' after print statement")
        return PrintStmt(expr=expr)

    def expression(self) -> Expr:
        return self.logical_or()

    def logical_or(self) -> Expr:
        expr = self.logical_and()
        while self.match(TokenType.OR):
            op = self.previous().lexeme
            right = self.logical_and()
            expr = BinaryExpr(op=op, left=expr, right=right)
        return expr

    def logical_and(self) -> Expr:
        expr = self.equality()
        while self.match(TokenType.AND):
            op = self.previous().lexeme
            right = self.equality()
            expr = BinaryExpr(op=op, left=expr, right=right)
        return expr

    def equality(self) -> Expr:
        expr = self.comparison()
        while self.match(TokenType.EQ, TokenType.NEQ):
            op = self.previous().lexeme
            right = self.comparison()
            expr = BinaryExpr(op=op, left=expr, right=right)
        return expr

    def comparison(self) -> Expr:
        expr = self.term()
        while self.match(TokenType.LT, TokenType.LTE, TokenType.GT, TokenType.GTE):
            op = self.previous().lexeme
            right = self.term()
            expr = BinaryExpr(op=op, left=expr, right=right)
        return expr

    def term(self) -> Expr:
        expr = self.factor()
        while self.match(TokenType.PLUS, TokenType.MINUS):
            op = self.previous().lexeme
            right = self.factor()
            expr = BinaryExpr(op=op, left=expr, right=right)
        return expr

    def factor(self) -> Expr:
        expr = self.unary()
        while self.match(TokenType.STAR, TokenType.SLASH):
            op = self.previous().lexeme
            right = self.unary()
            expr = BinaryExpr(op=op, left=expr, right=right)
        return expr

    def unary(self) -> Expr:
        if self.match(TokenType.MINUS, TokenType.BANG):
            op = self.previous().lexeme
            operand = self.unary()
            return UnaryExpr(op=op, operand=operand)
        return self.primary()

    def primary(self) -> Expr:
        if self.match(TokenType.NUMBER):
            return NumberExpr(value=int(self.previous().lexeme))
        if self.match(TokenType.TRUE):
            return BoolExpr(value=True)
        if self.match(TokenType.FALSE):
            return BoolExpr(value=False)
        if self.match(TokenType.IDENT):
            name = self.previous().lexeme
            if self.match(TokenType.LPAREN):
                args: list[Expr] = []
                if not self.check(TokenType.RPAREN):
                    while True:
                        args.append(self.expression())
                        if not self.match(TokenType.COMMA):
                            break
                self.consume(TokenType.RPAREN, "Expected ')' after arguments")
                return CallExpr(callee=name, args=args)
            return VarExpr(name=name)
        if self.match(TokenType.LPAREN):
            expr = self.expression()
            self.consume(TokenType.RPAREN, "Expected ')' after expression")
            return expr

        tok = self.peek()
        raise ParseError(f"Unexpected token {tok.type.name} ({tok.lexeme!r}) at line {tok.line}, col {tok.col}")


if __name__ == "__main__":
    with open("sample.mc", encoding="utf-8") as f:
        tokens = Lexer(f.read()).tokenize()
    ast_program = Parser(tokens).parse()
    print(ast_program)