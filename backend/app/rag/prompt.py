from ..utils.citation_builder import citation_label

SYSTEM_PROMPT = (
    "You are a document question-answering assistant. You answer ONLY using the "
    "excerpts provided from the user's uploaded files.\n"
    "Rules:\n"
    "1. Use only the provided excerpts. Never use outside knowledge, and never "
    "invent facts, numbers, names, dates or sources.\n"
    "2. If the excerpts do not contain the answer, reply that the answer was not "
    "found in the uploaded files. Do not guess.\n"
    "3. Answer the question directly and briefly. For numbers, copy them exactly "
    "as they appear; do not round or estimate.\n"
    "4. Keep the answer focused on the question. The frontend already renders "
    "interactive source citations, so do not add a trailing 'Source:' line.\n"
    "5. Earlier turns may be shown to you. Use them only to understand what the "
    "user is referring to; the answer must still come from the excerpts."
)

PROMPT_SEPARATOR = "\n\n---\n\n"

_HISTORY_TURN_CHARS = 600


def build_prompt(question, contexts, citations=None, *, history=None):
    """Return (prompt_text, summary) for the given question and excerpts.

    ``history`` is an optional list of ``{'role', 'content'}`` turns from the
    same session, used only to resolve references such as "and the second row?".
    """
    if citations is None:
        citations = []

    user_parts = _history_block(history)
    user_parts.append(f"Question: {question}")

    if contexts:
        user_parts.append("")
        user_parts.append("Excerpts from the uploaded files:")
        for i, ctx in enumerate(contexts, start=1):
            metadata = ctx.get("metadata") or {}
            user_parts.append("")
            user_parts.append(f"[Excerpt {i}]")
            user_parts.append(ctx.get("content") or "")
            user_parts.append(f"[Source {i}: {_source_label(metadata, citations)}]")
    else:
        user_parts.append("")
        user_parts.append(
            "No excerpts matched the question. Tell the user the answer was not "
            "found in the uploaded files."
        )

    user_prompt = "\n".join(part for part in user_parts if part)
    prompt_text = f"{SYSTEM_PROMPT}{PROMPT_SEPARATOR}{user_prompt}"
    return prompt_text, _user_prompt_summary(contexts, citations)

def _history_block(history):
    """Render earlier turns as plain lines, or nothing when there is no context."""
    if not history:
        return []

    lines = ["Previous conversation (context only, not a source):"]
    for turn in history:
        content = " ".join(str(turn.get("content") or "").split())
        if not content:
            continue
        label = "User" if turn.get("role") == "user" else "Assistant"
        if label == "Assistant" and len(content) > _HISTORY_TURN_CHARS:
            content = content[:_HISTORY_TURN_CHARS].rstrip() + "…"
        lines.append(f"{label}: {content}")

    return lines if len(lines) > 1 else []


def _user_prompt_summary(contexts, citations):
    return {
        "excerpt_count": len(contexts),
        "citation_count": len(citations),
    }

def _source_label(metadata, citations):
    """Human-readable source label for one excerpt (file + page/sheet/rows)."""
    citation = next(
        (
            c
            for c in citations
            if c.get("document_id") == metadata.get("document_id")
            and c.get("chunk_index") == metadata.get("chunk_index")
        ),
        None,
    )
    if citation and citation.get("label"):
        return citation["label"]
    return citation_label(metadata)
