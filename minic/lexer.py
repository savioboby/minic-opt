from dataclasses import dataclass
from enum import Enum, auto


class TokenType(Enum):
    # Keywords
    FN = auto()
    INT = auto()
    BOOL = auto()
    IF = auto()
    ELSE = auto()
    WHILE = auto()
    RETURN = auto()
    PRINT = auto()
    TRUE = auto()
    FALSE = auto()

    # Identifiers & Literals
    IDENT = auto()
    NUMBER = auto()

    # Single-char punctuation & operators
    PLUS = auto()
    MINUS = auto()
    STAR = auto()
    SLASH = auto()
    LPAREN = auto()
    RPAREN = auto()
    LBRACE = auto()
    RBRACE = auto()
    COMMA = auto()
    SEMICOLON = auto()
    BANG = auto()
    ASSIGN = auto()
    LT = auto()
    GT = auto()

    # Two-char operators
    ARROW = auto()      # ->
    EQ = auto()         # ==
    NEQ = auto()        # !=
    LTE = auto()        # <=
    GTE = auto()        # >=
    AND = auto()        # &&
    OR = auto()         # ||

    EOF = auto()


KEYWORDS = {
    "fn": TokenType.FN,
    "int": TokenType.INT,
    "bool": TokenType.BOOL,
    "if": TokenType.IF,
    "else": TokenType.ELSE,
    "while": TokenType.WHILE,
    "return": TokenType.RETURN,
    "print": TokenType.PRINT,
    "true": TokenType.TRUE,
    "false": TokenType.FALSE,
}

TWO_CHAR_OPS = {
    "->": TokenType.ARROW,
    "==": TokenType.EQ,
    "!=": TokenType.NEQ,
    "<=": TokenType.LTE,
    ">=": TokenType.GTE,
    "&&": TokenType.AND,
    "||": TokenType.OR,
}

SINGLE_CHAR_OPS = {
    "+": TokenType.PLUS,
    "-": TokenType.MINUS,
    "*": TokenType.STAR,
    "/": TokenType.SLASH,
    "(": TokenType.LPAREN,
    ")": TokenType.RPAREN,
    "{": TokenType.LBRACE,
    "}": TokenType.RBRACE,
    ",": TokenType.COMMA,
    ";": TokenType.SEMICOLON,
    "!": TokenType.BANG,
    "=": TokenType.ASSIGN,
    "<": TokenType.LT,
    ">": TokenType.GT,
}


@dataclass(frozen=True)
class Token:
    type: TokenType
    lexeme: str
    line: int
    col: int


class LexerError(Exception):
    pass


class Lexer:
    def __init__(self, source: str):
        self.source = source
        self.pos = 0
        self.line = 1
        self.col = 1

    def peek(self, offset: int = 0) -> str:
        idx = self.pos + offset
        return self.source[idx] if idx < len(self.source) else "\0"

    def advance(self) -> str:
        ch = self.source[self.pos]
        self.pos += 1
        if ch == "\n":
            self.line += 1
            self.col = 1
        else:
            self.col += 1
        return ch

    def tokenize(self) -> list[Token]:
        tokens: list[Token] = []

        while self.pos < len(self.source):
            ch = self.peek()

            # Skip whitespace
            if ch in " \t\r\n":
                self.advance()
                continue

            # Skip single-line comments starting with //
            if ch == "/" and self.peek(1) == "/":
                while self.peek() not in ("\n", "\0"):
                    self.advance()
                continue

            start_line, start_col = self.line, self.col

            # Numbers
            if ch.isdigit():
                num_chars = []
                while self.peek().isdigit():
                    num_chars.append(self.advance())
                tokens.append(Token(TokenType.NUMBER, "".join(num_chars), start_line, start_col))
                continue

            # Identifiers and keywords
            if ch.isalpha() or ch == "_":
                ident_chars = []
                while self.peek().isalnum() or self.peek() == "_":
                    ident_chars.append(self.advance())
                text = "".join(ident_chars)
                tok_type = KEYWORDS.get(text, TokenType.IDENT)
                tokens.append(Token(tok_type, text, start_line, start_col))
                continue

            # Two-character operators (maximal munch)
            two_char = ch + self.peek(1)
            if two_char in TWO_CHAR_OPS:
                self.advance()
                self.advance()
                tokens.append(Token(TWO_CHAR_OPS[two_char], two_char, start_line, start_col))
                continue

            # Single-character tokens
            if ch in SINGLE_CHAR_OPS:
                self.advance()
                tokens.append(Token(SINGLE_CHAR_OPS[ch], ch, start_line, start_col))
                continue

            raise LexerError(f"Unexpected character {ch!r} at line {start_line}, col {start_col}")

        tokens.append(Token(TokenType.EOF, "", self.line, self.col))
        return tokens


if __name__ == "__main__":
    with open("sample.mc", encoding="utf-8") as f:
        code = f.read()
    for tok in Lexer(code).tokenize():
        print(tok)