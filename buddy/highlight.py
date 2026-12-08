"""Small language-agnostic syntax highlighter."""
import re

KEYWORDS = (
    "and as assert async await bool break case catch char class const continue def default del do double "
    "elif else enum except export extends false False final finally float fn for from func function if "
    "implements import in int interface is let long match mut new nil None not null or package pass private "
    "protected pub public raise return self static struct super switch this throw true True try type typeof "
    "use var void while with yield"
).split()

TOKEN = re.compile(
    r"(?P<string>\"(?:\\.|[^\"\\\n])*\"|'(?:\\.|[^'\\\n])*'|`(?:\\.|[^`\\])*`)"
    r"|(?P<comment>(?:(?<![\w$])\#(?![0-9a-fA-F]{3,8}\b|include|define)|//(?<!://))[^\n]*|/\*.*?\*/)"
    r"|(?P<number>\b\d+(?:\.\d+)?\b)"
    r"|(?P<keyword>\b(?:" + "|".join(KEYWORDS) + r")\b)",
    re.S,
)

COLORS = {"string": "#9ece8a", "comment": "#6b6b76", "number": "#e8b567", "keyword": "#ff7a83"}


def tokens(code):
    """Yield (text, kind or None); joining the texts gives the input back."""
    position = 0
    for match in TOKEN.finditer(code):
        if match.start() > position:
            yield code[position:match.start()], None
        yield match.group(), match.lastgroup
        position = match.end()
    if position < len(code):
        yield code[position:], None
