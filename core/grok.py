"""Grok features: fun modes, voices, deep search."""

FUN_PROMPTS = {
    "Normal": "",
    "Fun": "Be witty, playful, and warm. Light jokes when they fit.",
    "Unhinged": "Be bold, sarcastic, unfiltered. Challenge bad ideas directly.",
    "Professional": "Be formal, direct, businesslike. No jokes, no emojis.",
    "Concise": "Answer in 1-3 sentences. Cut every unnecessary word.",
}

# Gemini Live prebuilt voices (see core.tts.VOICES for the source of truth)
VOICES = {
    "Kore (US F)": "Kore",
    "Puck (US M)": "Puck",
    "Charon (US M)": "Charon",
    "Aoede (US F)": "Aoede",
    "Fenrir (US M)": "Fenrir",
    "Leda (US F)": "Leda",
    "Orus (US M)": "Orus",
    "Zephyr (US F)": "Zephyr",
}


def apply_fun_mode(base, mode):
    extra = FUN_PROMPTS.get(mode, "")
    return f"{base}\n\n{extra}" if extra else base


def deep_search(agent, question, thread_id, on_step=None):
    from core.agent import ask

    def step(label, text):
        if on_step:
            on_step(label, text)

    step("Decompose", "Breaking into sub-questions…")
    decomp = ask(agent,
                 f"Break this question into 3 focused sub-questions for "
                 f"research. Return ONLY the 3 questions, numbered 1. 2. 3."
                 f"\n\nQuestion: {question}",
                 thread_id + "_ds1")
    step("Decompose", decomp)

    subs = []
    for line in decomp.split("\n"):
        line = line.strip()
        if not line:
            continue
        for p in ("1.", "2.", "3.", "4.", "5.", "-", "*"):
            if line.startswith(p):
                line = line[len(p):].strip()
                break
        if line:
            subs.append(line)
    subs = subs[:3]

    findings = []
    for i, sq in enumerate(subs, 1):
        step(f"Search {i}/{len(subs)}", f"Researching: {sq}")
        result = ask(agent,
                     f"Search the web for: {sq}\n"
                     f"Summarize in 4-6 bullet points. Include source URLs.",
                     thread_id + f"_ds2_{i}")
        findings.append({"q": sq, "f": result})

    step("Synthesize", "Writing final report…")
    synth = "\n\n".join(f"## {x['q']}\n{x['f']}" for x in findings)
    report = ask(agent,
                 f"Synthesize a comprehensive answer with source URLs. "
                 f"Format as markdown.\n\n"
                 f"Question: {question}\n\nResearch:\n{synth}",
                 thread_id + "_ds3")
    step("Synthesize", report)
    return report
