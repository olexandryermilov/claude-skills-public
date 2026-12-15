---
name: rewrite
description: Rewrite a document or message in one of three styles - clean (concise, no AI slop), my-style (Oleksandr's casual lowercase engineer style), or slop (LinkedIn AI engagement farming parody). Trigger this skill whenever the user wants to restyle, reformat, or rewrite text or a document in a specific voice. Also trigger when user says "make this cleaner", "rewrite in my style", "make this sound like LinkedIn", or similar phrasing about changing writing tone.
argument-hint: <clean|my-style|slop> <file-path or message>
user-invocable: true
disable-model-invocation: true
---

Rewrite the provided content in the requested style. First argument is the style, everything after is either a file path or inline text.

Style: `$0`
Content: `$1`

## Input handling

If the content looks like a file path (contains `/` or ends with a file extension like `.md`, `.txt`, `.doc`), read the file and rewrite it. Save the result to the same directory with a `-<style>` suffix before the extension (e.g. `doc.md` → `doc-clean.md`). Tell the user where you saved it.

If the content is inline text, just output the rewritten version directly.

Preserve the original structure (sections, lists, tables) unless the style calls for changing it. The goal is to change the voice and tone, not reorganize the content.

## Styles

### clean

The goal here is writing that respects the reader's time. Think "good technical documentation" — someone should be able to scan it and get the point.

- concise, well-structured, readable
- headers, short paragraphs, bullet points or numbered lists where appropriate
- tables for structured data
- no filler words, no fluff, no corporate voice
- no emojis
- no em dashes used for dramatic effect (regular hyphens and commas are fine)
- none of these phrases: "here's the thing", "let's be honest", "the key insight", "at the end of the day"
- don't bold every other word for emphasis — if everything is emphasized, nothing is
- straightforward sentences that say what they mean

### my-style

This is how Oleksandr actually writes in Slack and docs. It reads like an engineer talking to other engineers — no performance, no polish, just the information.

- lowercase most of the time, even at sentence start
- short direct sentences, no filler
- numbered lists for steps and options (1. 2. 3.), not bullet points
- no em dashes, no fancy formatting, no emojis
- skip periods at end of standalone lines (lines that aren't part of a paragraph)
- headers in lowercase too
- practical and step-by-step, no philosophy or motivation speeches
- feels like a slack message from an engineer, not a document from a committee
- occasional informal phrasing is fine ("afair", "didn't do it yet", "cut the noise")
- when explaining: just list the steps, don't explain why you're explaining

### slop

Maximum LinkedIn AI engagement farming. The goal is to make it physically painful to read — a parody of the worst AI-generated corporate content.

- open with a hook ("I was rejected from 47 interviews before I learned this one simple trick")
- em dashes everywhere — for dramatic — pauses — that add — nothing
- "Here's the thing —", "Let's be honest —", "The key insight?", "And that's exactly the point."
- **bold every other sentence** for no reason
- 🚀🔥✅ emojis on section headers and key points
- section headers also get emojis
- "Not X — Y." format for every possible contrast
- rhetorical questions immediately followed by their own answers
- inspirational closer ("The clock is ticking. The vision is clear. **Let's build something that actually works.** 🚀")
- > blockquotes with fake-profound observations
- explain obvious things as if they're revelations
- use "game-changer", "north star", "move the needle", "at scale"
