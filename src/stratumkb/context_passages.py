"""Conservative original-source passage boundaries, independent of domain adapters."""

import re


class UncertainLua(ValueError):
    """Indicate lexical or block syntax outside the supported Lua boundary subset."""


def lua_tokens(text):
    """Yield (token, offset) outside Lua comments and strings, rejecting unterminated literals.

    Scan from the beginning of the original so a declaration inside a long string
    or comment cannot masquerade as code. Quoted strings honor backslash escapes;
    long strings and comments honor their exact equals-delimited closing bracket.
    Non-keyword punctuation is retained for declaration recognition.
    """
    long_bracket = re.compile(r'\[(=*)\[')
    identifier = re.compile(r'[A-Za-z_][A-Za-z_0-9]*')
    i = 0
    while i < len(text):
        start = i
        comment = text.startswith('--', i)
        if comment:
            i += 2
        bracket = long_bracket.match(text, i)
        if bracket:
            close = ']' + bracket[1] + ']'
            end = text.find(close, i + len(bracket[0]))
            if end < 0:
                raise UncertainLua('unterminated long string or comment')
            i = end + len(close)
            continue
        if comment:
            end = text.find('\n', i)
            i = len(text) if end < 0 else end + 1
            continue
        if text[i] in "\"'":
            quote = text[i]
            i += 1
            while i < len(text) and text[i] != quote:
                if text[i] == '\\':
                    i += 2
                elif text[i] in '\r\n':
                    raise UncertainLua('newline in quoted string')
                else:
                    i += 1
            if i >= len(text):
                raise UncertainLua('unterminated quoted string')
            i += 1
            continue
        word = identifier.match(text, i)
        if word:
            i += len(word[0])
            yield word[0], start
        else:
            if not text[i].isspace():
                yield text[i], start
            i += 1


def lua_function_end(text, line):
    """Return the closing line of a supported named Lua function, or raise uncertainty.

    Support nested functions, if/elseif/else, for/while do, standalone do and
    repeat/until blocks. This is a conservative boundary recognizer, not a Lua
    validator. Unbalanced or unexpected block transitions fall back to context.
    Only a named declaration beginning the anchor line is eligible.
    """
    lines = text.splitlines(keepends=True)
    declaration = re.match(r'\s*(?:local\s+)?function\s+[A-Za-z_]\w*(?:[.:][A-Za-z_]\w*)*\s*\(', lines[line - 1])
    if not declaration:
        raise UncertainLua('anchor is not a named function declaration')
    offset = sum(map(len, lines[:line - 1]))
    function_offset = offset + lines[line - 1].index('function')
    tokens = iter(lua_tokens(text))
    for token, position in tokens:
        if position >= function_offset:
            break
    else:
        raise UncertainLua('declaration is inside a string or comment')
    if token != 'function' or position != function_offset:
        raise UncertainLua('declaration is inside a string or comment')
    stack = ['function']
    for token, position in tokens:
        if token == 'function':
            stack.append('function')
        elif token == 'if':
            stack.append('if:then')
        elif token in ('for', 'while'):
            stack.append(token + ':do')
        elif token == 'then':
            if not stack or stack[-1] != 'if:then':
                raise UncertainLua('unexpected then')
            stack[-1] = 'if'
        elif token == 'elseif':
            if not stack or stack[-1] != 'if':
                raise UncertainLua('unexpected elseif')
            stack[-1] = 'if:then'
        elif token == 'else':
            if not stack or stack[-1] != 'if':
                raise UncertainLua('unexpected else')
            stack[-1] = 'else'
        elif token == 'do':
            if stack[-1] in ('for:do', 'while:do'):
                stack[-1] = stack[-1].split(':')[0]
            else:
                stack.append('do')
        elif token == 'repeat':
            stack.append('repeat')
        elif token == 'until':
            if stack[-1] != 'repeat':
                raise UncertainLua('unexpected until')
            stack.pop()
        elif token == 'end':
            if stack[-1] in ('repeat', 'if:then', 'for:do', 'while:do'):
                raise UncertainLua('unexpected end')
            stack.pop()
            if not stack:
                return text.count('\n', 0, position) + 1
    raise UncertainLua('function closure is unavailable')


def passage(text, path, anchor, line):
    """Return inclusive line bounds and a boundary label for a uniquely resolved anchor.

    A named Lua declaration can produce a complete unit; other anchors receive
    three original lines on either side. Lexical uncertainty always uses context.
    """
    count = len(text.splitlines())
    first, last = max(1, line - 3), min(count, line + anchor.count('\n') + 3)
    reason = 'unsupported file type or interior anchor'
    if path.lower().endswith('.lua') and '\n' not in anchor:
        try:
            return line, lua_function_end(text, line), 'complete supported unit (Lua function)'
        except UncertainLua as error:
            reason = str(error)
    return first, last, 'anchor context: ' + reason
