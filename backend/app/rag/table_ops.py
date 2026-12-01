import re

import pandas as pd

_OPS = (
    ('average', ('average', 'mean', 'avg')),
    ('sum', ('total', 'sum')),
    ('count', ('how many', 'count')),
    ('max', ('highest', 'maximum', 'max', 'largest')),
    ('min', ('lowest', 'minimum', 'min', 'smallest')),
)

_WORD = re.compile(r"[a-z0-9]+")
_COMPARISON = re.compile(r'(?:=|equals?|is)\s*(-?\d+(?:\.\d+)?)\s*$')


def answer_table_question(question, df, source_file):
    """Exact pandas answer for average/sum/count/max/min over one numeric column.

    Returns None when the question is not of that form, so normal retrieval runs.
    """
    q = question.lower().replace('_', ' ')
    op = _detect_op(q)
    if op is None:
        return None

    column = _match_column(df.columns, q)
    if column is None or not pd.api.types.is_numeric_dtype(df[column]):
        return None

    text = _compute(op, q, df, column)
    if text is None:
        return None

    return {'answer': text, 'label': _label(source_file, df, column, op)}


def _detect_op(q):
    """Return the operation name when the question contains one of its words
    as a whole word or phrase. ``total``/``sum`` etc. only match as whole tokens
    so 'total rows' is treated as a sum request on a column named 'rows',
    which is then rejected by the numeric-dtype check.
    """
    for name, words in _OPS:
        for word in words:
            if ' ' in word:
                if word in q:
                    return name
            elif word in _WORD.findall(q):
                return name
    return None


def _match_column(columns, q):
    """Find a column whose name appears in the question.

    A multi-word column name (e.g. 'order total') must appear as a phrase.
    A single-word name must match a whole word and be longer than 2 characters,
    so a column called 'id' does not match every question that happens to
    contain 'id'.

    Also handles synonym matching: if a question word is a substring of a
    multi-word column name (e.g. 'oil temperature' matches 'oil_temp_pv'
    because 'oil temp' is a substring of 'oil temp pv'), treat it as a match.
    """
    q_words = set(_WORD.findall(q))
    q_normalized = q.lower().replace('_', ' ')
    for col in columns:
        name = str(col).lower().replace('_', ' ').strip()
        if not name:
            continue
        if ' ' in name:
            # Multi-word column: check phrase match first
            if name in q_normalized:
                return col
            # Check if any substantial part of the column name appears in the question
            # e.g. 'oil temp pv' should match 'oil temperature' because 'oil temp' is close
            name_words = name.split()
            for i in range(len(name_words)):
                for j in range(i + 1, len(name_words) + 1):
                    phrase = ' '.join(name_words[i:j])
                    if len(phrase) > 3 and phrase in q_normalized:
                        return col
        elif len(name) > 2 and name in q_words:
            return col
        elif len(name) > 3 and name in q_normalized:
            # Single word column that appears as part of a phrase in the question
            return col
    return None


def _compute(op, q, df, column):
    if op == 'average':
        return f'The average {column} is {df[column].mean():.2f} over {len(df)} rows.'

    if op == 'sum':
        return f'The total {column} is {df[column].sum():g} over {len(df)} rows.'

    if op == 'count':
        m = _COMPARISON.search(q.strip(' ?.'))
        if not m:
            return (
                f'Count questions need a value to compare against, for example: '
                f'how many rows have {column} = 5?'
            )
        n = int((df[column] == float(m.group(1))).sum())
        return f'{n} rows have {column} = {m.group(1)}.'

    i = df[column].idxmax() if op == 'max' else df[column].idxmin()
    row = df.loc[i]
    others = ', '.join(f'{k}={v}' for k, v in row.items() if k != column)
    return (
        f'The {"highest" if op == "max" else "lowest"} {column} '
        f'is {row[column]:g} (row {i + 2}: {others}).'
    )


def _label(source_file, df, column, op):
    """Human-readable source label for a table-ops answer.

    Reports the row count rather than a fabricated row range, since the
    DataFrame here is the whole file and the cited chunk is chosen by the
    chunker, not by this helper.
    """
    rows = len(df)
    if rows == 0:
        return f"{source_file}, no rows"
    return f"{source_file}, {rows} rows"