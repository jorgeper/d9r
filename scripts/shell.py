"""What a line for a shell runs: each command in it, as its words. The timings know an agent's work only from the lines
it gave to bash, PowerShell or cmd, and all three are read here in the same way.

A text that only speaks of a command runs nothing: what stands in quotes is one word, and a comment or a here-document is
left out. A variable that the line itself sets is filled in, and one that it does not set stays as it is written. What a
second shell is given to run, as in cmd /c "...", is a line of its own. This is no shell: what it cannot make out is a word.
"""
import re

TEXTS = re.compile(r"@(['\"])[ \t]*\r?\n(?:.*?\n)?\1@"                                               # PowerShell's, @'...'@
                   r"|<<-?[ \t]*(['\"]?)([A-Za-z_]\w*)\2([^\n]*)\n(?:.*?\n)?[ \t]*\3(?=\W|$)", re.S)    # bash's, <<EOF
POWERSHELL = re.compile(r"(?m)^\s*\$\w+\s*=|\$env:|@['\"][ \t]*\r?$|\|\s*select\s+-"
                        r"|\b(?:Get|Set|Select|Out|New|Remove|Copy|Push|Pop|Write|Start|Test|Join)-[A-Z]")


def pieces(escape, twice):
    """The pieces of a line, for a shell where this sign takes the meaning from the next one."""
    return re.compile(rf"""(?P<gap>[ \t\r]+|{escape}\r?\n)
        | (?P<end>[\n;|(){{}}]|&(?!>))
        | (?P<to>\d?>>?(?:&\d)?|&>>?|<)
        | '(?P<as_is>[^']*(?:''[^']*)*)'
        | "(?P<filled>(?:[^"{escape}]|{escape}.{twice})*)"
        | (?P<plain>\$\{{[^}}\n]*\}}|{escape}['"]|[^\s;|&(){{}}<>'"{escape}]+|.)""", re.X | re.S)


BASH, PWSH = pieces(r"\\", ""), pieces("`", '|""')      # a path in PowerShell may end with \ before the quote
SET = re.compile(r"\$(?:\w+:)?\w+\s*=")
VARIABLE = re.compile(r"\$(?:\w+:)?(\w+)|\$\{(?:\w+:)?(\w+)\}")
SIGNS = re.compile(r"[\"'$()\\`]")
GAVE = "${_}"      # stands for what a command in $(...) gave, which is not known
SHELLS = ("bash", "sh", "zsh", "powershell", "pwsh", "cmd", "comspec")
GIVEN = re.compile(r"/c|-\w?c|-command", re.I)      # what comes after it is for that shell to run
BEFORE = ("time", "env", "exec", "nohup", "if", "then", "else", "do", "while", "until", "!", "export")


def name(word):
    """A program's name, without where it is and what it ends with on Windows."""
    last = re.sub(r"\.(?:exe|cmd|bat)$", "", re.split(r"[\\/:]", word)[-1].lower())
    return re.sub(r"^(?:python[\d.]*|py)$", "python", last)


def quoted(line, at, escape):
    """The text in the double quotes that open here, as [(whether it is a command in $(...), text)], and where it ends.
    Such a command has quotes of its own. None when something in it is never closed."""
    parts, inside, begin, at = [], ['"'], at + 1, at + 1
    while True:
        sign = SIGNS.search(line, at)
        if not sign:
            return None
        at, sign = sign.end(), sign.group()
        if sign in "\\`":
            at += sign == escape
        elif inside[-1] == '"':
            if sign == '"' and escape == "`" and line[at:at + 1] == '"':
                at += 1
            elif sign == '"':
                inside.pop()
                if not inside:
                    return [*parts, (False, line[begin:at - 1])], at
            elif sign == "$" and line[at:at + 1] == "(":
                if len(inside) == 1:
                    parts.append((False, line[begin:at - 1]))
                    begin = at + 1
                inside.append(")")
                at += 1
        elif sign == "'":
            at = line.find("'", at) + 1
            if not at:
                return None
        elif sign in "\"(":
            inside.append('"' if sign == '"' else ")")
        elif sign == ")":
            inside.pop()
            if len(inside) == 1:
                parts.append((True, line[begin:at - 1]))
                begin = at


