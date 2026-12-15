---
name: deshittify
description: Review textual content and strip the common tells of AI-generated writing — em-dashes used for drama, "it's not X, it's Y" reframes, rule-of-three padding, throat-clearing ("it's worth noting"), hype vocabulary (delve, leverage, seamless, robust), engagement bait, and vague "-ing" benefit tails — while keeping the author's own voice and meaning intact. Returns the cleaned text plus a short list of what changed and why. Trigger this whenever the user wants to de-slop, de-AI, or humanize writing: "does this sound like AI", "remove the em-dashes", "clean up this AI slop", "make this sound less like ChatGPT wrote it", "deshittify this", "review my draft for AI patterns", or pastes text and asks why it sounds robotic. Use it for any text — emails, docs, READMEs, posts, PR descriptions, marketing copy. Distinct from the `rewrite` skill: `rewrite` imposes a target voice, this one only removes the AI fingerprints from whatever voice is already there.
argument-hint: <file-path or pasted text>
user-invocable: true
---

# deshittify

Strip the fingerprints of AI-generated writing from text without rewriting the author's voice.

The output is two parts: the cleaned text, and a short list of what you changed and why. The changes list matters — it's how the user learns the tells and trusts the edit.

## workflow

1. **Get the text.** If the argument looks like a file path (has a `/` or a known extension like `.md`/`.txt`/`.mdx`), read the file. Otherwise treat it as inline text.
2. **Read the full catalog** in `references/patterns.md` before editing anything longer than a paragraph. The inline list below covers the high-frequency tells; the reference has the complete set with before/after examples and the vocabulary hit-list.
3. **Do the pass** using the mental model below. Edit sentence by sentence.
4. **Output** in the format at the bottom. For a file, write the cleaned version to a sibling file (`name.md` → `name-clean.md`) so the original is never destroyed, and show the changes list in chat. For inline text, show both directly.

## the mental model: why AI writing sounds like AI

Every specific tell is a symptom of one root cause: **AI writing performs instead of communicates.** It decorates to sound authoritative, hedges to avoid being wrong, and pads to sound complete. A person who actually knows the thing just says it and stops.

So the core move, applied to every sentence, is: *what is this actually saying, and would someone who knew this say it this way out loud to a colleague?* If a phrase is there to sound impressive, sound balanced, or fill space rather than to carry information, cut it.

That framing does more work than any checklist. The catalog is there to help you spot the patterns fast, not to replace the judgment.

## the high-frequency tells

These are the ones you'll hit in almost every piece. Full catalog with examples is in `references/patterns.md`.

- **Dramatic em-dashes.** `The result — and this is key — was faster.` A human uses commas or a period. (Em-dashes aren't banned; see "don't overcorrect".)
- **The negation-reframe.** "It's not X, it's Y." "This isn't just a tool, it's a platform." "Not only fast but reliable." Pick the thing you mean and say it.
- **Rule of three.** "fast, reliable, and scalable." Reflexive triplets where the third item is filler. Keep the ones that carry weight, cut the padding.
- **Throat-clearing.** "It's worth noting that", "It's important to remember", "Keep in mind that", "That said". Delete and start with the actual point.
- **Hype vocabulary.** delve, leverage, robust, seamless, crucial, pivotal, unlock, elevate, harness, empower, game-changer, cutting-edge, comprehensive, myriad, plethora. Swap for plain words or cut.
- **The "-ing" benefit tail.** "..., ensuring seamless integration." "..., allowing for greater flexibility." "..., making it easier than ever." A vague upside stapled to the end of a sentence. Usually deletable.
- **Engagement bait.** "Let's dive in", "Buckle up", "Here's the thing", "Let's be honest", rhetorical-question section openers ("So what does this mean?").
- **The summary conclusion.** "In conclusion / Ultimately / In summary," followed by a restatement of what was just said. Cut it.
- **Formatting slop.** emoji bullets (✅🚀💡), Title Case On Every Header, bolding every other phrase. If everything is emphasized, nothing is.

## don't overcorrect

This is the part that separates a good pass from a heavy-handed one. Read it carefully.

- **The tell is reflexive overuse, not any single instance.** One em-dash in a page is fine — humans use them. Three per paragraph is a tell. One tricolon that lands is good writing. Judge frequency and whether the device is doing real work, then edit the excess, not the concept.
- **Preserve the author's voice and register.** deshittify removes the AI layer; it doesn't impose a new style. A formal doc stays formal (just human-formal). A casual note stays casual. Don't force lowercase, don't inject slang, don't make it sound like someone else. If the user wants a specific target voice, that's the `rewrite` skill's job.
- **Never change the meaning or the facts.** Don't drop a technical qualifier because it looks like hedging — "usually" in "this usually returns null" is load-bearing. Cut hedging that protects the writer, keep hedging that informs the reader.
- **Don't overcorrect into telegraphic.** Stripping filler shouldn't leave choppy fragments. The goal is natural human prose, not a stream of three-word sentences. Sentences can be long if they're carrying their weight.
- **When a passage is already clean, leave it and say so.** Don't invent changes to look busy. "This reads clean already, only touched two spots" is a valid result.

## output format

**Cleaned text:**

> the rewritten content

**what i changed:**

- `original snippet` → `new snippet` — one-line reason
- removed em-dash in the intro, replaced with a period
- cut the "in conclusion" paragraph, it restated the opening

Keep the reasons to one line each. Group trivial repeats ("removed 4 emoji bullets") instead of listing each. If you left something questionable in place on purpose, note it: "kept the one em-dash in para 2, it's doing real work."
