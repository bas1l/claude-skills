---
name: discussion-sota
description: "The Discussion with the state of the art (related work, background, literature positioning), as a back-and-forth with Basil: interpreting his kept Results, comparing with prior work, alternative explanations, limitations, implications, the positioning of earlier work against his, its placement, the documented search and first claims, then the length check. Use whenever the request is about the Discussion section, the related-work or state-of-the-art section or the literature paragraphs that position the work, limitations, venue fit of the discussion, or comparing findings with the literature. Takes an optional argument, discussion or state-of-the-art, to load only that half. A request that spans several sections, the Introduction or Conclusion text, citation verification across the paper, or the whole paper belongs to scientific-writing:scientific-writing."
argument-hint: "[discussion|state-of-the-art] <task>"
---

# Discussion and state of the art

Third stage of the article order. The Discussion interprets the kept Results; its comparison with
prior work takes up the strands the state of the art positions. Drafted after the Results and
Methods are kept, so that no claim rests on a result he later cuts.

## Step 1: read the shared rules

`${CLAUDE_PLUGIN_ROOT}` is the plugin root; every `references/...` path in these files is
relative to it.

1. `${CLAUDE_PLUGIN_ROOT}/references/start-here.md` (permission rule, project profile).
2. `${CLAUDE_PLUGIN_ROOT}/references/global.md` (claim strength, citations, house style, docx
   build, notes, hand-over, review and trim loop).
3. `${CLAUDE_PLUGIN_ROOT}/references/iteration-loop.md`.
4. `${CLAUDE_PLUGIN_ROOT}/references/sections/discussion.md` and
   `${CLAUDE_PLUGIN_ROOT}/references/sections/state-of-the-art.md` (the pair). With the
   argument `discussion` or `state-of-the-art` read that file and its partner; a teammate started
   by the coordinator reads only its own half and asks the partner by message.
5. `${CLAUDE_PLUGIN_ROOT}/references/literature-search.md` (searches go to the lit-review
   skill, unprompted, whenever a claim needs a source; Consensus only when Basil names it).
6. The project profile named in `start-here.md`.

If the target is an npj journal, also read `${CLAUDE_PLUGIN_ROOT}/references/venue-npj.md`. For a
task that spans another section, or for a citation audit of the whole paper, stop and use
`scientific-writing:scientific-writing`.

## The loop for Discussion and state of the art

Follow `iteration-loop.md`; the section-specific content of each step is:

| Loop step | Discussion and state of the art: inputs, outputs, checks |
|---|---|
| 1 Fix the basis | Inputs: his kept Results and kept Methods, the strands of prior work. Rank the findings by how much each changes the paper's answer; propose the ranking in the notes when it is not obvious. Search the literature for each strand and each finding compared, and log each search (`literature-search.md`, `state-of-the-art.md` section 5). |
| 2 Propose or draft | State of the art as a separate, temporary section during drafting (`state-of-the-art.md` section 3), organised by idea with a synthesis matrix (section 4), the gap kept for the Introduction (section 10). Discussion in the default paragraph order (`discussion.md` section 2), limitations stated as limitation, consequence and mitigation (section 3), nulls reported (section 4), benchmark rules where they apply (section 6). Length is not constrained while drafting. |
| 3 Present | Standalone docx with Notes for the author: the ranking, every source marked checked or snippet-only, the flag-only link check between the two sections (`state-of-the-art.md` section 2), literature cited only in the Discussion, searches logged, venue-dependent choices as options (`discussion.md` section 8). |
| 4 Author feedback | His edits and trims in Word; a trim is a decision (`global.md` section 9.1). He decides placement and any strand that the Discussion does not take up. |
| 5 Revise | Tracked changes by "Suggested edits" on his text (`global.md` section 9.2); mistakes checks (`discussion.md` section 5, `state-of-the-art.md` section 8); a Discussion fitted to his trimmed Results lists what was cut (`global.md` section 9.4). |
| 6 Repeat until approval | Until he says the named version is final. |
| 7 Finalise | The length check as the last step: word counts and proposed cuts in the notes, none applied without his agreement (`state-of-the-art.md` section 11, `discussion.md` section 8); the fold of the state of the art into the Introduction where the venue expects it, as a minimal move with the trimmed material listed. |
| 8 Reopen | After a change in the kept Results or a new strand of literature. |

The Discussion interprets and never introduces results; the take-home message and how the
Discussion ends without a Conclusions section are in `scientific-writing:intro-conclusion`.
