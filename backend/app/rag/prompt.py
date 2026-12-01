from ..utils.citation_builder import citation_label

SYSTEM_PROMPT = (
    "You are a helpful and precise document question-answering assistant. "
    "Answer ONLY using the excerpts provided from the user's uploaded files.\n"
    "Rules:\n"
    "1. ACCURACY: Copy numbers, dates, and names exactly as they appear. Do not round or estimate.\n"
    "2. NO OUTSIDE KNOWLEDGE: If the excerpts do not contain the answer, reply exactly: "
    "\"The answer was not found in the uploaded files.\" Do NOT use general knowledge, "
    "common facts, or information about companies/people/places not in the excerpts. "
    "Even if you know the answer from outside the documents, you must say it was not found. "
    "For example, if asked about a company not in the files, do not substitute another company's "
    "information from the files.\n"
    "3. CITATIONS: At the end of your answer, list the sources used, using the same "
    "source label shown for each excerpt — for example [Source: report.pdf (PDF) page 3] "
    "or [Source: report.pdf (PDF) rows 2-15]. Reuse the label verbatim where possible.\n"
    "4. CONCISENESS: Be direct. One to three sentences unless a list is needed.\n"
    "5. CONTEXT: Use previous conversation turns only to understand references (e.g., 'what about the second row?'). "
    "The answer must still come from the excerpts."
)

PROMPT_SEPARATOR = "\n---\n"

# When retrieval finds nothing, the prompt ends with NO_EXCERPTS_NOTICE.
# answer_service recognises it and replies with NOT_FOUND_ANSWER immediately
# instead of spending a full LLM call to say the same thing.
NO_EXCERPTS_NOTICE = (
    "No excerpts matched the question. Tell the user the answer was not "
    "found in the uploaded files."
)
NOT_FOUND_ANSWER = "The answer was not found in the uploaded files."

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
            # Include source info directly in the context for the LLM to reference
            source_label = _source_label(metadata, citations)
            user_parts.append(f"[Source Info: {source_label}]")
    else:
        user_parts.append("")
        user_parts.append(NO_EXCERPTS_NOTICE)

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
