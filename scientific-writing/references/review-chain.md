# Review chain: one type of change at a time

Use this when the author must review a large revision between two Word manuscripts: A (the
author's draft) and Z (the revised version from a co-author or a journal, taken in its accept-all
state). Instead of one document with hundreds of mixed tracked changes, the revision is split into a
chain of Word documents B, C, D ... Each carries ONE type of change as tracked changes. The author
reviews one layer, and the accept and reject decisions and hand edits become the starting text of the
next layer.

Every rule below carries its reason. The engine that implements them ships in
`scripts/review-chain/` (section 11); read this file first, the scripts second.

## 1. Workflow

1. **Freeze A and Z.** Copy both into the chain folder (`initial/A_start.docx`,
   `initial/Z_frozen.docx`) and work only from the copies. Reason: the live Z may be open and locked
   by Word, and a co-author may still change it; the chain must rest on fixed inputs.
2. **One layer per change type**, in the order of section 2. Reason: a reviewer decides faster and
   more consistently when every change in front of them is of the same kind.
3. **The author reviews each layer in place** in Word (no `_reviewed` copy), resolves every tracked
   change and says "done". Reason: a second file name per layer was a source of confusion about
   which file was current.
4. **On "done", snapshot first.** Copy the saved layer into `backup/` with a time stamp before
   reading it. A plain file copy works while Word still holds the file open. Reason: the in-place
   file is the only record of the review; the snapshot makes it recoverable and gives the engine a
   file Word does not lock.
5. **Accept the author's own tracked changes; refuse open chain changes.** A revision whose author
   is not the chain's ("Review chain <letter>") is the author's own edit made with tracking on:
   accept it as theirs. A chain revision still open means the review is unfinished: stop and say so.
6. **Build the next layer from the reviewed snapshot**, never from the generated file. Reason: the
   author's decisions and hand edits are the new base.
7. **Keep an untouched copy of every generated layer** in `initial/<layer>_generated.docx` at
   generation time. Reason: in-place review overwrites the generated file, and later analysis (what
   was proposed versus what was kept) needs the original.
8. **Back up before any rebuild; never delete.** A replaced file or state folder moves to `backup/`
   with a time stamp. Reason: every earlier state must stay recoverable.

## 2. Layer order: simplest first

The author asked for the simplest changes first, so that by the time structural decisions come,
the text is already settled. The shipped engine uses eight layers:

| Layer | Carries |
|---|---|
| B minor | copy-edits inside kept paragraphs: punctuation, capitals, spacing, quote and dash style, single-character changes, "Figure" to "Fig." |
| C wording | substantive word, phrase and sentence edits inside kept paragraphs, numbers included |
| D rewrites | paragraphs largely rewritten, shown as edits inside the old paragraph |
| E replacements | a removed paragraph and the new paragraph that supersedes it, as one change (section 3) |
| F additions | genuinely new paragraphs; author-rule edits to captions (section 6) |
| G structure | moves, heading text and heading format |
| H removals | paragraphs removed: dropped without replacement, or superseded by text kept elsewhere |
| I residual | reference list restyling, citation format, replaced artwork, character and paragraph format, Z's comments |

In-place edits are applied where the paragraph stands in A, before it moves, so a paragraph both
edited and moved gets its edits in B to D and only its relocation in G. A layer with no change left
is saved unchanged and the chain continues.

## 3. Known flaw and the fix: classify by relation, not by operation

**The flaw (found by the author at the removals layer).** A first version classified changes by edit
operation: additions in one layer, moves in another, removals last. That splits a single replacement
across layers. New or moved text arrived in the additions or structure layer while the old text it
superseded was deleted only in the removals layer, so for several layers the document held both
versions, and the removals layer became a list of orphaned deletions reviewed without their
replacement next to them. The reviewer could not tell a loss from a relocation. Moves and removals
are two sides of one coin.

**Evidence that similarity alone does not fix it.** A test of similarity-based pairing on a real
removals layer (75 removals: 31 references, about 35 prose paragraphs, 6 headings, 3 empty or
figure paragraphs) found 0 fully superseded, 4 partly superseded and 71 with no sentence-level
replacement (sentence reuse at similarity 0.50 or more, or two or more shared distinctive numbers).
Reason: paragraphs that were reworded but kept had already been paired as rewrites in an earlier
layer; what remained was either truly dropped or rewritten from scratch at the level of ideas, which
word similarity cannot detect.

**Rules.**

1. **Pair by relation.** Pair each removed A paragraph with the Z content that supersedes it, by
   sentence reuse and content-word containment, including partial reuse across several paragraphs.
2. **Pairing by text similarity is necessary but not sufficient.** For prose, also pair by meaning:
   one LLM judgement per removal, "is this content now expressed elsewhere, where, and what is
   lost?". Label every removal **superseded** (name the destination), **partly superseded** (name the
   destination and list the lost numbers and claims) or **dropped**.
