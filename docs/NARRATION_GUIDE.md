# Narration guide

The script is the original contribution of a recap, so it has to explain and react to the story, not read it aloud. These rules came from comparing my scripts with professional recaps and from what viewers responded to.

## Write it as a story, then split it

- Draft the whole chapter as one spoken story, read it back, and only then split it across the shots.
- A sentence can carry across two or three quick action shots. Fragments like "lands," / "and sweeps..." sound robotic once each is voiced.
- Before voicing, read the chapter's lines joined together. If it reads like a list of captions, rewrite it.

## Recap, don't read the bubbles

- Condense a whole conversation into one sentence of what it means.
- Always say who is speaking and why; listeners can't see the speaker.
- Put the reason in the same sentence as the action ("Knowing how exhausting the night shifts are, he decides he needs bait Arthur can't refuse").
- Quote dialogue only when the exact words hit hard, about once per ten lines.
- `tools/transcheck.py` enforces this: a chapter fails if more than 12% of its words are copied from the OCR'd dialogue, or more than 8% of lines are over half copied. A well-written chapter scored about 11%; chapters that had drifted into reading scored 21–35%. Run it on every chapter, because drift creeps in over long runs.

## Make it human

- Open each series with two or three plain sentences about who the main character was before anything changed.
- Name at least one feeling per chapter, tied to its reason.
- Say the character's real motive when they do something kind or clever, even if it's a little selfish.
- Plant a small detail and pay it off later.
- Ask the viewer a question every few minutes, at turning points.
- Add short opinions and reactions, about one every five lines.

## Style

- Short spoken sentences, about 11 words on average, almost none over 22.
- Vary openings with connective words ("so", "but", "which is why", "turns out").
- Don't describe what viewers can already see, unless it's new (a first appearance, a new place, a visual joke the words depend on).
- No two-to-four-word stop-start lines and no sound effects.
- System or game windows: say what the window means, then the consequence.
- Mark every time or place jump ("the scene shifts to three years earlier").
- Keep names consistent, and get species and pronouns from the art when the translation is unclear.

## Bans

- "Suddenly" or "Meanwhile" as an opener more than twice per chapter.
- Three "he tells / she asks / he replies" lines in a row.
- Stat numbers with no consequence attached.
- Any stock phrase more than twice per video; keep a running list of ones already used.
