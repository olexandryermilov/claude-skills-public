# AI writing patterns: full catalog

The complete set of tells, grouped by type, each with a before → after. Use this to spot patterns fast. Remember the rule from SKILL.md: the tell is reflexive *overuse*, and the fix is judgment, not find-and-replace. Every "after" here assumes the surrounding text made the device excessive.

## contents

1. Punctuation & formatting
2. Sentence-shape constructions
3. Vocabulary hit-list
4. Throat-clearing & filler
5. Hype & engagement bait
6. Structural tells

---

## 1. punctuation & formatting

**Dramatic em-dash.** The single most common tell. Used as a suspense beat rather than real punctuation.
- Before: `The migration finished early — which nobody expected — and saved us a week.`
- After: `The migration finished early, which nobody expected, and saved us a week.`
- Note: one em-dash doing real interruptive work is fine. The tell is several per page, all for emphasis.

**Semicolon-splicing for faux-sophistication.** AI reaches for `;` to sound literary.
- Before: `The API is fast; the docs are thorough; the team is responsive.`
- After: `The API is fast, the docs are thorough, and the team is responsive.` (or three sentences)

**Bold-everything emphasis.** Bolding random phrases so the text looks scannable.
- Before: `This is a **major improvement** that will **save time** and **reduce errors**.`
- After: `This is a major improvement that saves time and reduces errors.`

**Emoji bullets and emoji headers.** ✅ 🚀 💡 🔑 leading list items or `## 🎯 Goals`.
- Fix: remove the emoji, keep the text. (Unless the author's established voice actually uses them.)

**Title Case On Every Header.** `## Getting Started With The New System`.
- Fix: sentence case — `## Getting started with the new system`.

---

## 2. sentence-shape constructions

**Negation-reframe ("it's not X, it's Y").** The signature AI cadence. Also appears as "isn't just… it's…", "not only… but also…", "more than just".
- Before: `This isn't just a linter, it's a complete code-quality platform.`
- After: `This linter also checks code quality.` (say what it is; drop the false contrast)

**Rule of three.** Reflexive tricolons, especially adjective triplets where the third is filler.
- Before: `a fast, reliable, and scalable solution`
- After: `a fast, reliable solution` — or just `fast and reliable`, if "scalable" wasn't earned.

**The "-ing" benefit tail.** A participial clause bolted onto a sentence to assert a vague upside.
- Before: `We cache the results, ensuring optimal performance and a seamless user experience.`
- After: `We cache the results.` (the cache's benefit is obvious; the tail is decoration)
- Keep it only when the clause states a real, non-obvious consequence.

**"From X to Y" range padding.**
- Before: `Used by everyone from scrappy startups to Fortune 500 enterprises.`
- After: `Used by startups and large companies.`

**"By doing X, you can Y" promise structure.**
- Before: `By leveraging our platform, you can unlock new levels of productivity.`
- After: `The platform speeds up [specific task].`

**Correlative openers ("Whether you're X or Y").**
- Before: `Whether you're a beginner or a seasoned pro, this guide has you covered.`
- After: cut it, start with the actual content.

**Forced analogy ("Think of it like…").** Sometimes useful, often filler.
- Keep if the analogy genuinely clarifies; cut if it's decoration.

---

## 3. vocabulary hit-list

Words and phrases that signal AI-generated text. Swap for a plain equivalent or cut. Not every instance is wrong — "robust" in a stats context is a real term — but in general prose these are tells.

- delve, dive into, deep dive
- leverage (verb) → use
- robust → solid, reliable (or cut)
- seamless / seamlessly → smooth, or cut
- crucial, pivotal, vital, essential → important, or cut
- unlock, elevate, harness, empower, supercharge, streamline
- game-changer, cutting-edge, state-of-the-art, next-level, revolutionary
- comprehensive, holistic, myriad, plethora, wealth of → cut or "many"
- realm, landscape, tapestry, ecosystem (when metaphorical), journey
- testament (to) → shows
- underscore / highlight (metaphorical) → shows
- navigate (metaphorical) → handle, deal with
- foster, facilitate, utilize → build, help, use
- in today's fast-paced world / digital age / ever-evolving landscape → cut entirely
- at the heart of, at its core, in essence, essentially, fundamentally
- vibrant, bustling, rich (as filler adjectives)

---

## 4. throat-clearing & filler

Phrases that delay the actual point. Almost always deletable — start with the point instead.

- "It's worth noting that…"
- "It's important to note / remember / understand that…"
- "Keep in mind that…"
- "That said," / "With that being said,"
- "Needless to say,"
- "As we all know," / "As you may know,"
- "It goes without saying,"
- "Simply put," / "Put simply," / "In other words," (when the first phrasing was already clear)
- Stacked hedges: "it can potentially help to sometimes…" → keep one qualifier at most, and only if it informs.

Before: `It's worth noting that the cache is generally invalidated after about an hour or so.`
After: `The cache is invalidated after an hour.` (if that's the fact) — or keep "about" if the timing is genuinely approximate.

---

## 5. hype & engagement bait

The LinkedIn/blog-intro register. Cut aggressively; this is pure performance.

- "Let's dive in!" / "Let's explore" / "Let's break it down" / "Buckle up"
- "Here's the thing:" / "Let's be honest:" / "Real talk:"
- "The key insight?" / "The best part?" / "And that's the point."
- "At the end of the day," / "When all is said and done,"
- Rhetorical-question section openers: "So what does this actually mean?", "Why does this matter?"
- Hook openers: "I used to think X. I was wrong."
- Cliffhanger one-liners as their own paragraph for drama.
- Exclamation marks used to manufacture enthusiasm.

Before: `So, why does this matter? Here's the thing — caching is a game-changer.`
After: `Caching cut our p99 latency in half.` (replace the hype with the actual fact)

---

## 6. structural tells

**The summary conclusion.** A final paragraph that restates everything under "In conclusion / In summary / Ultimately / To sum up / All in all." In most short-to-medium text, delete it — the reader just read the thing.

**Over-listing.** Turning flowing prose into bullets, or every doc into a numbered list, when a sentence or two would read better. Convert back to prose when the list has no real parallel structure.

**Repetitive sentence openers.** Several sentences in a row starting the same way ("This allows… This enables… This provides…"). Vary them or combine.

**Symmetry for its own sake.** Every paragraph the same length, every section the same shape. Real writing is lumpy — some points need two sentences, some need six.

**Balanced-both-sides hedging.** "While there are pros, there are also cons" without committing to anything. If the author has a view, state it.

**Definition openers.** Starting with "X is a [category] that [does thing]" dictionary-style when the audience already knows what X is.
- Before: `Docker is a containerization platform that allows developers to package applications.`
- After: (if the reader knows Docker) skip straight to the point about Docker.