3. **List the lost numbers per removal.** It was the single most useful output: a number that
   appears in the removed text and in none of its destinations is a loss the author must see.
4. **Show a replacement as one change where possible**: the deletion directly next to its insertion,
   in one layer. Keep "dropped without replacement" removals and "genuinely new" additions as their
   own layers. A move stays a single change.
5. **Where the two ends must live in different layers, link them** (section 4).
6. **Preview detail that worked.** To show superseded removals paired in a preview, place each
   superseded deletion directly before its best-matching current paragraph, with a comment naming
   the match and what is not carried. The paired preview's accept-all must equal the unpaired
   layer's accept-all.

**What the shipped engine implements.** Rules 1, 3, 4 and 5 fully; rule 2 as a similarity verdict
(superseded at sentence reuse >= 0.5 or containment >= 0.8, partly below that) that a judgement file
overrides (section 11, `removals` command). The replacement layer pairs a removal with an
**added** Z paragraph: the new paragraph is inserted directly after the deleted one and, if that is
not its Z place, the structure layer moves it there. A removal superseded by a **kept** (paired)
paragraph cannot be shown adjacent without moving kept text, so it stays in the removals layer with
a link comment. Rule 6 is not implemented as a separate preview.

## 4. Provenance links across layers (core rule)

Whenever content leaves one place and its substance arrives somewhere else, the reviewer must see
both ends, in whichever layer each end is reviewed. Reason: in a real chain, reworded paragraphs
were paired as rewrites in one layer while related deletions were reviewed several layers later with
no sign of whether or where their content survived.

1. **One provenance ledger for the whole chain, built at plan time**: every A unit paired to its Z
   unit (rewrite pairs, moves), sentences of a kept paragraph reused in another Z paragraph (splits
   and merges), and every removal judged superseded or partly superseded (similarity first, then the
   meaning-level judgement).
2. **Every removal carries a Word comment**: `Content now in: "<first words of the destination>"
   (<section>; <layer where it is added, rewritten or moved>)`, or `Partly carried to: ... Not
   carried: <numbers, claims>`, or `Dropped, no replacement.`
3. **Every addition, rewrite or move that absorbs content carries the reverse comment**:
   `Takes over content from: "<first words of the source>" (removed in this layer / removal accepted
   earlier / still present at its old place, in <section>, until layer <X>)`.
4. **Say the direction.** Layers are reviewed in sequence, so a link points forward (the other end
   is reviewed later) or backward (already decided, with the decision). If the other end was
   rejected or hand-edited, the link text is updated when the next layer is built (for example
   "its replacement was rejected earlier; removing this paragraph now loses the content").
5. **Links are informational comments, never tracked text**, authored "<prefix> <letter> links".
   They must not change accept-all or reject-all. The engine strips them from every reviewed file
   and rebuilds them for the next layer, so they never accumulate and never reach the final text.

## 5. Propagation model

1. **Identities are re-derived by content each time, never stored in the docx.** Every paragraph is
   matched to the accept-all and reject-all texts recorded when its layer was built. Reason: Word
   splits and merges runs freely, and hand edits must not break the chain.
2. **Each planned change is a hunk with a status** (pending, proposed, accepted, rejected, partial,
   unplaced). The decision is read from the text, not from Word's revision history, so rejecting,
   retyping the old text or undoing an acceptance all read the same.
3. **A rejected change is never proposed again**, in any later layer. A rejected removal keeps the
   paragraph for good; a rejected move leaves it where it was, and later edits still apply there.
4. **Partial: the author's text wins.** Accepting one half of a change (deletion without insertion)
   is recorded as partial, and the text stays as left.
5. **Hand edits survive and are never reverted toward Z.** A later change that overlaps a hand edit
   is dropped and reported ("could not place"); better still, surface it to the author as a comment
   so it is not lost silently. A paragraph edited by hand until it is less than 50% similar to both
   the accepted and the rejected version becomes the author's own, and a paragraph the author adds is
   kept and never touched.
6. **The final document is Z minus the rejections plus the hand edits, by design.** Say so when the
   chain finishes, so nobody expects it to equal Z.

## 6. Comments

- **Strip A's old comments** at the start unless the author asks otherwise. Reason: they are stale
  review threads from earlier rounds, and Z usually dropped them too.
- **Carry the author's own comments** from each reviewed file into the next layer.
- **Add Z's comments only in the last layer**, at their anchors. A Z comment whose paragraph was
  rejected is reported as not placed. Reason: earlier layers then carry no comment noise except the
  provenance links.

## 7. Author overrides of Z: durable rules, never one-off patches

When the author decides against Z, record it as a rule in the engine's overrides config, applied
wherever text is taken from Z (insertions, added paragraphs, the residual layer, the checks), then
rebuild the layer waiting for review. Never patch a generated docx by hand. Reason: a patch is lost
at the next rebuild, and a rule also covers places nobody has looked at yet. Examples:

