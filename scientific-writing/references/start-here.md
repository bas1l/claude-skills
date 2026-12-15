# Start here: permission rule and project profile

Read this first in every section skill and in the coordinator. It holds what the former single
entry point of the skill said before any section file was read. Paths written as
`references/...` and `scripts/...` in the plugin's files are relative to the plugin root
(`${CLAUDE_PLUGIN_ROOT}` in a skill body).

## Hard rule before any file is read

**Permission.** Never edit files he owns (rule files, skeleton, reviewed docx, repo code, either
`CLAUDE.md`) without an explicit request. Never write Claude into any artefact: no attribution
lines, no "Claude" as a tracked-change author.

## Step 0: load the project profile

Generic rules live in `references/`. Everything specific to one article (paths, rule files,
toolkit, env, terminology owners) lives in a private profile outside this public repository,
`~/.claude/private-notes/<article-slug>.md`. Identify the article from the working directory or
the files named, list that folder, then read the matching profile.

The profile names the manuscript folder's own `CLAUDE.md` and rule files. **Those win over this
skill** wherever they are more specific. If no profile matches, see "Adding a new article" below.

## Adding a new article

Create `~/.claude/private-notes/<article-slug>.md` with these sections. Never commit a profile to
this repository:

1. Identity: title, venue, where the manuscript folder and the code repository live.
2. Authorities: the manuscript folder's `CLAUDE.md` and rule files (tone, terminology, format,
   captions), in order of precedence. Reference them by path; do not copy their rules.
3. Figures: presentation layer, figure conventions doc, journal width, model or factor order
   source, staged-figure folder, provenance file, gallery index file.
4. Text: docx toolkit and example builder, drafting-strategy file, style template docx, style
   model article, skeleton document, captions folder, backup folder.
5. Environment: python interpreter, required env vars, data output roots.
6. Terminology owners and known open conflicts.

Keep generic lessons in `references/` (section-agnostic ones in `global.md`, section ones in
`sections/`); only paths and article-specific decisions go in the profile.