def runs(line, known=None):
    """Every command that a line runs: [[word]]. A file that output is written to is one too: [">", file]."""
    known = {} if known is None else known
    piece_of, escape = (PWSH, "`") if POWERSHELL.search(line) else (BASH, "\\")
    line = TEXTS.sub(lambda text: "''" if text.group(1) else text.group(4), line) + "\n"
    found, words, word, skip, at, tries = [], [], None, "", 0, 10      # each try may read to the end of the line

    def filled(text):
        return VARIABLE.sub(lambda its: known.get((its.group(1) or its.group(2)).lower(), its.group()), text)

    def plain(text):
        """What stands in double quotes: a sign after the escape is itself."""
        its = re.split(re.escape(escape) + r'(["$])', text if escape == "\\" else text.replace('""', '`"'))
        return "".join(one if odd % 2 else filled(one) for odd, one in enumerate(its))

    while at < len(line):
        if word is None and line[at] == "#":      # a comment, to the end of its line
            at = line.index("\n", at)
        both = quoted(line, at, escape) if line[at] == '"' and tries else None
        if both:
            for is_command, text in both[0]:
                found += runs(text, known) if is_command else []
                word = (word or "") + (GAVE if is_command else plain(text))
            at = both[1]
            continue
        tries -= line[at] == '"' and tries > 0
        piece = piece_of.match(line, at)
        at, kind, text = piece.end(), piece.lastgroup, piece.group(piece.lastgroup)
        if kind in ("gap", "end", "to"):
            if word is not None:
                words += [] if skip else [word]
                found += [[">", word]] if skip == ">" and not re.match(r"/dev/|\$null$|nul$", word, re.I) else []
                word, skip = None, ""
            if kind == "end":
                found += told(words, known)
                words = []
            elif kind == "to":      # where the output goes is no word of the command
                skip = "" if text[-1].isdigit() else "<" if text == "<" or text[0] == "2" else ">"
            continue
        if kind == "as_is":
            text = text.replace("''", "'")
        elif kind == "filled":
            text = plain(text)
        elif len(text) == 2 and text[0] == escape:
            text = text[1]
        elif words or word or not SET.match(line, piece.start()):      # the variable that is set is not the one it was
            text = filled(text)
        word = (word or "") + text
    return found


def told(words, known):
    """One command without what stands before it, or what the shell that it starts runs: [[word]]."""
    while words:
        if len(words) > 1 and words[0][0:1] == "$" and words[1][0:1] == "=":      # $d = "..."
            words = [words[0] + words[1], *words[2:]]
        is_set = re.match(r"(\$?)(?:\w+:)?(\w+)=(.*)$", words[0], re.S)
        if is_set:
            shell, variable, value = is_set.groups()
            given = [value] * bool(value) + words[1:] if shell else [value]
            if len(given) == 1 and given[0] and not given[0].endswith("$"):
                known[variable.lower()] = given[0]
            else:      # what a command gives is not known
                known.pop(variable.lower(), None)
            words = given if shell else words[1:]
        elif words[0].lower() in BEFORE:
            words = words[1:]
        elif name(words[0]) == "timeout":
            words = words[next((at for at, word in enumerate(words) if re.fullmatch(r"[\d.]+[smh]?", word)), 0) + 1:]
        elif name(words[0]) == "wsl" and "--" in words:
            words = words[words.index("--") + 1:]
        else:
            break
    if not words:
        return []
    given = next((at for at, word in enumerate(words) if at and GIVEN.fullmatch(word)), None)
    if name(words[0]) in SHELLS and given and words[given + 1:]:
        inner = words[given + 1:]
        return runs(inner[0]) if len(inner) == 1 or re.search(r"\s", inner[0]) else told(inner, known)
    return [words]