- **Caption label style**: keep "Fig. n." where Z wrote "Fig. n |" (a regex substitution rule).
- **Caption abbreviation keys**: a caption defines only the abbreviations visible in its figure's
  artwork, in a closing key "ABC, expansion.", alphabetical; an abbreviation the author has settled
  as a term of the paper stays abbreviated in the caption text. The list per figure is read off the
  artwork, not inferred from the caption. The
  rule is applied to the current caption text (what the author already accepted), proposed once, and
  later layers refuse any change that would alter a key.

A rule edit on text that A and Z share becomes a change of its own; a change the rule turns into a
no-op is dropped, because its acceptance and rejection would be indistinguishable.

## 8. Word compatibility

- **A schema validator is not enough.** Real failure: moved-away text written as `w:delText` inside
  `w:moveFrom` passed the validator, and Word reported "unreadable content". Inside `w:moveFrom` the
  text must be `w:t`.
- **Open every layer in Word before handing it over**: a hidden, separate Word instance
  (`DispatchEx`, `Visible = False`, `DisplayAlerts = 0`) on a scratch copy, quitting only that
  instance. Never attach to the user's running Word. Nothing may appear on screen.
- **Compare Word's own accept-all and reject-all with the engine's.** Reason: the engine's notion of
  "accepted" must be Word's.

## 9. Verification per layer

- reject-all of layer N equals the reviewed N-1 text, paragraph by paragraph and in order;
- accept-all of the last layer equals Z, minus rejections and plus hand edits;
- one change type per layer, and no change belonging to another layer;
- drawings: the count after accept-all equals Z's; comment counts per author as expected;
- parsing trap: deletions nested inside a `w:moveTo` vanish with the move on reject-all, so a
  reject-all parser must drop them with the move, not keep them as plain deletions;
- a simulation with several rejections spread over the layers reproduces "Z minus exactly those
  rejections", computed from the plan alone, and no rejected change reappears.

## 10. Supporting outputs that proved useful

- **FOLLOW-UPS.md**, printed when the chain finishes: decisions deferred during review (for example
  "bring argument X into the Discussion", "wrong citation number in the data statement").
- **Per-layer explainer page**: per paragraph, before versus after, Content and Style bullets, one
  sentence on the transition, and flags for dropped numbers or claims. Never open it; give its path.
- **Claims scan of Z**: each claim marked unsupported, no context, wrong section, overstated,
  opinion or citation gap, and NEW, CARRIED or CHANGED relative to A.
- **Statistics-section verification** against the code and saved results: each claim with
  file:line evidence, and a flag on every analysis not reproducible from committed code.

## 11. The shipped engine

`scripts/review-chain/` (Python 3, lxml; python-docx and Pillow for the self-test; pywin32 and Word
for the Word check). No project data: paths come from arguments, overrides from an optional JSON
file (`overrides.example.json`).

```
python review_chain.py init     --chain <chain folder> --a A.docx --z Z.docx [--overrides overrides.json]
python review_chain.py next     --chain <chain folder>          # reads the current layer in place
python review_chain.py rebuild  --chain <chain folder>          # after a rule or judgement change
python review_chain.py removals --chain <chain folder>          # removals + candidates, for the LLM judgement
python review_chain.py status   --chain <chain folder>
python word_open_check.py --compare <layer>.docx ...
python verify.py <chain folder>
python selftest.py <empty scratch folder> [--word]
```

`removals` prints every planned removal with its similarity candidates and lost numbers. Judge each
one (superseded, partly, dropped; destination; what is lost) and write the verdicts to
`<chain>/provenance_judgements.json` as `{"A12": {"verdict": "partly", "z": "Z30", "lost": "the
claim that ..."}}`; `rebuild` then refreshes the waiting layer's link comments.

`selftest.py` builds synthetic A and Z documents covering every change type and checks: accept-all
of the last layer equals Z with the overrides; reject-all of every layer equals the previous base;
five rejections spread over the layers give exactly the expected text with none re-proposed; a
partial acceptance, a hand edit overlapping a later change (dropped and reported) and an own tracked
change (accepted as the author's); the provenance links and a judgement override; with `--word`,
every layer opens in hidden Word and Word's accept-all and reject-all equal the engine's.

Known limits: tables are paired one to one in order and never added, removed or moved; a removed
last paragraph leaves an empty paragraph mark (Word cannot delete the final mark); a citation
"[n]" turned superscript can split into two copy-edit hunks around the unchanged number; the
replacement layer pairs removals with added paragraphs only (section 3).

Never run `next` or `rebuild` in a chain folder the author is reviewing without being asked, and
run the self-test only in a scratch folder.

## 12. Communication

- **Per layer, report the decisions read**: counts of accepted, partial, unresolved and rejected,
  with the exact text of every non-accepted change.
- **Flag hand-fix leftovers**: changes that could not be placed because the author edited the text
  there, paragraphs matched only by similarity, comments not placed.
- **One decision question at a time**, never a bundled list.
