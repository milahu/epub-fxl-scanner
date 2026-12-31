"""Wrap book descriptions while keeping existing paragraphs and list items."""

import re


# Protect the space after titles, initials, dotted acronyms and ordinal numbers.
ABBREVIATION = re.compile(
    r"\b(?:[A-Za-zÄÖÜäöü]|\d+|(?:[A-Za-z]\.)+[A-Za-z]|"
    r"Dr|Prof|Univ|Doz|Dipl|Ing|phil|med|jur|rer|nat|theol|kath|"
    r"bzw|ca|vgl|Nr|Bd|Abb|Aufl|Jh|Mr|Mrs|Ms|Rev|St|Jr|Sr|vs)\.$",
    re.IGNORECASE,
)
SENTENCE_END = re.compile(r'''[.!?…]["'”’»«“)]*$''')


def wrap_description(text, width=80):
    """Prefer sentence boundaries, then commas, then ordinary word breaks."""
    lines = []
    for line in text.split("\n"):
        line = line.rstrip()
        while len(line) > width:
            split = None
            best = 0
            for match in re.finditer(r" +", line):
                pos = match.start()
                if not pos or ABBREVIATION.search(line, 0, pos):
                    continue
                if pos > width:
                    # An indivisible word or name may exceed the target width.
                    split = split or match
                    break
                priority = 1
                if SENTENCE_END.search(line, 0, pos):
                    priority = 3
                elif line[pos - 1] == ",":
                    priority = 2
                if priority >= best:
                    split, best = match, priority
            if split is None:
                break
            lines.append(line[:split.start()].rstrip())
            line = line[split.end():]
        lines.append(line)
    return "\n".join(lines)
